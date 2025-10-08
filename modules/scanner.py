"""
File Scanner Module (patched)

This version is based on the user's original file (scanner.py). Key fixes:
- Robust archive handling (checks zip/tar validity before opening, avoids BadZipFile propagation)
- Skips obvious system files (Recycle Bin/System Volume Information) for archive inspection
- Handles tar/gz/bz2 archives using tarfile when possible
- Avoids inspecting very large archives to prevent long hangs / excessive memory
- Better logging and structured metadata on invalid/unsupported archives

Apply this file by replacing your existing scanner.py with this content.
"""

import os
import hashlib
import mimetypes
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Set, cast
import logging
from datetime import datetime
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

# Pillow imports guarded and defaulted so static analyzers don't complain
try:
    from PIL import Image  # type: ignore
    from PIL.ExifTags import TAGS as PIL_TAGS  # type: ignore
    PIL_AVAILABLE = True
    ImageType: Any = Image
    TAGS: Dict[Any, Any] = PIL_TAGS  # keep name TAGS for compatibility
except Exception:  # broad except as we want to be robust when PIL missing
    ImageType = None
    TAGS = {}
    PIL_AVAILABLE = False


class FileScanner:
    """Advanced file scanner with metadata extraction and analysis"""

    # maximum archive size to inspect in bytes (default 2 GiB)
    MAX_ARCHIVE_INSPECT_SIZE = 2 * 1024 * 1024 * 1024

    def __init__(self, config: Any):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.max_workers = self._safe_get(config, 'max_workers', 4)
        self._scan_cancelled = False

    # ---------------------- Public API ----------------------
    def scan_directory(self, directory_path: Path, recursive: bool = True,
                       include_hidden: bool = False) -> Dict[str, Any]:
        """Comprehensive directory scan with detailed analysis"""
        self._scan_cancelled = False
        start_time = time.time()

        scan_results: Dict[str, Any] = {
            'directory': str(directory_path),
            'scan_time': datetime.now().isoformat(),
            'recursive': recursive,
            'include_hidden': include_hidden,
            'files': [],
            'statistics': {
                'total_files': 0,
                'total_size': 0,
                'file_types': {},
                'categories': {},
                'largest_files': [],
                'oldest_files': [],
                'newest_files': [],
                'empty_files': [],
                'duplicate_groups': {}
            },
            'errors': []
        }

        if not directory_path.exists():
            raise ValueError(f"Directory does not exist: {directory_path}")

        files_to_scan = self._get_files_list(directory_path, recursive, include_hidden)
        scan_results['statistics']['total_files'] = len(files_to_scan)

        # Scan files with threading
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_file = {executor.submit(self._scan_single_file, p): p for p in files_to_scan}

            for future in as_completed(future_to_file):
                if self._scan_cancelled:
                    break

                file_path = future_to_file[future]
                try:
                    file_info = future.result()
                    if file_info:
                        scan_results['files'].append(file_info)
                        self._update_statistics(scan_results['statistics'], file_info)
                except Exception as e:  # capture per-file errors
                    error_info = {
                        'file': str(file_path),
                        'error': str(e),
                        'timestamp': datetime.now().isoformat()
                    }
                    scan_results['errors'].append(error_info)
                    self.logger.exception(f"Error scanning {file_path}")

        # Post-process statistics
        self._finalize_statistics(scan_results['statistics'])

        scan_duration = time.time() - start_time
        scan_results['scan_duration'] = scan_duration

        self.logger.info(f"Directory scan completed in {scan_duration:.2f} seconds")
        return scan_results

    # ---------------------- Helpers ----------------------
    def _get_files_list(self, directory_path: Path, recursive: bool, include_hidden: bool) -> List[Path]:
        """Get list of files to scan. Always returns a stable list."""
        files: List[Path] = []
        try:
            if recursive:
                # rglob will walk recursively; filter hidden files afterwards
                for file_path in directory_path.rglob('*'):
                    if file_path.is_file():
                        if include_hidden or not self._is_hidden_file(file_path):
                            files.append(file_path)
            else:
                for file_path in directory_path.iterdir():
                    if file_path.is_file():
                        if include_hidden or not self._is_hidden_file(file_path):
                            files.append(file_path)
        except Exception:
            self.logger.exception("Error getting files list")

        # Sort for deterministic processing order
        files.sort()
        return files

    def _is_hidden_file(self, file_path: Path) -> bool:
        """Check if file is hidden (basic check)."""
        return file_path.name.startswith('.')

    def _scan_single_file(self, file_path: Path) -> Optional[Dict[str, Any]]:
        """Scan a single file and extract metadata"""
        try:
            if not file_path.exists():
                return None

            stat = file_path.stat()

            file_info: Dict[str, Any] = {
                'path': str(file_path),
                'name': file_path.name,
                'extension': file_path.suffix.lower(),
                'size': stat.st_size,
                'created': datetime.fromtimestamp(stat.st_ctime).isoformat(),
                'modified': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                'accessed': datetime.fromtimestamp(stat.st_atime).isoformat(),
                'mime_type': mimetypes.guess_type(str(file_path))[0],
                'is_empty': stat.st_size == 0,
                'hash': None,
                'metadata': {}
            }

            # Calculate hash for duplicate detection (skip huge files)
            if 0 < stat.st_size < 100 * 1024 * 1024:
                file_info['hash'] = self._calculate_file_hash(file_path)

            # Extract file-specific metadata
            file_info['metadata'] = self._extract_metadata(file_path, file_info)

            # Categorize file
            file_info['category'] = self._categorize_file(file_path)

            return file_info

        except Exception:
            self.logger.exception(f"Error scanning file {file_path}")
            return None

    def _calculate_file_hash(self, file_path: Path, algorithm: str = 'md5') -> str:
        """Calculate file hash safely."""
        try:
            hash_func = hashlib.new(algorithm)
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(8192), b""):
                    hash_func.update(chunk)
            return hash_func.hexdigest()
        except Exception:
            self.logger.exception("Error calculating file hash")
            return ""

    def _extract_metadata(self, file_path: Path, file_info: Dict[str, Any]) -> Dict[str, Any]:
        """Extract file-specific metadata"""
        metadata: Dict[str, Any] = {}

        try:
            # Image metadata
            if self._is_image_file(file_path) and PIL_AVAILABLE and ImageType is not None:
                metadata.update(self._extract_image_metadata(file_path))

            # Text file metadata
            elif self._is_text_file(file_path):
                metadata.update(self._extract_text_metadata(file_path))

            # Archive metadata
            elif self._is_archive_file(file_path):
                metadata.update(self._extract_archive_metadata(file_path))

        except Exception:
            self.logger.exception(f"Error extracting metadata for {file_path}")

        return metadata

    def _extract_image_metadata(self, file_path: Path) -> Dict[str, Any]:
        """Extract image metadata using Pillow safely."""
        metadata: Dict[str, Any] = {}

        if not PIL_AVAILABLE:
            return metadata

        try:
            # Quick sanity check – read first 512 bytes to confirm it looks like an image
            with open(file_path, 'rb') as f:
                header = f.read(512)
                if not header or not any(sig in header for sig in [b'\xff\xd8', b'PNG', b'GIF']):
                    # Not a recognizable image header
                    self.logger.debug(f"Skipping invalid image header: {file_path}")
                    metadata['valid'] = False
                    metadata['error'] = 'unrecognized image header'
                    return metadata

            # Safe open
            with Image.open(file_path) as img:  # type: ignore
                img.verify()  # quick check for corruption
                img.close()
                # reopen after verify to read info
                with Image.open(file_path) as img2: # type: ignore
                    width, height = getattr(img2, "width", None), getattr(img2, "height", None)
                    if width and height:
                        metadata["dimensions"] = f"{width}x{height}"
                    metadata["format"] = getattr(img2, "format", None)
                    metadata["mode"] = getattr(img2, "mode", None)

                    # EXIF extraction
                    exif_func = getattr(img2, "_getexif", None)
                    if callable(exif_func):
                        exif_result = exif_func()
                        if isinstance(exif_result, dict):
                            exif_data = {str(TAGS.get(t, t)): str(v) for t, v in exif_result.items()}
                            if exif_data:
                                metadata["exif"] = exif_data
                    metadata["valid"] = True

        except Exception as e:
            # Don't raise — just record and move on
            self.logger.debug(f"Skipping unreadable image {file_path}: {e}")
            metadata['valid'] = False
            metadata['error'] = str(e)

        return metadata


    def _extract_text_metadata(self, file_path: Path) -> Dict[str, Any]:
        """Extract text file metadata"""
        metadata: Dict[str, Any] = {}

        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read(1024)  # Read first 1KB safely
                lines = content.split('\n')

                metadata['line_count_sample'] = len(lines)
                metadata['char_count_sample'] = len(content)
                metadata['encoding'] = 'utf-8'

                # Try to detect if it's a code file from extension
                suffix = file_path.suffix.lower()
                if suffix in {'.py', '.js', '.html', '.css', '.java', '.cpp'}:
                    metadata['file_type'] = 'code'
                    metadata['language'] = suffix.lstrip('.')

        except Exception:
            self.logger.exception(f"Error extracting text metadata for {file_path}")

        return metadata

    def _extract_archive_metadata(self, file_path: Path) -> Dict[str, Any]:
        """Extract archive metadata safely and defensively.

        - Uses zipfile.is_zipfile / tarfile.is_tarfile before opening
        - Skips obvious system directories like $RECYCLE.BIN and "System Volume Information"
        - Avoids inspecting very large archives (configurable via MAX_ARCHIVE_INSPECT_SIZE)
        - Returns structured metadata with 'valid' flag and helpful 'error' or 'warning' keys
        """
        metadata: Dict[str, Any] = {}

        try:
            suffix = file_path.suffix.lower()

            # Skip inspecting archives located in well-known system folders to avoid weird files
            try:
                parts_lower = [p.lower() for p in file_path.parts]
                if any(p.startswith('$recycle.bin') or p == 'system volume information' for p in parts_lower):
                    self.logger.debug(f"Skipping archive inspection for system file: {file_path}")
                    return metadata
            except Exception:
                # if parts access fails for any reason, we continue with caution
                pass

            # ZIP handling
            if suffix == '.zip':
                import zipfile

                # quick validation
                try:
                    if not zipfile.is_zipfile(file_path):
                        metadata['archive_type'] = 'zip'
                        metadata['valid'] = False
                        metadata['error'] = 'not a valid zip file'
                        return metadata
                except Exception as e:
                    # If is_zipfile fails due to I/O/permissions we mark invalid but don't raise
                    self.logger.warning(f"zipfile.is_zipfile() failed for {file_path}: {e}")
                    metadata['archive_type'] = 'zip'
                    metadata['valid'] = False
                    metadata['error'] = 'is_zipfile check failed'
                    return metadata

                # check size before attempting to open
                try:
                    comp_size = file_path.stat().st_size
                except Exception:
                    comp_size = None

                if comp_size and comp_size > self.MAX_ARCHIVE_INSPECT_SIZE:
                    metadata['archive_type'] = 'zip'
                    metadata['valid'] = True
                    metadata['compressed_size'] = comp_size
                    metadata['warning'] = f"Archive too large to inspect ({self._format_size(comp_size)})"
                    return metadata

                # safe open
                try:
                    with zipfile.ZipFile(file_path, 'r') as zf:
                        metadata['archive_type'] = 'zip'
                        metadata['valid'] = True
                        namelist = zf.namelist()
                        metadata['file_count'] = len(namelist)
                        metadata['compressed_size'] = comp_size if comp_size is not None else file_path.stat().st_size

                        # Calculate uncompressed size with defensive coding
                        try:
                            uncompressed_size = sum((info.file_size for info in zf.infolist()))
                        except Exception:
                            uncompressed_size = 0

                        metadata['uncompressed_size'] = uncompressed_size
                        if uncompressed_size > 0:
                            compression_ratio = (metadata['compressed_size'] / uncompressed_size) * 100
                            metadata['compression_ratio'] = f"{compression_ratio:.1f}%"
                except zipfile.BadZipFile as bz:
                    self.logger.warning(f"Bad zip file ({file_path}): {bz}")
                    metadata['archive_type'] = 'zip'
                    metadata['valid'] = False
                    metadata['error'] = 'bad zip file'
                except Exception:
                    self.logger.exception(f"Error reading zip archive {file_path}")
                    metadata['archive_type'] = 'zip'
                    metadata.setdefault('error', 'exception while reading zip')

            # TAR / GZ / BZ2 handling using tarfile
            elif suffix in {'.tar', '.gz', '.bz2', '.tgz'}:
                import tarfile
                try:
                    if not tarfile.is_tarfile(file_path):
                        metadata['archive_type'] = suffix.lstrip('.')
                        metadata['valid'] = False
                        metadata['error'] = 'not a valid tar-like archive'
                        return metadata
                except Exception as e:
                    self.logger.warning(f"tarfile.is_tarfile() failed for {file_path}: {e}")
                    metadata['archive_type'] = suffix.lstrip('.')
                    metadata['valid'] = False
                    metadata['error'] = 'is_tarfile check failed'
                    return metadata

                try:
                    with tarfile.open(file_path, 'r:*') as tf:
                        members = tf.getmembers()
                        metadata['archive_type'] = 'tar'
                        metadata['valid'] = True
                        metadata['file_count'] = len(members)
                        try:
                            metadata['compressed_size'] = file_path.stat().st_size
                        except Exception:
                            metadata['compressed_size'] = None

                        try:
                            uncompressed_size = sum((m.size for m in members if hasattr(m, 'size')))
                        except Exception:
                            uncompressed_size:Any = 0

                        metadata['uncompressed_size'] = uncompressed_size
                        if uncompressed_size > 0 and metadata.get('compressed_size'):
                            compression_ratio = (metadata['compressed_size'] / uncompressed_size) * 100
                            metadata['compression_ratio'] = f"{compression_ratio:.1f}%"
                except Exception:
                    self.logger.exception(f"Error reading tar archive {file_path}")
                    metadata['archive_type'] = 'tar'
                    metadata.setdefault('error', 'exception while reading tar archive')

            # RAR / 7Z are not supported natively without extra libraries
            elif suffix in {'.rar', '.7z'}:
                metadata['archive_type'] = suffix.lstrip('.')
                metadata['valid'] = False
                metadata['error'] = 'unsupported archive type (no native parser)'

        except Exception:
            # Catch-all to ensure we never propagate archive parsing exceptions
            self.logger.exception(f"Unexpected error extracting archive metadata for {file_path}")
            metadata.setdefault('error', 'unexpected exception during archive inspection')

        return metadata

    # ---------------------- Type checks ----------------------
    def _is_image_file(self, file_path: Path) -> bool:
        image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp'}
        return file_path.suffix.lower() in image_extensions

    def _is_text_file(self, file_path: Path) -> bool:
        text_extensions = {'.txt', '.md', '.py', '.js', '.html', '.css', '.json', '.xml', '.csv'}
        return file_path.suffix.lower() in text_extensions

    def _is_archive_file(self, file_path: Path) -> bool:
        archive_extensions = {'.zip', '.rar', '.7z', '.tar', '.gz', '.bz2'}
        return file_path.suffix.lower() in archive_extensions

    def _categorize_file(self, file_path: Path) -> str:
        """Categorize file based on extension. Config may be dict-like or provide get_categories()."""
        categories = self._get_categories_from_config()
        extension = file_path.suffix.lower()

        for category, extensions in categories.items():
            # allow extensions to be a list or comma-separated string
            exts = []
            if isinstance(extensions, (list, tuple, set)):
                exts = [e.lower() for e in extensions]
            elif isinstance(extensions, str):
                exts = [e.strip().lower() for e in extensions.split(',') if e.strip()]

            if extension in exts:
                return category

        return "Others"

    def _update_statistics(self, stats: Dict[str, Any], file_info: Dict[str, Any]):
        """Update scan statistics with file info"""
        # Update total size
        stats['total_size'] += file_info.get('size', 0)

        # Update file types
        ext = file_info.get('extension', '')
        stats['file_types'][ext] = stats['file_types'].get(ext, 0) + 1

        # Update categories
        category = file_info.get('category', 'Others')
        stats['categories'][category] = stats['categories'].get(category, 0) + 1

        # Track empty files
        if file_info.get('is_empty'):
            stats['empty_files'].append({'path': file_info.get('path'), 'name': file_info.get('name')})

        # Track for largest files (keep top 10)
        lf = stats['largest_files']
        cur = {'path': file_info.get('path'), 'name': file_info.get('name'), 'size': file_info.get('size', 0)}
        if len(lf) < 10:
            lf.append(cur)
        else:
            min_file = min(lf, key=lambda x: x['size'])
            if cur['size'] > min_file['size']:
                lf.remove(min_file)
                lf.append(cur)

        # Track duplicates by hash
        hash_val = file_info.get('hash')
        if hash_val:
            dg = stats['duplicate_groups']
            if hash_val not in dg:
                dg[hash_val] = []
            dg[hash_val].append({'path': file_info.get('path'), 'name': file_info.get('name'), 'size': file_info.get('size')})

    def _finalize_statistics(self, stats: Dict[str, Any]):
        """Finalize statistics after scanning"""
        # Sort largest files by size
        stats['largest_files'].sort(key=lambda x: x['size'], reverse=True)

        # Remove non-duplicate groups
        stats['duplicate_groups'] = {h: files for h, files in stats['duplicate_groups'].items() if len(files) > 1}

        # Format total size
        stats['total_size_formatted'] = self._format_size(stats.get('total_size', 0))

    def _format_size(self, size_bytes: float) -> str:
        """Format file size in human readable format"""
        try:
            for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
                if size_bytes < 1024.0:
                    return f"{size_bytes:.1f} {unit}"
                size_bytes /= 1024.0
            return f"{size_bytes:.1f} PB"
        except Exception:
            return "0 B"

    def cancel_scan(self):
        """Cancel ongoing scan"""
        self._scan_cancelled = True
        self.logger.info("File scan cancelled")

    def export_scan_results(self, scan_results: Dict[str, Any],
                            output_path: Path, format_type: str = 'json') -> bool:
        """Export scan results to file"""
        try:
            # Ensure parent dir exists
            out_dir = output_path.parent
            if not out_dir.exists():
                out_dir.mkdir(parents=True, exist_ok=True)

            if format_type.lower() == 'json':
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(scan_results, f, indent=2, ensure_ascii=False)

            elif format_type.lower() == 'csv':
                import csv
                with open(output_path, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)

                    # Write header
                    writer.writerow(['Path', 'Name', 'Size', 'Category', 'Modified', 'Hash'])

                    # Write file data
                    for file_info in scan_results.get('files', []):
                        writer.writerow([
                            file_info.get('path', ''),
                            file_info.get('name', ''),
                            file_info.get('size', ''),
                            file_info.get('category', ''),
                            file_info.get('modified', ''),
                            file_info.get('hash', '')
                        ])

            self.logger.info(f"Scan results exported to {output_path}")
            return True

        except Exception:
            self.logger.exception("Error exporting scan results")
            return False

    # ---------------------- Config helpers ----------------------
    def _get_categories_from_config(self) -> Dict[str, Any]:
        """Try to get categories mapping from config in a robust way."""
        # If config is dict-like
        try:
            # Prefer method get_categories if provided
            get_cats = getattr(self.config, 'get_categories', None)
            if callable(get_cats):
                cats = get_cats()
                if isinstance(cats, dict):
                    return cats

            # Fallback to attribute
            cats_attr = getattr(self.config, 'categories', None)
            if isinstance(cats_attr, dict):
                return cats_attr

            # If config is a dict
            if isinstance(self.config, dict):
                return self.config.get('categories', {}) or {}

        except Exception:
            self.logger.exception("Error reading categories from config")

        # Default categories (safe fallback)
        return {
            'Images': ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp'],
            'Documents': ['.pdf', '.docx', '.doc', '.txt', '.md'],
            'Archives': ['.zip', '.tar', '.gz', '.bz2'],
            'Code': ['.py', '.js', '.java', '.cpp', '.html', '.css']
        }

    @staticmethod
    def _safe_get(obj: Any, key: str, default: Any) -> Any:
        """Helper to read simple dict-like config keys safely."""
        try:
            if isinstance(obj, dict):
                return obj.get(key, default)
            return getattr(obj, key, default)
        except Exception:
            return default


class SystemScanner:
    """System-wide file scanning and analysis"""

    def __init__(self, config: Any):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.file_scanner = FileScanner(config)

    def scan_system_directories(self) -> Dict[str, Any]:
        """Scan common system directories for organization opportunities"""
        common_dirs = [
            Path.home() / "Downloads",
            Path.home() / "Desktop",
            Path.home() / "Documents",
            Path.home() / "Pictures",
            Path.home() / "Videos",
            Path.home() / "Music"
        ]

        system_scan: Dict[str, Any] = {
            'scan_time': datetime.now().isoformat(),
            'directories': {},
            'summary': {
                'total_files': 0,
                'total_size': 0,
                'organization_opportunities': []
            }
        }

        for directory in common_dirs:
            if directory.exists():
                try:
                    scan_result = self.file_scanner.scan_directory(directory, recursive=False)
                    system_scan['directories'][str(directory)] = scan_result

                    # Update summary
                    system_scan['summary']['total_files'] += scan_result['statistics'].get('total_files', 0)
                    system_scan['summary']['total_size'] += scan_result['statistics'].get('total_size', 0)

                    # Identify organization opportunities
                    if scan_result['statistics'].get('total_files', 0) > 20:
                        system_scan['summary']['organization_opportunities'].append({
                            'directory': str(directory),
                            'file_count': scan_result['statistics'].get('total_files', 0),
                            'reason': 'High file count - could benefit from organization'
                        })

                    if len(scan_result['statistics'].get('duplicate_groups', {})) > 0:
                        system_scan['summary']['organization_opportunities'].append({
                            'directory': str(directory),
                            'duplicate_groups': len(scan_result['statistics'].get('duplicate_groups', {})),
                            'reason': 'Contains duplicate files'
                        })

                except Exception:
                    self.logger.exception(f"Error scanning {directory}")

        return system_scan

    def find_large_files(self, min_size_mb: int = 100) -> List[Dict[str, Any]]:
        """Find large files across the system"""
        large_files: List[Dict[str, Any]] = []
        min_size_bytes = min_size_mb * 1024 * 1024

        search_paths = [
            Path.home(),
            Path('/tmp') if Path('/tmp').exists() else None,
            Path('C:/Temp') if Path('C:/Temp').exists() else None
        ]

        for search_path in search_paths:
            if search_path and search_path.exists():
                try:
                    for file_path in search_path.rglob('*'):
                        if file_path.is_file():
                            try:
                                size = file_path.stat().st_size
                                if size >= min_size_bytes:
                                    large_files.append({
                                        'path': str(file_path),
                                        'name': file_path.name,
                                        'size': size,
                                        'size_formatted': self.file_scanner._format_size(size),
                                        'modified': datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
                                    })
                            except Exception:
                                continue
                except Exception:
                    self.logger.exception(f"Error searching for large files in {search_path}")

        # Sort by size (largest first)
        large_files.sort(key=lambda x: x['size'], reverse=True)
        return large_files[:50]  # Return top 50
