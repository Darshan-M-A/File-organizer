"""
File Organization Core Module
Handles the main file organization logic
"""

import os
import shutil
from pathlib import Path
from typing import List, Dict, Callable, Optional
import logging
import re
from datetime import datetime

from utils.file_utils import get_file_category, get_file_hash, get_file_metadata
from core.database import DatabaseManager

class FileOrganizer:
    """Core file organization engine"""
    
    def __init__(self, config: dict, database: DatabaseManager):
        self.config = config
        self.db = database
        self.logger = logging.getLogger(__name__)
        self._progress_callback: Optional[Callable[[int, str], None]] = None
        self._status_callback: Optional[Callable[[str], None]] = None
        self._should_stop = False
    
    def set_progress_callback(self, callback: Callable[[int, str], None]):
        self._progress_callback = callback
    
    def set_status_callback(self, callback: Callable[[str], None]):
        self._status_callback = callback
    
    def stop_organization(self):
        self._should_stop = True
    
    def organize_folders(self, folder_paths: List[str], target_folder: str) -> Dict[str, int]:
        self._should_stop = False
        session_id = self.db.start_session()
        target_path = Path(target_folder)
        
        stats = {
            'total_files': 0,
            'organized_files': 0,
            'skipped_files': 0,
            'errors': 0,
            'duplicates': 0
        }
        
        try:
            self._update_status("Counting files...")
            total_files = sum(self._count_files(fp) for fp in folder_paths)
            stats['total_files'] = total_files
            processed_files = 0
            
            for folder_path in folder_paths:
                if self._should_stop:
                    break
                
                folder_stats = self._organize_folder(
                    folder_path, session_id, processed_files, total_files, target_path
                )
                
                for key in stats:
                    if key != 'total_files':
                        stats[key] += folder_stats.get(key, 0)
                
                processed_files += folder_stats.get('processed', 0)
            
            if not self._should_stop:
                self._update_status(f"Organization complete! Organized {stats['organized_files']} files")
            else:
                self._update_status("Organization stopped by user")
            
            return stats

        except Exception as e:
            self.logger.error(f"Error organizing folders: {e}", exc_info=True)
            raise

        finally:
            self.db.end_session(session_id)
    
    def _organize_folder(self, folder_path: str, session_id: str, 
                         processed_offset: int, total_files: int, target_folder: Path) -> Dict[str, int]:
        path = Path(folder_path)
        stats = {'organized_files': 0, 'skipped_files': 0, 'errors': 0, 'duplicates': 0, 'processed': 0}

        if not path.exists():
            self.logger.warning(f"Path does not exist: {folder_path}")
            return stats

        # If path is a file, process it directly
        if path.is_file():
            try:
                result = self._organize_file(path, target_folder, session_id)
                stats[result] += 1
                stats['processed'] = 1
            except Exception as e:
                self.logger.error(f"Error processing {path}: {e}", exc_info=True)
                stats['errors'] += 1
                stats['processed'] = 1
            return stats

        # Directory processing
        self._update_status(f"Organizing: {path.name}")
        files_to_process = list(path.rglob('*')) if self.config.get('organize_subdirs', False) else list(path.iterdir())
        files_to_process = [f for f in files_to_process if f.is_file()]

        for i, file_path in enumerate(files_to_process):
            if self._should_stop:
                break
            try:
                progress = int(((processed_offset + i + 1) / total_files) * 100) if total_files else 0
                self._update_progress(progress, f"Processing: {file_path.name}")

                result = self._organize_file(file_path, target_folder, session_id)
                stats[result] = stats.get(result, 0) + 1
                stats['processed'] += 1

            except Exception as e:
                self.logger.error(f"Error processing {file_path}: {e}", exc_info=True)
                stats['errors'] += 1
                stats['processed'] += 1
                self.db.log_operation(
                    session_id, 'organize', str(file_path),
                    success=False, error_message=str(e)
                )

        return stats
    
    def _organize_file(self, file_path: Path, target_folder: Path, session_id: str) -> str:
        if not file_path.exists():
            return 'skipped_files'
        
        category = self._get_file_category(file_path)
        category_folder = target_folder / category
        category_folder.mkdir(parents=True, exist_ok=True)
        
        destination = category_folder / file_path.name
        
        if destination.exists():
            conflict_resolution = self.config.get('conflict_resolution', 'rename')
            
            if conflict_resolution == 'skip':
                self.db.log_operation(
                    session_id, 'skip', str(file_path), str(destination),
                    category=category, success=True
                )
                return 'skipped_files'
            
            elif conflict_resolution == 'rename':
                destination = self._get_unique_filename(destination)
            
            elif conflict_resolution == 'overwrite':
                if self._files_are_identical(file_path, destination):
                    self.db.log_operation(
                        session_id, 'duplicate', str(file_path), str(destination),
                        category=category, success=True
                    )
                    return 'duplicates'
                else:
                    destination.unlink(missing_ok=True)
        
        file_size = file_path.stat().st_size
        file_hash = get_file_hash(file_path) if self.config.get('track_duplicates', False) else None
        metadata = get_file_metadata(file_path)
        
        try:
            shutil.move(str(file_path), str(destination))
            self.db.log_operation(
                session_id, 'move', str(file_path), str(destination),
                file_size=file_size, file_hash=file_hash,
                category=category, success=True, metadata=metadata
            )
            
            if file_hash:
                self.db.add_duplicate(file_hash, str(destination), file_size)
            
            return 'organized_files'
            
        except Exception as e:
            self.db.log_operation(
                session_id, 'move', str(file_path), str(destination),
                category=category, success=False, error_message=str(e)
            )
            raise
    
    def _get_file_category(self, file_path: Path) -> str:
        for rule in self.config.get('custom_rules', []):
            if self._match_custom_rule(file_path, rule):
                return rule['category']
        categories = self.config.get('categories', {})
        return get_file_category(file_path, categories)
    
    def _match_custom_rule(self, file_path: Path, rule: Dict) -> bool:
        rule_type = rule.get('type', 'extension')
        pattern = rule.get('pattern', '')
        
        if rule_type == 'extension':
            return file_path.suffix.lower() in [p.strip().lower() for p in pattern.split(',')]
        
        elif rule_type == 'regex':
            try:
                return bool(re.search(pattern, file_path.name, re.IGNORECASE))
            except re.error:
                return False
        
        elif rule_type == 'date':
            try:
                file_date = datetime.fromtimestamp(file_path.stat().st_mtime)
                rule_date = datetime.fromisoformat(pattern)
                return file_date >= rule_date
            except Exception:
                return False
        
        return False
    
    def _get_unique_filename(self, file_path: Path) -> Path:
        counter = 1
        stem = file_path.stem
        suffix = file_path.suffix
        parent = file_path.parent
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        new_path = file_path
        while new_path.exists():
            new_name = f"{stem}_{timestamp}_{counter:03d}{suffix}"
            new_path = parent / new_name
            counter += 1
        
        return new_path
    
    def _files_are_identical(self, file1: Path, file2: Path) -> bool:
        try:
            return get_file_hash(file1) == get_file_hash(file2)
        except Exception:
            return False
    
    def _count_files(self, folder_path: str) -> int:
        """Safely count files for both directories and single files."""
        path = Path(folder_path)
        if not path.exists():
            return 0
        if path.is_file():
            return 1
        if self.config.get('organize_subdirs', False):
            return sum(1 for f in path.rglob('*') if f.is_file())
        return sum(1 for f in path.iterdir() if f.is_file())
    
    def _update_progress(self, percentage: int, message: str = ""):
        if self._progress_callback:
            self._progress_callback(percentage, message)
            if message:
                self._update_status(message)
    
    def _update_status(self, message: str):
        if self._status_callback:
            self._status_callback(message)
        self.logger.info(message)
