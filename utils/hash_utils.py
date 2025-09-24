"""
Hash Utilities for Duplicate Detection
Advanced hashing utilities for file comparison
"""

import hashlib
import os
from pathlib import Path
from typing import Dict, List, Tuple, Set
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging

class DuplicateDetector:
    """Advanced duplicate file detection using various algorithms"""
    
    def __init__(self, max_workers: int = 4):
        self.max_workers = max_workers
        self.logger = logging.getLogger(__name__)
    
    def find_duplicates_in_directory(self, directory: Path, 
                                   recursive: bool = True) -> Dict[str, List[str]]:
        """Find duplicate files in directory using hash comparison"""
        file_hashes: Dict[str, List[str]] = {}
        
        # Get all files
        if recursive:
            files = [f for f in directory.rglob('*') if f.is_file()]
        else:
            files = [f for f in directory.iterdir() if f.is_file()]
        
        # Calculate hashes for all files
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_file = {
                executor.submit(self._calculate_file_hash, file_path): file_path 
                for file_path in files
            }
            
            for future in as_completed(future_to_file):
                file_path = future_to_file[future]
                try:
                    file_hash = future.result()
                    if file_hash:
                        if file_hash not in file_hashes:
                            file_hashes[file_hash] = []
                        file_hashes[file_hash].append(str(file_path))
                except Exception as e:
                    self.logger.error(f"Error processing {file_path}: {e}")
        
        # Return only duplicates (hashes with multiple files)
        return {h: paths for h, paths in file_hashes.items() if len(paths) > 1}
    
    def find_duplicates_across_directories(self, directories: List[Path]) -> Dict[str, List[str]]:
        """Find duplicates across multiple directories"""
        all_duplicates = {}
        
        for directory in directories:
            if directory and directory.exists():
                dir_duplicates = self.find_duplicates_in_directory(directory)
                
                # Merge with existing duplicates
                for hash_val, paths in dir_duplicates.items():
                    if hash_val in all_duplicates:
                        all_duplicates[hash_val].extend(paths)
                    else:
                        all_duplicates[hash_val] = paths
        
        # Remove duplicates in paths and filter
        for hash_val in all_duplicates:
            all_duplicates[hash_val] = list(set(all_duplicates[hash_val]))
        
        return {h: paths for h, paths in all_duplicates.items() if len(paths) > 1}
    
    def _calculate_file_hash(self, file_path: Path, algorithm: str = 'md5') -> str:
        """Calculate hash for a single file with error handling"""
        try:
            return self.calculate_hash(file_path, algorithm)
        except Exception as e:
            self.logger.error(f"Error calculating hash for {file_path}: {e}")
            return ""
    
    def calculate_hash(self, file_path: Path, algorithm: str = 'md5') -> str:
        """Calculate file hash using specified algorithm"""
        hash_func = hashlib.new(algorithm)
        
        with open(file_path, 'rb') as f:
            # Use larger buffer for better performance
            buffer_size = 65536  # 64KB chunks
            
            while True:
                chunk = f.read(buffer_size)
                if not chunk:
                    break
                hash_func.update(chunk)
        
        return hash_func.hexdigest()
    
    def quick_hash(self, file_path: Path, sample_size: int = 8192) -> str:
        """Calculate quick hash using only first and last parts of file"""
        try:
            file_size = file_path.stat().st_size
            
            if file_size <= sample_size * 2:
                # File is small, hash entirely
                return self.calculate_hash(file_path)
            
            hash_func = hashlib.md5()
            
            with open(file_path, 'rb') as f:
                # Hash first part
                first_chunk = f.read(sample_size)
                hash_func.update(first_chunk)
                
                # Hash last part
                f.seek(file_size - sample_size)
                last_chunk = f.read(sample_size)
                hash_func.update(last_chunk)
                
                # Include file size in hash to differentiate files with same start/end
                hash_func.update(str(file_size).encode())
            
            return hash_func.hexdigest()
            
        except Exception as e:
            self.logger.error(f"Error calculating quick hash for {file_path}: {e}")
            return ""
    
    def group_by_size(self, files: List[Path]) -> Dict[int, List[Path]]:
        """Group files by size for efficient duplicate detection"""
        size_groups = {}
        
        for file_path in files:
            try:
                size = file_path.stat().st_size
                if size not in size_groups:
                    size_groups[size] = []
                size_groups[size].append(file_path)
            except Exception as e:
                self.logger.error(f"Error getting size for {file_path}: {e}")
        
        # Return only groups with multiple files
        return {size: paths for size, paths in size_groups.items() if len(paths) > 1}
    
    def detect_similar_names(self, files: List[Path], threshold: float = 0.8) -> List[Tuple[Path, Path]]:
        """Detect files with similar names (potential duplicates)"""
        from difflib import SequenceMatcher
        
        similar_pairs = []
        files_list = list(files)
        
        for i, file1 in enumerate(files_list):
            for file2 in files_list[i+1:]:
                similarity = SequenceMatcher(None, file1.stem.lower(), file2.stem.lower()).ratio()
                if similarity >= threshold:
                    similar_pairs.append((file1, file2))
        
        return similar_pairs
    
    def efficient_duplicate_scan(self, directories: List[Path]) -> Dict[str, List[str]]:
        """Efficient duplicate detection using multi-stage approach"""
        all_files = []
        
        # Collect all files
        for directory in directories:
            if directory.exists():
                all_files.extend([f for f in directory.rglob('*') if f.is_file()])
        
        if not all_files:
            return {}
        
        # Stage 1: Group by file size
        self.logger.info("Stage 1: Grouping files by size...")
        size_groups = self.group_by_size(all_files)
        
        # Stage 2: Quick hash for size-duplicate groups
        self.logger.info("Stage 2: Quick hash comparison...")
        potential_duplicates = []
        
        for size, files in size_groups.items():
            if len(files) > 1:
                potential_duplicates.extend(files)
        
        # Stage 3: Full hash for potential duplicates
        self.logger.info("Stage 3: Full hash verification...")
        duplicates = {}
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_file = {
                executor.submit(self.calculate_hash, file_path): file_path 
                for file_path in potential_duplicates
            }
            
            for future in as_completed(future_to_file):
                file_path = future_to_file[future]
                try:
                    file_hash = future.result()
                    if file_hash:
                        if file_hash not in duplicates:
                            duplicates[file_hash] = []
                        duplicates[file_hash].append(str(file_path))
                except Exception as e:
                    self.logger.error(f"Error processing {file_path}: {e}")
        
        # Return only actual duplicates
        return {h: paths for h, paths in duplicates.items() if len(paths) > 1}

def calculate_directory_hash(directory: Path) -> str:
    """Calculate hash representing entire directory structure"""
    hasher = hashlib.sha256()
    
    # Get all files sorted for consistent hashing
    all_files = sorted([f for f in directory.rglob('*') if f.is_file()])
    
    for file_path in all_files:
        try:
            # Include relative path in hash
            rel_path = file_path.relative_to(directory)
            hasher.update(str(rel_path).encode())
            
            # Include file modification time and size
            stat = file_path.stat()
            hasher.update(str(stat.st_mtime).encode())
            hasher.update(str(stat.st_size).encode())
            
        except Exception:
            continue
    
    return hasher.hexdigest()

def verify_file_integrity(file_path: Path, expected_hash: str, 
                         algorithm: str = 'md5') -> bool:
    """Verify file integrity against expected hash"""
    try:
        detector = DuplicateDetector()
        actual_hash = detector.calculate_hash(file_path, algorithm)
        return actual_hash.lower() == expected_hash.lower()
    except Exception:
        return False