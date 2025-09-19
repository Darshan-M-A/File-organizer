"""
Archive Utilities Module
Handles file compression and archiving features
"""

import zipfile
import shutil
from pathlib import Path
from typing import List, Optional
import logging
from datetime import datetime, timedelta
import os

class ArchiveManager:
    """Manages file compression and archiving operations"""
    
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
    
    def create_zip_archive(self, files: List[Path], archive_path: Path, 
                          compression_level: int = 6) -> bool:
        """Create a ZIP archive from a list of files"""
        try:
            with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED, 
                               compresslevel=compression_level) as zipf:
                for file_path in files:
                    if file_path.exists():
                        # Use relative path in archive
                        arcname = file_path.name
                        zipf.write(file_path, arcname)
                        self.logger.info(f"Added {file_path} to archive")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error creating ZIP archive: {e}")
            return False
    
    def create_folder_archive(self, folder_path: Path, archive_path: Path) -> bool:
        """Create a ZIP archive of an entire folder"""
        try:
            with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for file_path in folder_path.rglob('*'):
                    if file_path.is_file():
                        # Calculate relative path
                        arcname = file_path.relative_to(folder_path.parent)
                        zipf.write(file_path, arcname)
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error creating folder archive: {e}")
            return False
    
    def extract_archive(self, archive_path: Path, extract_to: Path) -> bool:
        """Extract a ZIP archive"""
        try:
            with zipfile.ZipFile(archive_path, 'r') as zipf:
                zipf.extractall(extract_to)
            
            self.logger.info(f"Extracted {archive_path} to {extract_to}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error extracting archive: {e}")
            return False
    
    def get_archive_info(self, archive_path: Path) -> dict:
        """Get information about a ZIP archive"""
        try:
            with zipfile.ZipFile(archive_path, 'r') as zipf:
                files = zipf.namelist()
                total_size = sum(info.file_size for info in zipf.infolist())
                compressed_size = sum(info.compress_size for info in zipf.infolist())
                
                return {
                    'file_count': len(files),
                    'total_size': total_size,
                    'compressed_size': compressed_size,
                    'compression_ratio': (compressed_size / total_size) * 100 if total_size > 0 else 0,
                    'files': files
                }
                
        except Exception as e:
            self.logger.error(f"Error getting archive info: {e}")
            return {}
    
    def auto_archive_old_files(self, folder_path: Path, days_old: int = 30) -> List[Path]:
        """Automatically archive files older than specified days"""
        cutoff_date = datetime.now() - timedelta(days=days_old)
        old_files = []
        archived_files = []
        
        try:
            # Find old files
            for file_path in folder_path.rglob('*'):
                if file_path.is_file():
                    mod_time = datetime.fromtimestamp(file_path.stat().st_mtime)
                    if mod_time < cutoff_date:
                        old_files.append(file_path)
            
            if not old_files:
                self.logger.info("No old files found for archiving")
                return []
            
            # Create archive
            archive_name = f"archived_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
            archive_path = folder_path / archive_name
            
            if self.create_zip_archive(old_files, archive_path):
                # Remove original files after successful archiving
                for file_path in old_files:
                    try:
                        file_path.unlink()
                        archived_files.append(file_path)
                    except Exception as e:
                        self.logger.warning(f"Could not remove {file_path}: {e}")
                
                self.logger.info(f"Archived {len(archived_files)} old files to {archive_path}")
            
            return archived_files
            
        except Exception as e:
            self.logger.error(f"Error in auto-archive process: {e}")
            return []
    
    def create_backup_archive(self, source_path: Path, backup_dir: Path) -> Optional[Path]:
        """Create a backup archive of a directory"""
        try:
            backup_dir.mkdir(parents=True, exist_ok=True)
            
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            archive_name = f"{source_path.name}_backup_{timestamp}.zip"
            archive_path = backup_dir / archive_name
            
            if self.create_folder_archive(source_path, archive_path):
                self.logger.info(f"Created backup archive: {archive_path}")
                return archive_path
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error creating backup archive: {e}")
            return None
    
    def cleanup_old_backups(self, backup_dir: Path, keep_count: int = 10):
        """Clean up old backup archives, keeping only the most recent ones"""
        try:
            if not backup_dir.exists():
                return
            
            # Find all backup archives
            backup_files = []
            for file_path in backup_dir.glob('*_backup_*.zip'):
                try:
                    backup_files.append((file_path, file_path.stat().st_mtime))
                except Exception:
                    continue
            
            # Sort by modification time (newest first)
            backup_files.sort(key=lambda x: x[1], reverse=True)
            
            # Remove excess backups
            if len(backup_files) > keep_count:
                for file_path, _ in backup_files[keep_count:]:
                    try:
                        file_path.unlink()
                        self.logger.info(f"Removed old backup: {file_path}")
                    except Exception as e:
                        self.logger.warning(f"Could not remove backup {file_path}: {e}")
        
        except Exception as e:
            self.logger.error(f"Error cleaning up backups: {e}")

class CompressionManager:
    """Manages different compression formats and operations"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.supported_formats = {
            '.zip': self._handle_zip,
            '.tar': self._handle_tar,
            '.gz': self._handle_gzip,
            '.bz2': self._handle_bzip2
        }
    
    def compress_files(self, files: List[Path], output_path: Path, 
                      format_type: str = 'zip') -> bool:
        """Compress files using specified format"""
        format_ext = f'.{format_type.lower()}'
        
        if format_ext not in self.supported_formats:
            self.logger.error(f"Unsupported compression format: {format_type}")
            return False
        
        try:
            handler = self.supported_formats[format_ext]
            return handler('compress', files, output_path)
        except Exception as e:
            self.logger.error(f"Compression error: {e}")
            return False
    
    def decompress_file(self, archive_path: Path, extract_to: Path) -> bool:
        """Decompress archive file"""
        format_ext = archive_path.suffix.lower()
        
        if format_ext not in self.supported_formats:
            self.logger.error(f"Unsupported archive format: {format_ext}")
            return False
        
        try:
            handler = self.supported_formats[format_ext]
            return handler('decompress', [archive_path], extract_to)
        except Exception as e:
            self.logger.error(f"Decompression error: {e}")
            return False
    
    def _handle_zip(self, operation: str, files: List[Path], target_path: Path) -> bool:
        """Handle ZIP format operations"""
        if operation == 'compress':
            try:
                with zipfile.ZipFile(target_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                    for file_path in files:
                        if file_path.exists():
                            zipf.write(file_path, file_path.name)
                return True
            except Exception as e:
                self.logger.error(f"ZIP compression error: {e}")
                return False
        
        elif operation == 'decompress':
            try:
                with zipfile.ZipFile(files[0], 'r') as zipf:
                    zipf.extractall(target_path)
                return True
            except Exception as e:
                self.logger.error(f"ZIP decompression error: {e}")
                return False
        
        return False
    
    def _handle_tar(self, operation: str, files: List[Path], target_path: Path) -> bool:
        """Handle TAR format operations"""
        import tarfile
        
        if operation == 'compress':
            try:
                with tarfile.open(target_path, 'w') as tar:
                    for file_path in files:
                        if file_path.exists():
                            tar.add(file_path, arcname=file_path.name)
                return True
            except Exception as e:
                self.logger.error(f"TAR compression error: {e}")
                return False
        
        elif operation == 'decompress':
            try:
                with tarfile.open(files[0], 'r') as tar:
                    tar.extractall(target_path)
                return True
            except Exception as e:
                self.logger.error(f"TAR decompression error: {e}")
                return False
        
        return False
    
    def _handle_gzip(self, operation: str, files: List[Path], target_path: Path) -> bool:
        """Handle GZIP format operations"""
        import gzip
        
        if operation == 'compress' and len(files) == 1:
            try:
                with open(files[0], 'rb') as f_in:
                    with gzip.open(target_path, 'wb') as f_out:
                        shutil.copyfileobj(f_in, f_out)
                return True
            except Exception as e:
                self.logger.error(f"GZIP compression error: {e}")
                return False
        
        elif operation == 'decompress':
            try:
                with gzip.open(files[0], 'rb') as f_in:
                    with open(target_path / files[0].stem, 'wb') as f_out:
                        shutil.copyfileobj(f_in, f_out)
                return True
            except Exception as e:
                self.logger.error(f"GZIP decompression error: {e}")
                return False
        
        return False
    
    def _handle_bzip2(self, operation: str, files: List[Path], target_path: Path) -> bool:
        """Handle BZIP2 format operations"""
        import bz2
        
        if operation == 'compress' and len(files) == 1:
            try:
                with open(files[0], 'rb') as f_in:
                    with bz2.BZ2File(target_path, 'wb') as f_out:
                        shutil.copyfileobj(f_in, f_out)
                return True
            except Exception as e:
                self.logger.error(f"BZIP2 compression error: {e}")
                return False
        
        elif operation == 'decompress':
            try:
                with bz2.BZ2File(files[0], 'rb') as f_in:
                    with open(target_path / files[0].stem, 'wb') as f_out:
                        shutil.copyfileobj(f_in, f_out)
                return True
            except Exception as e:
                self.logger.error(f"BZIP2 decompression error: {e}")
                return False
        
        return False
    
    def get_compression_ratio(self, original_path: Path, compressed_path: Path) -> float:
        """Calculate compression ratio between original and compressed files"""
        try:
            original_size = original_path.stat().st_size
            compressed_size = compressed_path.stat().st_size
            
            if original_size == 0:
                return 0.0
            
            return (compressed_size / original_size) * 100
            
        except Exception as e:
            self.logger.error(f"Error calculating compression ratio: {e}")
            return 0.0