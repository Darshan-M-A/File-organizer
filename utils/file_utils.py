"""
File Utility Functions
Common file operations and utilities
"""

import hashlib
import mimetypes
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime
import os

def get_file_category(file_path: Path, categories: Dict[str, List[str]]) -> str:
    """Determine file category based on extension"""
    extension = file_path.suffix.lower()
    
    for category, extensions in categories.items():
        if extension in [ext.lower() for ext in extensions]:
            return category
    
    return "Others"

def get_file_hash(file_path: Path, algorithm: str = 'md5') -> str:
    """Calculate file hash for duplicate detection"""
    hash_func = hashlib.new(algorithm)
    
    try:
        with open(file_path, 'rb') as f:
            # Read file in chunks for memory efficiency
            for chunk in iter(lambda: f.read(8192), b""):
                hash_func.update(chunk)
        
        return hash_func.hexdigest()
    except Exception:
        return ""

def get_file_metadata(file_path: Path) -> Dict[str, Any]:
    """Extract file metadata"""
    try:
        stat = file_path.stat()
        
        metadata = {
            'size': stat.st_size,
            'created': datetime.fromtimestamp(stat.st_ctime).isoformat(),
            'modified': datetime.fromtimestamp(stat.st_mtime).isoformat(),
            'accessed': datetime.fromtimestamp(stat.st_atime).isoformat(),
            'extension': file_path.suffix.lower(),
            'mime_type': mimetypes.guess_type(str(file_path))[0]
        }
        
        return metadata
    except Exception:
        return {}

def format_file_size(size_bytes: float) -> str:
    """Format file size in human readable format"""
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes /= 1024.0
        i += 1
    
    return f"{size_bytes:.1f} {size_names[i]}"

def is_hidden_file(file_path: Path) -> bool:
    """Check if file is hidden (starts with . on Unix-like systems)"""
    return file_path.name.startswith('.')

def get_safe_filename(filename: str) -> str:
    """Generate a safe filename by removing invalid characters"""
    invalid_chars = '<>:"/\\|?*'
    safe_filename = filename
    
    for char in invalid_chars:
        safe_filename = safe_filename.replace(char, '_')
    
    # Remove multiple consecutive underscores
    while '__' in safe_filename:
        safe_filename = safe_filename.replace('__', '_')
    
    return safe_filename.strip('_')

def ensure_unique_path(file_path: Path) -> Path:
    """Ensure the path is unique by adding counter if needed"""
    if not file_path.exists():
        return file_path
    
    counter = 1
    stem = file_path.stem
    suffix = file_path.suffix
    parent = file_path.parent
    
    while file_path.exists():
        new_name = f"{stem}_{counter:03d}{suffix}"
        file_path = parent / new_name
        counter += 1
    
    return file_path

def get_directory_size(directory_path: Path) -> int:
    """Calculate total size of directory including subdirectories"""
    total_size = 0
    
    try:
        for dirpath, dirnames, filenames in os.walk(directory_path):
            for filename in filenames:
                file_path = Path(dirpath) / filename
                try:
                    total_size += file_path.stat().st_size
                except (OSError, FileNotFoundError):
                    continue
    except Exception:
        pass
    
    return total_size

def copy_file_with_metadata(source: Path, destination: Path):
    """Copy file preserving metadata"""
    import shutil
    
    # Ensure destination directory exists
    destination.parent.mkdir(parents=True, exist_ok=True)
    
    # Copy file with metadata
    shutil.copy2(str(source), str(destination))

def move_file_safe(source: Path, destination: Path):
    """Safely move file with error handling"""
    try:
        # Ensure destination directory exists
        destination.parent.mkdir(parents=True, exist_ok=True)
        
        # Move file
        source.rename(destination)
        return True
    except Exception:
        # Try copy then delete if rename fails (cross-device moves)
        try:
            copy_file_with_metadata(source, destination)
            source.unlink()
            return True
        except Exception:
            return False

def validate_file_path(file_path: str) -> bool:
    """Validate if file path is valid and accessible"""
    try:
        path = Path(file_path)
        return path.exists() and path.is_file()
    except Exception:
        return False

def validate_directory_path(dir_path: str) -> bool:
    """Validate if directory path is valid and accessible"""
    try:
        path = Path(dir_path)
        return path.exists() and path.is_dir()
    except Exception:
        return False

def get_file_type_icon(file_path: Path) -> str:
    """Get appropriate icon/emoji for file type"""
    extension = file_path.suffix.lower()
    
    icon_map = {
        # Images
        '.jpg': '🖼️', '.jpeg': '🖼️', '.png': '🖼️', '.gif': '🖼️',
        '.bmp': '🖼️', '.tiff': '🖼️', '.webp': '🖼️',
        
        # Videos
        '.mp4': '🎥', '.avi': '🎥', '.mkv': '🎥', '.mov': '🎥',
        '.wmv': '🎥', '.flv': '🎥', '.webm': '🎥',
        
        # Audio
        '.mp3': '🎵', '.wav': '🎵', '.flac': '🎵', '.aac': '🎵',
        '.ogg': '🎵', '.m4a': '🎵',
        
        # Documents
        '.pdf': '📄', '.doc': '📝', '.docx': '📝', '.txt': '📝',
        '.rtf': '📝', '.odt': '📝', '.xls': '📊', '.xlsx': '📊',
        
        # Archives
        '.zip': '📦', '.rar': '📦', '.7z': '📦', '.tar': '📦',
        '.gz': '📦', '.bz2': '📦',
        
        # Executables
        '.exe': '⚙️', '.msi': '⚙️', '.dmg': '⚙️', '.deb': '⚙️',
        '.rpm': '⚙️', '.app': '⚙️'
    }
    
    return icon_map.get(extension, '📄')