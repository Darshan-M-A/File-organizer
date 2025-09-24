"""
File System Watcher Module
Monitors folders for changes and triggers automatic organization
"""

import time
import threading
from pathlib import Path
from typing import List, Callable, Optional, Set, Dict, TYPE_CHECKING
import logging
from collections import defaultdict

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler as WatchdogEventHandler
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False
    Observer = None
    WatchdogEventHandler = None

# Fallback dummy base class if watchdog not installed
class FileSystemEventHandler:
    def on_created(self, event): pass
    def on_moved(self, event): pass
    def on_modified(self, event): pass

from core.organizer import FileOrganizer

class FileWatcherEventHandler(FileSystemEventHandler):
    """Handle file system events for watched folders"""

    def __init__(self, organizer: FileOrganizer, config: dict, debounce_time: int = 5):
        super().__init__()
        self.organizer = organizer
        self.config = config
        self.debounce_time = debounce_time
        self.logger = logging.getLogger(__name__)

        self._pending_files: Dict[str, float] = defaultdict(float)
        self._debounce_lock = threading.Lock()
        self._debounce_thread: Optional[threading.Thread] = None
        self._status_callback: Optional[Callable[[str], None]] = None

        self._start_debounce_processor()

    def set_status_callback(self, callback: Callable[[str], None]):
        self._status_callback = callback

    def on_created(self, event):
        if not getattr(event, "is_directory", False):
            self._queue_file_for_processing(getattr(event, "src_path", ""), "created")

    def on_moved(self, event):
        if not getattr(event, "is_directory", False):
            self._queue_file_for_processing(getattr(event, "dest_path", ""), "moved")

    def on_modified(self, event):
        if not getattr(event, "is_directory", False):
            self._queue_file_for_processing(getattr(event, "src_path", ""), "modified")

    def _queue_file_for_processing(self, file_path: str, event_type: str):
        try:
            if not file_path:
                return
            path = Path(file_path)
            if path.name.startswith('.') or path.name.startswith('~') or path.suffix.lower() in ['.tmp', '.temp', '.part']:
                return
            if not path.exists() or not path.is_file():
                return

            with self._debounce_lock:
                self._pending_files[file_path] = time.time()

            self._update_status(f"Detected {event_type}: {path.name}")
        except Exception as e:
            self.logger.error(f"Error queuing file {file_path}: {e}")

    def _start_debounce_processor(self):
        self._debounce_thread = threading.Thread(target=self._process_debounced_files, daemon=True)
        self._debounce_thread.start()

    def _process_debounced_files(self):
        while True:
            try:
                time.sleep(1)
                current_time = time.time()
                files_to_process: List[str] = []

                with self._debounce_lock:
                    for file_path, queue_time in list(self._pending_files.items()):
                        if current_time - queue_time >= self.debounce_time:
                            files_to_process.append(file_path)
                            del self._pending_files[file_path]

                for file_path in files_to_process:
                    self._process_file(file_path)
            except Exception as e:
                self.logger.error(f"Error in debounce processor: {e}")

    def _process_file(self, file_path: str):
        try:
            path = Path(file_path)
            if not path.exists() or not path.is_file():
                return
            time.sleep(0.5)
            try:
                size1 = path.stat().st_size
                time.sleep(0.5)
                size2 = path.stat().st_size
                if size1 != size2:
                    with self._debounce_lock:
                        self._pending_files[file_path] = time.time()
                    return
            except:
                return

            self._update_status(f"Auto-organizing: {path.name}")

            base_folder = path.parent
            session_id = self.organizer.db.start_session()
            try:
                result = self.organizer._organize_file(path, base_folder, session_id)
                self.organizer.db.end_session(session_id)

                if result == 'organized_files':
                    self._update_status(f"Auto-organized: {path.name}")
                elif result == 'skipped_files':
                    self._update_status(f"Skipped: {path.name}")
            except Exception as e:
                self.organizer.db.end_session(session_id)
                self.logger.error(f"Error organizing {file_path}: {e}")
                self._update_status(f"Error organizing: {path.name}")
        except Exception as e:
            self.logger.error(f"Error processing file {file_path}: {e}")

    def _update_status(self, message: str):
        if self._status_callback:
            self._status_callback(f"[Watcher] {message}")


class FolderWatcher:
    """Monitors specified folders for file changes"""

    def __init__(self, config: dict, database, organizer: FileOrganizer):
        self.config = config
        self.db = database
        self.organizer = organizer
        self.logger = logging.getLogger(__name__)

        self._observer: "Optional[Observer]" = None # type: ignore
        self._event_handler: Optional[FileWatcherEventHandler] = None
        self._watched_folders: Set[str] = set()
        self._status_callback: Optional[Callable[[str], None]] = None

        if not WATCHDOG_AVAILABLE:
            self.logger.warning("Watchdog not available. File watching disabled.")

    def set_status_callback(self, callback: Callable[[str], None]):
        self._status_callback = callback
        if self._event_handler:
            self._event_handler.set_status_callback(callback)

    def start_watching(self, folders: List[str]) -> bool:
        if not WATCHDOG_AVAILABLE:
            self._update_status("File watching not available (watchdog not installed)")
            return False
        try:
            if self._observer and getattr(self._observer, "is_alive", lambda: False)():
                self.stop_watching()

            self._observer = Observer() if Observer else None
            if self._observer is None:
                return False

            self._event_handler = FileWatcherEventHandler(self.organizer, self.config)
            if self._status_callback:
                self._event_handler.set_status_callback(self._status_callback)

            for folder_path in folders:
                path = Path(folder_path)
                if path.exists() and path.is_dir() and self._observer:
                    self._observer.schedule(
                        self._event_handler,
                        str(path),
                        recursive=self.config.get('organize_subdirs', False)
                    )
                    self._watched_folders.add(str(path))
                    self.logger.info(f"Started watching: {path}")

            if self._observer:
                self._observer.start()

            if self._watched_folders:
                self._update_status(f"Watching {len(self._watched_folders)} folders")
                return True
            else:
                self._update_status("No valid folders to watch")
                return False
        except Exception as e:
            self.logger.error(f"Error starting folder watcher: {e}")
            self._update_status(f"Error starting watcher: {e}")
            return False

    def stop_watching(self):
        try:
            if self._observer and getattr(self._observer, "is_alive", lambda: False)():
                self._observer.stop()
                self._observer.join(timeout=5.0)

            self._observer = None
            self._event_handler = None
            self._watched_folders.clear()
            self._update_status("Stopped watching folders")
            self.logger.info("Stopped folder watcher")
        except Exception as e:
            self.logger.error(f"Error stopping folder watcher: {e}")

    def is_watching(self) -> bool:
        return self._observer is not None and getattr(self._observer, "is_alive", lambda: False)() and len(self._watched_folders) > 0

    def get_watched_folders(self) -> List[str]:
        return list(self._watched_folders)

    def add_folder(self, folder_path: str) -> bool:
        if not self.is_watching() or self._observer is None or self._event_handler is None:
            return False
        try:
            path = Path(folder_path)
            if path.exists() and path.is_dir() and str(path) not in self._watched_folders:
                self._observer.schedule(
                    self._event_handler,
                    str(path),
                    recursive=self.config.get('organize_subdirs', False)
                )
                self._watched_folders.add(str(path))
                self._update_status(f"Added folder to watch: {path.name}")
                return True
        except Exception as e:
            self.logger.error(f"Error adding folder to watch {folder_path}: {e}")
        return False

    def remove_folder(self, folder_path: str) -> bool:
        if not self.is_watching():
            return False
        try:
            current_folders = [f for f in self._watched_folders if f != folder_path]
            self.stop_watching()
            if current_folders:
                self.start_watching(current_folders)
            return True
        except Exception as e:
            self.logger.error(f"Error removing folder from watch {folder_path}: {e}")
            return False

    def get_watch_statistics(self) -> dict:
        return {
            'watching': self.is_watching(),
            'folder_count': len(self._watched_folders),
            'folders': list(self._watched_folders),
            'watchdog_available': WATCHDOG_AVAILABLE
        }

    def _update_status(self, message: str):
        if self._status_callback:
            self._status_callback(f"[Watcher] {message}")
