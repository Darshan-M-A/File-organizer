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
    
    def __init__(self, config, database: DatabaseManager):
        self.config = config
        self.db = database
        self.logger = logging.getLogger(__name__)
        self._progress_callback: Optional[Callable] = None
        self._status_callback: Optional[Callable] = None
        self._should_stop = False
    
    def set_progress_callback(self, callback: Callable[[int, str], None]):
        """Set callback for progress updates"""
        self._progress_callback = callback
    
    def set_status_callback(self, callback: Callable[[str], None]):
        """Set callback for status updates"""
        self._status_callback = callback
    
    def stop_organization(self):
        """Signal to stop the organization process"""
        self._should_stop = True
    
    def organize_folders(self, folder_paths: List[str]) -> Dict[str, int]:
        """Organize multiple folders"""
        self._should_stop = False
        session_id = self.db.start_session()
        
        try:
            stats = {
                'total_files': 0,
                'organized_files': 0,
                'skipped_files': 0,
                'errors': 0,
                'duplicates': 0
            }
            
            # Count total files first for progress tracking
            self._update_status("Counting files...")
            total_files = 0
            for folder_path in folder_paths:
                total_files += self._count_files(folder_path)
            
            stats['total_files'] = total_files
            processed_files = 0
            
            # Process each folder
            for folder_path in folder_paths:
                if self._should_stop:
                    break
                    
                folder_stats = self._organize_folder(
                    folder_path, session_id, processed_files, total_files
                )
                
                for key in stats:
                    if key != 'total_files':
                        stats[key] += folder_stats.get(key, 0)
                
                processed_files += folder_stats.get('processed', 0)
            
            self.db.end_session(session_id)
            
            if not self._should_stop:
                self._update_status(f"Organization complete! Processed {stats['organized_files']} files")
            else:
                self._update_status("Organization stopped by user")
            
            return stats
            
        except Exception as e:
            self.logger.error(f"Error organizing folders: {e}")
            self.db.end_session(session_id)
            raise
    
    def _organize_folder(self, folder_path: str, session_id: str, 
                        processed_offset: int, total_files: int) -> Dict[str, int]:
        """Organize a single folder"""
        folder = Path(folder_path)
        if not folder.exists() or not folder.is_dir():
            raise ValueError(f"Invalid folder path: {folder_path}")
        
        stats = {
            'organized_files': 0,
            'skipped_files': 0,
            'errors': 0,
            'duplicates': 0,
            'processed': 0
        }
        
        self._update_status(f"Organizing: {folder.name}")
        
        # Get all files to process
        files_to_process = []
        if self.config.get('organize_subdirs', False):
            files_to_process = list(folder.rglob('*'))
        else:
            files_to_process = list(folder.iterdir())
        
        files_to_process = [f for f in files_to_process if f.is_file()]
        
        for i, file_path in enumerate(files_to_process):
            if self._should_stop:
                break
            
            try:
                # Update progress
                progress = int(((processed_offset + i + 1) / total_files) * 100)
                self._update_progress(progress, f"Processing: {file_path.name}")
                
                result = self._organize_file(file_path, folder, session_id)
                stats[result] += 1
                stats['processed'] += 1
                
            except Exception as e:
                self.logger.error(f"Error processing {file_path}: {e}")
                stats['errors'] += 1
                stats['processed'] += 1
                
                self.db.log_operation(
                    session_id, 'organize', str(file_path),
                    success=False, error_message=str(e)
                )
        
        return stats
    
    def _organize_file(self, file_path: Path, base_folder: Path, session_id: str) -> str:
        """Organize a single file"""
        # Skip if file doesn't exist
        if not file_path.exists():
            return 'skipped_files'
        
        # Get file category
        category = self._get_file_category(file_path)
        
        # Get target folder from config or use base_folder
        target_base = Path(self.config.get('target_folder', str(base_folder)))
        
        # Create category folder in target location
        category_folder = target_base / category
        category_folder.mkdir(exist_ok=True)
        
        # Determine destination path
        destination = category_folder / file_path.name
        
        # Handle conflicts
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
                # Check if files are identical to avoid unnecessary operations
                if self._files_are_identical(file_path, destination):
                    self.db.log_operation(
                        session_id, 'duplicate', str(file_path), str(destination),
                        category=category, success=True
                    )
                    return 'duplicates'
        
        # Get file metadata before moving
        file_size = file_path.stat().st_size
        file_hash = get_file_hash(file_path) if self.config.get('track_duplicates', False) else None
        metadata = get_file_metadata(file_path)
        
        # Move the file
        try:
            shutil.move(str(file_path), str(destination))
            
            # Log the operation
            self.db.log_operation(
                session_id, 'move', str(file_path), str(destination),
                file_size=file_size, file_hash=file_hash,
                category=category, success=True, metadata=metadata
            )
            
            # Track duplicates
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
        """Determine file category using rules and custom logic"""
        # Check custom rules first
        for rule in self.config.get('custom_rules', []):
            if self._match_custom_rule(file_path, rule):
                return rule['category']
        
        # Use default category matching
        return get_file_category(file_path, self.config.get_categories())
    
    def _match_custom_rule(self, file_path: Path, rule: Dict) -> bool:
        """Check if file matches a custom rule"""
        rule_type = rule.get('type', 'extension')
        pattern = rule.get('pattern', '')
        
        if rule_type == 'extension':
            return file_path.suffix.lower() in pattern.lower().split(',')
        
        elif rule_type == 'regex':
            return bool(re.search(pattern, file_path.name, re.IGNORECASE))
        
        elif rule_type == 'date':
            try:
                file_date = datetime.fromtimestamp(file_path.stat().st_mtime)
                rule_date = datetime.fromisoformat(pattern)
                return file_date >= rule_date
            except:
                return False
        
        return False
    
    def _get_unique_filename(self, file_path: Path) -> Path:
        """Generate unique filename by adding timestamp"""
        counter = 1
        stem = file_path.stem
        suffix = file_path.suffix
        parent = file_path.parent
        
        while file_path.exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            new_name = f"{stem}_{timestamp}_{counter:03d}{suffix}"
            file_path = parent / new_name
            counter += 1
        
        return file_path
    
    def _files_are_identical(self, file1: Path, file2: Path) -> bool:
        """Check if two files are identical using hash comparison"""
        try:
            return get_file_hash(file1) == get_file_hash(file2)
        except:
            return False
    
    def _count_files(self, folder_path: str) -> int:
        """Count files in folder for progress tracking"""
        folder = Path(folder_path)
        if not folder.exists():
            return 0
        
        if self.config.get('organize_subdirs', False):
            return sum(1 for f in folder.rglob('*') if f.is_file())
        else:
            return sum(1 for f in folder.iterdir() if f.is_file())
    
    def _update_progress(self, percentage: int, message: str = ""):
        """Update progress callback"""
        if self._progress_callback:
            self._progress_callback("set_value", percentage)
            if message:
                self._update_status(message)
    
    def _update_status(self, message: str):
        """Update status callback"""
        if self._status_callback:
            self._status_callback(message)
        self.logger.info(message)