import os
import shutil
import json
import logging
from typing import Callable, Optional, List, Tuple, Dict
from pathlib import Path

try:
    with open("config.json", "r", encoding="utf-8") as f:
        CATEGORIES = json.load(f)
except FileNotFoundError:
    CATEGORIES = {
        "Documents": [".pdf", ".docx", ".txt", ".xls", ".xlsx", ".pptx"],
        "Images": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg"],
        "Videos": [".mp4", ".avi", ".mov", ".mkv"],
        "Music": [".mp3", ".wav", ".aac"],
        "Archives": [".zip", ".rar", ".tar", ".gz"],
        "Scripts": [".py", ".js", ".sh", ".bat"],
        "Others": []
    }

logging.basicConfig(
    filename="organizer.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    filemode="a"
)

undo_stack: List[Tuple[str, str]] = []

def get_category(file_ext: str) -> str:
    for category, extensions in CATEGORIES.items():
        if file_ext.lower() in extensions:
            return category
    return "Others"

def get_file_size_mb(filepath: str) -> float:
    try:
        return os.path.getsize(filepath) / (1024 * 1024)
    except OSError:
        return 0.0

def recursive_files(root_dir: str) -> List[str]:
    files = []
    try:
        for dirpath, _, filenames in os.walk(root_dir):
            for filename in filenames:
                files.append(os.path.join(dirpath, filename))
    except (OSError, PermissionError) as e:
        logging.error(f"Error accessing directory {root_dir}: {e}")
    return files

def safe_move(src: str, dest: str) -> str:
    if not os.path.exists(dest):
        shutil.move(src, dest)
        return dest
    
    base, ext = os.path.splitext(dest)
    counter = 1
    while True:
        new_dest = f"{base}_{counter}{ext}"
        if not os.path.exists(new_dest):
            shutil.move(src, new_dest)
            return new_dest
        counter += 1
def organize_files(
    source_paths: List[str],
    target_dir: str,
    log_callback: Optional[Callable[[str, str], None]] = None,
    status_callback: Optional[Callable[[str, str], None]] = None,
    progress_callback: Optional[Callable[[str, int], None]] = None,
    preview_only: bool = False
) -> Dict[str, int]:
    import tkinter.messagebox as messagebox
    
    try:
        os.makedirs(target_dir, exist_ok=True)
    except OSError as e:
        if log_callback:
            log_callback(f"Cannot create target directory: {e}", "red")
        messagebox.showerror("Error", f"Cannot create target directory: {e}")
        return {}

    all_files = []
    for path in source_paths:
        if os.path.isfile(path):
            all_files.append(path)
        elif os.path.isdir(path):
            all_files.extend(recursive_files(path))
        else:
            if log_callback:
                log_callback(f"Skipping invalid path: {path}", "yellow")

    if not all_files:
        if log_callback:
            log_callback("No files found to organize.", "yellow")
        messagebox.showinfo("Info", "No files found to organize.")
        return {}

    moves = []
    stats = {"total_files": 0, "total_size_mb": 0.0, "categories": {}}
    undo_stack.clear()

    for filepath in all_files:
        try:
            if not os.path.isfile(filepath):
                continue
                
            size = os.path.getsize(filepath)
            size_mb = size / (1024 * 1024)
            
            if size == 0:
                category = "Empty"
            else:
                _, ext = os.path.splitext(filepath)
                category = get_category(ext)
            
            moves.append((filepath, category, size_mb))
            stats["total_files"] += 1
            stats["total_size_mb"] += size_mb
            stats["categories"][category] = stats["categories"].get(category, 0) + 1
            
        except (OSError, PermissionError) as e:
            if log_callback:
                log_callback(f"Error accessing {filepath}: {e}", "red")
            logging.error(f"Error accessing {filepath}: {e}")

    categories_used = set(cat for _, cat, _ in moves)
    for category in categories_used:
        try:
            os.makedirs(os.path.join(target_dir, category), exist_ok=True)
        except OSError as e:
            if log_callback:
                log_callback(f"Cannot create category folder {category}: {e}", "red")

    if preview_only:
        preview_text = []
        for filepath, category, size_mb in moves[:50]:
            filename = os.path.basename(filepath)
            preview_text.append(f"{filename} -> {category} ({size_mb:.2f} MB)")
        
        if len(moves) > 50:
            preview_text.append(f"... and {len(moves) - 50} more files")
        
        messagebox.showinfo("Preview of Moves", 
                          "\n".join(preview_text) if preview_text else "No files to move.")
        return stats

    if progress_callback:
        progress_callback("set_max", len(moves))

    moved_count = 0
    duplicate_count = 0
    error_count = 0

    for idx, (filepath, category, size_mb) in enumerate(moves):
        filename = os.path.basename(filepath)
        target_path = os.path.join(target_dir, category, filename)
        
        try:
            if os.path.exists(target_path):
                new_path = safe_move(filepath, target_path)
                if log_callback:
                    log_callback(f"Duplicate renamed: {filename} -> {category}", "green")
                duplicate_count += 1
                move_dest = new_path
            else:
                shutil.move(filepath, target_path)
                if log_callback:
                    log_callback(f"Moved: {filename} -> {category} ({size_mb:.2f} MB)", "green")
                move_dest = target_path
                
            undo_stack.append((move_dest, filepath))
            moved_count += 1
            
        except Exception as e:
            error_count += 1
            if log_callback:
                log_callback(f"Error moving {filename}: {str(e)}", "red")
            logging.error(f"Failed to move {filename}: {e}")

        if progress_callback:
            progress_callback("set_value", idx + 1)
        if status_callback:
            status_callback(f"Moving {filename} ({idx+1}/{len(moves)})", "#0984e3")

    if status_callback:
        status_callback("Organization Complete!", "#00b894")

    summary_lines = [
        f"Organization Summary",
        f"Files moved: {moved_count}",
        f"Duplicates renamed: {duplicate_count}",
        f"Errors: {error_count}",
        f"Total size: {stats['total_size_mb']:.2f} MB",
        f"",
        f"Category breakdown:",
    ]
    
    for category, count in stats["categories"].items():
        summary_lines.append(f"{category}: {count}")

    messagebox.showinfo("Organization Complete", "\n".join(summary_lines))
    return stats

def undo_last_organize(log_callback: Optional[Callable[[str, str], None]] = None) -> bool:
    import tkinter.messagebox as messagebox

    if not undo_stack:
        messagebox.showwarning("Undo", "No organize operations to undo.")
        return False

    moved_directories = set()
    success_count = 0
    error_count = 0

    for move_dest, original in reversed(undo_stack):
        if os.path.exists(move_dest):
            try:
                os.makedirs(os.path.dirname(original), exist_ok=True)
                shutil.move(move_dest, original)
                moved_directories.add(os.path.dirname(move_dest))
                success_count += 1
                
                if log_callback:
                    filename = os.path.basename(move_dest)
                    log_callback(f"Restored: {filename}", "yellow")
                    
            except Exception as e:
                error_count += 1
                if log_callback:
                    log_callback(f"Undo failed for {move_dest}: {str(e)}", "red")
                logging.error(f"Undo failed for {move_dest}: {e}")

    for folder in moved_directories:
        try:
            if os.path.exists(folder) and not os.listdir(folder):
                os.rmdir(folder)
                logging.info(f"Removed empty folder: {folder}")
        except Exception as e:
            logging.error(f"Failed to remove folder {folder}: {e}")

    undo_stack.clear()
    
    summary = f"Undo Complete!\nFiles restored: {success_count}"
    if error_count > 0:
        summary += f"\nErrors: {error_count}"
    
    messagebox.showinfo("Undo Complete", summary)
    return True

def get_categories() -> Dict[str, List[str]]:
    return CATEGORIES.copy()

def add_category(name: str, extensions: List[str]) -> bool:
    try:
        CATEGORIES[name] = extensions
        with open("config.json", "w", encoding="utf-8") as f:
            json.dump(CATEGORIES, f, indent=2)
        return True
    except Exception as e:
        logging.error(f"Failed to add category {name}: {e}")
        return False
