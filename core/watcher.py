"""
File System Watcher Module
Monitors folders for changes and triggers automatic organization
"""

import time
import threading
from pathlib import Path
from typing import List, Callable, Optional, Set, Dict, Any
from datetime import datetime
import logging
from collections import defaultdict

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler as WatchdogEventHandler
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False
    Observer: Any = None

# Fallback base class
class FileSystemEventHandler:
    """Fallback for systems without watchdog"""
    def on_created(self, event: Any) -> None: pass
    def on_moved(self, event: Any) -> None: pass
    def on_modified(self, event: Any) -> None: pass

    class FileSystemEventHandler:
        def on_created(self, event: Any) -> None: pass
        def on_moved(self, event: Any) -> None: pass
        def on_modified(self, event: Any) -> None: pass

from core.organizer import FileOrganizer


# -----------------------------
# File Watcher Event Handler
# -----------------------------
class FileWatcherEventHandler(FileSystemEventHandler):
    def __init__(self, organizer: FileOrganizer, config: dict, debounce_time: int = 5) -> None:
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

    def set_status_callback(self, callback: Callable[[str], None]) -> None:
        self._status_callback = callback

    def on_created(self, event: Any) -> None:
        if not getattr(event, 'is_directory', False):
            self._queue_file_for_processing(getattr(event, 'src_path', ''), "created")

    def on_moved(self, event: Any) -> None:
        if not getattr(event, 'is_directory', False):
            self._queue_file_for_processing(getattr(event, 'dest_path', ''), "moved")

    def on_modified(self, event: Any) -> None:
        if not getattr(event, 'is_directory', False):
            self._queue_file_for_processing(getattr(event, 'src_path', ''), "modified")

    def _queue_file_for_processing(self, file_path: str, event_type: str) -> None:
        path = Path(file_path)
        if not path.exists() or not path.is_file() or path.name.startswith('.') or path.name.startswith('~') or path.suffix.lower() in ['.tmp', '.temp', '.part']:
            return

        with self._debounce_lock:
            self._pending_files[file_path] = time.time()

        self._update_status(f"Detected {event_type}: {path.name}")

    def _start_debounce_processor(self) -> None:
        self._debounce_thread = threading.Thread(target=self._process_debounced_files, daemon=True)
        self._debounce_thread.start()

    def _process_debounced_files(self) -> None:
        while True:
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

    def _process_file(self, file_path: str) -> None:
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
        except Exception:
            return

        self._update_status(f"Auto-organizing: {path.name}")
        session_id = self.organizer.db.start_session()
        try:
            result = self.organizer._organize_file(path, path.parent, session_id)
            self.organizer.db.end_session(session_id)
            if result == 'organized_files':
                self._update_status(f"Auto-organized: {path.name}")
        except Exception as e:
            self.organizer.db.end_session(session_id)
            self.logger.error(f"Error organizing {file_path}: {e}")
            self._update_status(f"Error organizing: {path.name}")

    def _update_status(self, message: str) -> None:
        if self._status_callback:
            self._status_callback(f"[Watcher] {message}")


# -----------------------------
# Folder Watcher
# -----------------------------
class FolderWatcher:
    def __init__(self, config: dict, database: Any, organizer: FileOrganizer):
        self.config = config
        self.db = database
        self.organizer = organizer
        self.logger = logging.getLogger(__name__)
        self._observer: Optional[Any] = None
        self._event_handler: Optional[FileWatcherEventHandler] = None
        self._watched_folders: Set[str] = set()
        self._status_callback: Optional[Callable[[str], None]] = None

        if not WATCHDOG_AVAILABLE:
            self.logger.warning("Watchdog not available. File watching disabled.")

    def set_status_callback(self, callback: Callable[[str], None]) -> None:
        self._status_callback = callback
        if self._event_handler:
            self._event_handler.set_status_callback(callback)

    def start_watching(self, folders: List[str]) -> bool:
        if not WATCHDOG_AVAILABLE:
            self._update_status("File watching not available (watchdog not installed)")
            return False

        try:
            if self._observer and getattr(self._observer, 'is_alive', lambda: False)():
                self.stop_watching()

            self._observer = Observer()
            self._event_handler = FileWatcherEventHandler(self.organizer, self.config)
            if self._status_callback:
                self._event_handler.set_status_callback(self._status_callback)

            for folder_path in folders:
                path = Path(folder_path)
                if path.exists() and path.is_dir():
                    assert self._observer is not None, "_observer is None while scheduling"
                    assert self._event_handler is not None, "_event_handler is None while scheduling"
                    self._observer.schedule(
                        self._event_handler,
                        str(path),
                        recursive=self.config.get('organize_subdirs', False)
                    )
                    self._watched_folders.add(str(path))
                    self.logger.info(f"Started watching: {path}")
            assert self._observer is not None, "_observer is None when starting"
            self._observer.start()
            if self._watched_folders:
                self._update_status(f"Watching {len(self._watched_folders)} folders")
                return True
            self._update_status("No valid folders to watch")
            return False
        except Exception as e:
            self.logger.error(f"Error starting folder watcher: {e}")
            self._update_status(f"Error starting watcher: {e}")
            return False

    def stop_watching(self) -> None:
        try:
            if self._observer and getattr(self._observer, 'is_alive', lambda: False)():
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
        return self._observer is not None and getattr(self._observer, 'is_alive', lambda: False)() and len(self._watched_folders) > 0

    def get_watched_folders(self) -> List[str]:
        return list(self._watched_folders)

    def add_folder(self, folder_path: str) -> bool:
        if not self.is_watching():
            return False
        try:
            path = Path(folder_path)
            if path.exists() and path.is_dir() and str(path) not in self._watched_folders:
                assert self._observer is not None, "_observer is None while scheduling"
                assert self._event_handler is not None, "_event_handler is None while scheduling"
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

    def _update_status(self, message: str) -> None:
        if self._status_callback:
            self._status_callback(f"[Watcher] {message}")


# -----------------------------
# Polling Fallback Watcher
# -----------------------------
class PollingWatcher:
    def __init__(self, config: dict, organizer: FileOrganizer, poll_interval: int = 30):
        self.config = config
        self.organizer = organizer
        self.poll_interval = poll_interval
        self.logger = logging.getLogger(__name__)
        self._watching: bool = False
        self._watch_thread: Optional[threading.Thread] = None
        self._watched_folders: List[str] = []
        self._file_snapshots: Dict[str, Dict[str, Any]] = {}
        self._status_callback: Optional[Callable[[str], None]] = None

    def set_status_callback(self, callback: Callable[[str], None]) -> None:
        self._status_callback = callback

    def start_watching(self, folders: List[str]) -> bool:
        self._watched_folders = [f for f in folders if Path(f).exists()]
        if not self._watched_folders:
            return False

        self._watching = True
        self._take_initial_snapshots()
        self._watch_thread = threading.Thread(target=self._polling_loop, daemon=True)
        self._watch_thread.start()
        self._update_status(f"Started polling {len(self._watched_folders)} folders")
        return True

    def stop_watching(self) -> None:
        self._watching = False
        if self._watch_thread and self._watch_thread.is_alive():
            self._watch_thread.join(timeout=5.0)
        self._watched_folders.clear()
        self._file_snapshots.clear()
        self._update_status("Stopped polling watcher")

    def _take_initial_snapshots(self) -> None:
        for folder_path in self._watched_folders:
            self._file_snapshots[folder_path] = self._get_folder_snapshot(folder_path)

    def _get_folder_snapshot(self, folder_path: str) -> Dict[str, Dict[str, Any]]:
        snapshot: Dict[str, Dict[str, Any]] = {}
        try:
            folder = Path(folder_path)
            for file_path in folder.iterdir():
                if file_path.is_file():
                    try:
                        stat = file_path.stat()
                        snapshot[str(file_path)] = {'size': stat.st_size, 'mtime': stat.st_mtime}
                    except Exception:
                        continue
        except Exception as e:
            self.logger.error(f"Error creating snapshot for {folder_path}: {e}")
        return snapshot

    def _polling_loop(self) -> None:
        while self._watching:
            try:
                for folder_path in self._watched_folders:
                    if not self._watching:
                        break
                    self._check_folder_changes(folder_path)
                time.sleep(self.poll_interval)
            except Exception as e:
                self.logger.error(f"Error in polling loop: {e}")
                time.sleep(self.poll_interval)

    def _check_folder_changes(self, folder_path: str) -> None:
        old_snapshot = self._file_snapshots.get(folder_path, {})
        new_snapshot = self._get_folder_snapshot(folder_path)

        for file_path, file_info in new_snapshot.items():
            if file_path not in old_snapshot or old_snapshot[file_path] != file_info:
                self._process_changed_file(file_path)

        self._file_snapshots[folder_path] = new_snapshot

    def _process_changed_file(self, file_path: str) -> None:
        path = Path(file_path)
        if not path.exists():
            return
        time.sleep(2)
        session_id = self.organizer.db.start_session()
        try:
            result = self.organizer._organize_file(path, path.parent, session_id)
            self.organizer.db.end_session(session_id)
            if result == 'organized_files':
                self._update_status(f"Auto-organized: {path.name}")
        except Exception as e:
            self.organizer.db.end_session(session_id)
            self.logger.error(f"Error organizing {file_path}: {e}")

    def is_watching(self) -> bool:
        return self._watching

    def _update_status(self, message: str) -> None:
        if self._status_callback:
            self._status_callback(f"[Polling] {message}")
