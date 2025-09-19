"""
File System Watcher Module
Monitors folders for changes and triggers automatic organization
"""

import time
import threading
from pathlib import Path
from typing import List, Callable, Optional, Set
from datetime import datetime, timedelta
import logging
from collections import defaultdict

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False
    Observer = None
    # Create a dummy base class if watchdog is not available
    class FileSystemEventHandler:
        def on_created(self, event):
            pass
        def on_moved(self, event):
            pass
        def on_modified(self, event):
            pass

from core.organizer import FileOrganizer

class FileWatcherEventHandler(FileSystemEventHandler):
    """Handle file system events for watched folders"""
    
    def __init__(self, organizer: FileOrganizer, config, debounce_time: int = 5):
        super().__init__()
        self.organizer = organizer
        self.config = config
        self.debounce_time = debounce_time  # seconds
        self.logger = logging.getLogger(__name__)
        
        # Debouncing mechanism
        self._pending_files = defaultdict(float)
        self._debounce_lock = threading.Lock()
        self._debounce_thread = None
        self._status_callback: Optional[Callable] = None
        
        # Start debounce processor
        self._start_debounce_processor()
    
    def set_status_callback(self, callback: Callable[[str], None]):
        """Set callback for status updates"""
        self._status_callback = callback
    
    def on_created(self, event):
        """Handle file creation events"""
        if not event.is_directory:
            self._queue_file_for_processing(event.src_path, "created")
    
    def on_moved(self, event):
        """Handle file move events"""
        if not event.is_directory:
            self._queue_file_for_processing(event.dest_path, "moved")
    
    def on_modified(self, event):
        """Handle file modification events"""
        if not event.is_directory:
            # Only process if file size is stable (not being written to)
            self._queue_file_for_processing(event.src_path, "modified")
    
    def _queue_file_for_processing(self, file_path: str, event_type: str):
        """Queue file for processing with debouncing"""
        try:
            path = Path(file_path)
            
            # Skip temporary files and hidden files
            if (path.name.startswith('.') or 
                path.name.startswith('~') or
                path.suffix.lower() in ['.tmp', '.temp', '.part']):
                return
            
            # Skip if file doesn't exist (might be deleted quickly)
            if not path.exists() or not path.is_file():
                return
            
            with self._debounce_lock:
                self._pending_files[file_path] = time.time()
            
            self._update_status(f"Detected {event_type}: {path.name}")
            
        except Exception as e:
            self.logger.error(f"Error queuing file {file_path}: {e}")
    
    def _start_debounce_processor(self):
        """Start the debounce processing thread"""
        self._debounce_thread = threading.Thread(
            target=self._process_debounced_files, daemon=True
        )
        self._debounce_thread.start()
    
    def _process_debounced_files(self):
        """Process files after debounce period"""
        while True:
            try:
                time.sleep(1)  # Check every second
                
                current_time = time.time()
                files_to_process = []
                
                with self._debounce_lock:
                    # Find files that have been stable for debounce_time
                    for file_path, queue_time in list(self._pending_files.items()):
                        if current_time - queue_time >= self.debounce_time:
                            files_to_process.append(file_path)
                            del self._pending_files[file_path]
                
                # Process stable files
                for file_path in files_to_process:
                    self._process_file(file_path)
                    
            except Exception as e:
                self.logger.error(f"Error in debounce processor: {e}")
    
    def _process_file(self, file_path: str):
        """Process a single file"""
        try:
            path = Path(file_path)
            
            # Verify file still exists and is accessible
            if not path.exists() or not path.is_file():
                return
            
            # Wait a bit more to ensure file is not being written
            time.sleep(0.5)
            
            # Get file size twice to ensure it's stable
            try:
                size1 = path.stat().st_size
                time.sleep(0.5)
                size2 = path.stat().st_size
                
                if size1 != size2:
                    # File is still being written, re-queue
                    with self._debounce_lock:
                        self._pending_files[file_path] = time.time()
                    return
            except:
                return
            
            self._update_status(f"Auto-organizing: {path.name}")
            
            # Organize the file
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
        """Update status callback"""
        if self._status_callback:
            self._status_callback(f"[Watcher] {message}")

class FolderWatcher:
    """Monitors specified folders for file changes"""
    
    def __init__(self, config, database, organizer: FileOrganizer):
        self.config = config
        self.db = database
        self.organizer = organizer
        self.logger = logging.getLogger(__name__)
        
        self._observer: Optional[Observer] = None
        self._event_handler: Optional[FileWatcherEventHandler] = None
        self._watched_folders: Set[str] = set()
        self._status_callback: Optional[Callable] = None
        
        if not WATCHDOG_AVAILABLE:
            self.logger.warning("Watchdog not available. File watching disabled.")
    
    def set_status_callback(self, callback: Callable[[str], None]):
        """Set callback for status updates"""
        self._status_callback = callback
        if self._event_handler:
            self._event_handler.set_status_callback(callback)
    
    def start_watching(self, folders: List[str]):
        """Start watching specified folders"""
        if not WATCHDOG_AVAILABLE:
            self._update_status("File watching not available (watchdog not installed)")
            return False
        
        try:
            if self._observer and self._observer.is_alive():
                self.stop_watching()
            
            # Create observer and event handler
            self._observer = Observer()
            self._event_handler = FileWatcherEventHandler(
                self.organizer, self.config
            )
            
            if self._status_callback:
                self._event_handler.set_status_callback(self._status_callback)
            
            # Add folders to watch
            for folder_path in folders:
                path = Path(folder_path)
                if path.exists() and path.is_dir():
                    self._observer.schedule(
                        self._event_handler, 
                        str(path), 
                        recursive=self.config.get('organize_subdirs', False)
                    )
                    self._watched_folders.add(str(path))
                    self.logger.info(f"Started watching: {path}")
            
            # Start the observer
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
        """Stop watching folders"""
        try:
            if self._observer and self._observer.is_alive():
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
        """Check if watcher is currently active"""
        return (self._observer is not None and 
                self._observer.is_alive() and 
                len(self._watched_folders) > 0)
    
    def get_watched_folders(self) -> List[str]:
        """Get list of currently watched folders"""
        return list(self._watched_folders)
    
    def add_folder(self, folder_path: str):
        """Add a folder to watch"""
        if not self.is_watching():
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
    
    def remove_folder(self, folder_path: str):
        """Remove a folder from watching"""
        if not self.is_watching():
            return False
        
        try:
            # Note: watchdog doesn't provide easy way to remove specific watch
            # We need to restart watching with updated folder list
            current_folders = [f for f in self._watched_folders if f != folder_path]
            self.stop_watching()
            if current_folders:
                self.start_watching(current_folders)
            return True
        except Exception as e:
            self.logger.error(f"Error removing folder from watch {folder_path}: {e}")
            return False
    
    def get_watch_statistics(self) -> dict:
        """Get statistics about watched folders"""
        stats = {
            'watching': self.is_watching(),
            'folder_count': len(self._watched_folders),
            'folders': list(self._watched_folders),
            'watchdog_available': WATCHDOG_AVAILABLE
        }
        
        return stats
    
    def _update_status(self, message: str):
        """Update status callback"""
        if self._status_callback:
            self._status_callback(f"[Watcher] {message}")

# Fallback polling-based watcher for systems without watchdog
class PollingWatcher:
    """Fallback polling-based file watcher"""
    
    def __init__(self, config, organizer: FileOrganizer, poll_interval: int = 30):
        self.config = config
        self.organizer = organizer
        self.poll_interval = poll_interval
        self.logger = logging.getLogger(__name__)
        
        self._watching = False
        self._watch_thread: Optional[threading.Thread] = None
        self._watched_folders: List[str] = []
        self._file_snapshots: dict = {}
        self._status_callback: Optional[Callable] = None
    
    def set_status_callback(self, callback: Callable[[str], None]):
        """Set callback for status updates"""
        self._status_callback = callback
    
    def start_watching(self, folders: List[str]):
        """Start polling-based watching"""
        self._watched_folders = [f for f in folders if Path(f).exists()]
        
        if not self._watched_folders:
            return False
        
        self._watching = True
        self._take_initial_snapshots()
        
        self._watch_thread = threading.Thread(
            target=self._polling_loop, daemon=True
        )
        self._watch_thread.start()
        
        self._update_status(f"Started polling {len(self._watched_folders)} folders")
        return True
    
    def stop_watching(self):
        """Stop polling-based watching"""
        self._watching = False
        if self._watch_thread and self._watch_thread.is_alive():
            self._watch_thread.join(timeout=5.0)
        
        self._watched_folders.clear()
        self._file_snapshots.clear()
        self._update_status("Stopped polling watcher")
    
    def _take_initial_snapshots(self):
        """Take initial snapshots of watched folders"""
        for folder_path in self._watched_folders:
            self._file_snapshots[folder_path] = self._get_folder_snapshot(folder_path)
    
    def _get_folder_snapshot(self, folder_path: str) -> dict:
        """Get snapshot of files in folder"""
        snapshot = {}
        try:
            folder = Path(folder_path)
            for file_path in folder.iterdir():
                if file_path.is_file():
                    try:
                        stat = file_path.stat()
                        snapshot[str(file_path)] = {
                            'size': stat.st_size,
                            'mtime': stat.st_mtime
                        }
                    except:
                        continue
        except Exception as e:
            self.logger.error(f"Error creating snapshot for {folder_path}: {e}")
        
        return snapshot
    
    def _polling_loop(self):
        """Main polling loop"""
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
    
    def _check_folder_changes(self, folder_path: str):
        """Check for changes in folder"""
        old_snapshot = self._file_snapshots.get(folder_path, {})
        new_snapshot = self._get_folder_snapshot(folder_path)
        
        # Find new or modified files
        for file_path, file_info in new_snapshot.items():
            if (file_path not in old_snapshot or 
                old_snapshot[file_path] != file_info):
                
                # File is new or modified
                self._process_changed_file(file_path)
        
        # Update snapshot
        self._file_snapshots[folder_path] = new_snapshot
    
    def _process_changed_file(self, file_path: str):
        """Process a changed file"""
        try:
            path = Path(file_path)
            if not path.exists():
                return
            
            # Wait to ensure file is stable
            time.sleep(2)
            
            base_folder = path.parent
            session_id = self.organizer.db.start_session()
            
            try:
                result = self.organizer._organize_file(path, base_folder, session_id)
                self.organizer.db.end_session(session_id)
                
                if result == 'organized_files':
                    self._update_status(f"Auto-organized: {path.name}")
                    
            except Exception as e:
                self.organizer.db.end_session(session_id)
                self.logger.error(f"Error organizing {file_path}: {e}")
                
        except Exception as e:
            self.logger.error(f"Error processing changed file {file_path}: {e}")
    
    def is_watching(self) -> bool:
        """Check if currently watching"""
        return self._watching
    
    def _update_status(self, message: str):
        """Update status callback"""
        if self._status_callback:
            self._status_callback(f"[Polling] {message}")