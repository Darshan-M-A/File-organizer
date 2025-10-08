import os
import mimetypes
import hashlib
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    from PIL import Image
    from PIL.ExifTags import TAGS
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    TAGS = {}

class FileScanner:
    def __init__(self, categories=None, max_workers=4, hash_size_limit=100*1024*1024):
        self.max_workers = max_workers
        self.hash_size_limit = hash_size_limit
        self.categories = categories or {
            'Images': ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp'],
            'Documents': ['.pdf', '.docx', '.doc', '.txt', '.md'],
            'Archives': ['.zip', '.tar', '.gz', '.bz2'],
            'Code': ['.py', '.js', '.java', '.cpp', '.html', '.css']
        }
        self._cancelled = False

    def scan_directory(self, root_path: Path, recursive=True, include_hidden=False):
        self._cancelled = False
        files_to_scan = self._gather_files(root_path, recursive, include_hidden)
        results = {
            'directory': str(root_path),
            'scan_time': datetime.now().isoformat(),
            'files': [],
            'statistics': {
                'total_files': len(files_to_scan),
                'total_size': 0,
                'categories': {},
                'largest_files': [],
                'empty_files': [],
                'duplicate_groups': {}
            },
            'errors': []
        }
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_map = {executor.submit(self._scan_file, f): f for f in files_to_scan}
            for future in as_completed(future_map):
                if self._cancelled:
                    break
                file_path = future_map[future]
                try:
                    file_info = future.result()
                    if file_info:
                        results['files'].append(file_info)
                        # Debug print before update
                        print(f"[DEBUG] BEFORE total_size update: {results['statistics']['total_size']}")
                        self._update_statistics(results['statistics'], file_info)
                        # Debug print after update
                        print(f"[DEBUG] AFTER total_size update: {results['statistics']['total_size']}")
                except Exception as err:
                    results['errors'].append({
                        'file': str(file_path),
                        'error': str(err),
                        'timestamp': datetime.now().isoformat()
                    })

        self._finalize_statistics(results['statistics'])
        return results

    def _gather_files(self, root_path: Path, recursive: bool, include_hidden: bool):
        files = []
        if recursive:
            for p in root_path.rglob('*'):
                try:
                    if p.is_file() and (include_hidden or not p.name.startswith('.')):
                        files.append(p)
                except Exception as e:
                    print(f"Error accessing file {p}: {e}")
        else:
            for p in root_path.iterdir():
                try:
                    if p.is_file() and (include_hidden or not p.name.startswith('.')):
                        files.append(p)
                except Exception as e:
                    print(f"Error accessing file {p}: {e}")
        files.sort()
        return files

    def _scan_file(self, file_path: Path):
        stat = file_path.stat()
        print(f"[DEBUG] Scanning file: {file_path}, size: {stat.st_size} bytes")
        info = {
            'path': str(file_path),
            'name': file_path.name,
            'size': stat.st_size,
            'created': datetime.fromtimestamp(stat.st_ctime).isoformat(),
            'modified': datetime.fromtimestamp(stat.st_mtime).isoformat(),
            'accessed': datetime.fromtimestamp(stat.st_atime).isoformat(),
            'extension': file_path.suffix.lower(),
            'mime_type': mimetypes.guess_type(str(file_path))[0],
            'is_empty': stat.st_size == 0,
            'hash': None,
            'metadata': {},
            'category': 'Others'
        }
        if 0 < stat.st_size <= self.hash_size_limit:
            info['hash'] = self._calculate_hash(file_path)

        info['metadata'] = self._extract_metadata(file_path)
        info['category'] = self._categorize_file(file_path.suffix.lower())
        return info

    def _calculate_hash(self, file_path: Path, algorithm='md5'):
        h = hashlib.new(algorithm)
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(8192), b''):
                h.update(chunk)
        return h.hexdigest()

    def _extract_metadata(self, file_path: Path):
        metadata = {}
        suffix = file_path.suffix.lower()

        try:
            if PIL_AVAILABLE and suffix in self.categories.get('Images', []):
                with Image.open(file_path) as img:
                    metadata['dimensions'] = f"{img.width}x{img.height}"
                    metadata['format'] = img.format
                    metadata['mode'] = img.mode
                    exif = getattr(img, '_getexif', None)
                    if callable(exif):
                        exif_data = exif()
                        if isinstance(exif_data, dict):
                            metadata['exif'] = {TAGS.get(tag, tag): str(val) for tag, val in exif_data.items()}
            elif suffix in self.categories.get('Code', []):
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    sample = f.read(2048)
                    metadata['line_count'] = sample.count('\n') + 1
                    metadata['char_count'] = len(sample)
                    metadata['language'] = suffix.lstrip('.')
            elif suffix in self.categories.get('Archives', []):
                if suffix == '.zip':
                    import zipfile
                    with zipfile.ZipFile(file_path) as zf:
                        metadata['file_count'] = len(zf.namelist())
        except Exception as e:
            metadata['error'] = str(e)

        return metadata

    def _categorize_file(self, suffix: str):
        for category, ext_list in self.categories.items():
            if suffix in ext_list:
                return category
        return "Others"

    def _update_statistics(self, stats, file_info):
        size = file_info.get('size', 0)
        if 'total_size' not in stats or not isinstance(stats['total_size'], (int, float)):
            stats['total_size'] = 0
        print(f"[DEBUG] Adding file size: {size} bytes (file: {file_info.get('name')})")
        stats['total_size'] += size
        category = file_info.get('category', 'Others')
        stats['categories'][category] = stats['categories'].get(category, 0) + 1
        if file_info.get('is_empty'):
            stats['empty_files'].append(file_info)
        largest = stats['largest_files']
        current = {'path': file_info['path'], 'name': file_info['name'], 'size': size}
        largest.append(current)
        largest.sort(key=lambda x: x['size'], reverse=True)
        if len(largest) > 10:
            largest.pop()

        h = file_info.get('hash', None)
        if h:
            if 'duplicate_groups' not in stats:
                stats['duplicate_groups'] = {}
            stats['duplicate_groups'].setdefault(h, []).append(current)

    def _finalize_statistics(self, stats):
        stats['duplicate_groups'] = {h: lst for h, lst in stats.get('duplicate_groups', {}).items() if len(lst) > 1}
        total_size = stats.get('total_size', 0)
        print(f"[DEBUG] Final total size in bytes: {total_size}")
        stats['total_size_human'] = self._format_size(total_size)
        print(f"[DEBUG] Formatted total size: {stats['total_size_human']}")

    def _format_size(self, size_bytes):
        units = ['B', 'KB', 'MB', 'GB', 'TB', 'PB']
        size = float(size_bytes)
        for unit in units:
            if size < 1024.0:
                return f"{size:,.2f} {unit}"
            size /= 1024.0
        return f"{size:,.2f} {units[-1]}"

    def cancel_scan(self):
        self._cancelled = True


class SystemScanner:
    """System-wide scanner that uses FileScanner to scan common user directories"""

    def __init__(self, file_scanner=None):
        self.file_scanner = file_scanner or FileScanner(max_workers=4)

    def scan_common_directories(self):
        common_dirs = [
            Path.home() / "Downloads",
            Path.home() / "Desktop",
            Path.home() / "Documents",
            Path.home() / "Pictures",
            Path.home() / "Videos",
            Path.home() / "Music"
        ]
        results = {}
        for directory in common_dirs:
            if directory.exists():
                results[str(directory)] = self.file_scanner.scan_directory(directory, recursive=False)
        return results


if __name__ == "__main__":
    import json

    fs = FileScanner(max_workers=6)
    path_to_scan = Path.home()  # Change this path as needed
    print("Starting scan...")
    result = fs.scan_directory(path_to_scan)
    print(json.dumps(result, indent=2, ensure_ascii=False))

    ss = SystemScanner()
    sys_res = ss.scan_common_directories()
    print("System directories scan results:")
    print(json.dumps(sys_res, indent=2, ensure_ascii=False))
