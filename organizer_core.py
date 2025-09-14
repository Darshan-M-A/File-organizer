import os
import shutil
import json
import logging

with open("config.json") as f:
    CATEGORIES = json.load(f)

logging.basicConfig(filename="organizer.log",
                    level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")

undo_moves = []

def get_category(ext):
    for category, exts in CATEGORIES.items():
        if ext.lower() in exts:
            return category
    return "Others"

def find_files_recursive(root):
    for dirpath, _, filenames in os.walk(root):
        for filename in filenames:
            yield os.path.join(dirpath, filename)

def preview_moves(files):
    moves = []
    for filepath in files:
        size = os.path.getsize(filepath)
        if size == 0:
            category = "Empty"
        else:
            _, ext = os.path.splitext(filepath)
            category = get_category(ext)
        moves.append((filepath, category))
    return moves

def safe_move(src, dest):
    base, ext = os.path.splitext(dest)
    counter = 1
    while os.path.exists(dest):
        dest = f"{base}_{counter}{ext}"
        counter += 1
    shutil.move(src, dest)
    return dest

def organize_files(source_directory, destination_directory, log_callback=None, status_callback=None, progress_callback=None, preview_only=False):
    import tkinter.messagebox as messagebox
    if not os.path.exists(source_directory):
        if log_callback:
            log_callback("Source folder does not exist.")
        messagebox.showerror("Error", "Source folder does not exist.")
        return
    all_files = list(find_files_recursive(source_directory))
    moves = []
    empty_count = 0
    duplicate_count = 0
    total_moved = 0
    for filepath in all_files:
        if not os.path.isfile(filepath):
            continue
        size = os.path.getsize(filepath)
        if size == 0:
            category = "Empty"
            empty_count += 1
        else:
            _, ext = os.path.splitext(filepath)
            category = get_category(ext)
        moves.append((filepath, category))
    categories_used = set([cat for _, cat in moves])
    if "Empty" in categories_used:
        categories_used.add("Empty")
    for category in categories_used:
        os.makedirs(os.path.join(destination_directory, category), exist_ok=True)
    if preview_only:
        preview_text = "\n".join([f"{os.path.basename(filepath)} → {category}" for filepath, category in moves])
        messagebox.showinfo("Preview — Files to be moved:", preview_text)
        return
    if progress_callback:
        progress_callback("set_max", len(moves))
    undo_moves.clear()
    for idx, (filepath, category) in enumerate(moves):
        filename = os.path.basename(filepath)
        dest_folder = os.path.join(destination_directory, category)
        dest_path = os.path.join(dest_folder, filename)
        try:
            original = filepath
            if os.path.exists(dest_path):
                new_dest = safe_move(filepath, dest_path)
                logging.info(f"Duplicate detected. Renamed and moved: {filename} -> {new_dest}")
                if log_callback:
                    log_callback(f"Renamed & Moved: {filename} → {category}")
                duplicate_count += 1
                moved_to = new_dest
            else:
                shutil.move(filepath, dest_path)
                logging.info(f"Moved: {filename} -> {category}")
                if log_callback:
                    log_callback(f"Moved: {filename} → {category}")
                moved_to = dest_path
            undo_moves.append((moved_to, original))
            total_moved += 1
        except Exception as e:
            logging.error(f"Failed to move {filename}: {e}")
            if log_callback:
                log_callback(f"Error moving {filename}: {e}")
        if progress_callback:
            progress_callback("set_value", idx + 1)
        if status_callback:
            status_callback(f"Moving {filename} ({idx+1}/{len(moves)})", color="#2196F3")
    if status_callback:
        status_callback("Done!", color="#228B22")
    summary = (
        f"Total files organized: {total_moved}\n"
        f"Empty files sent to 'Empty': {empty_count}\n"
        f"Duplicates renamed: {duplicate_count}\n\n"
        f"See 'organizer.log' for details."
    )
    messagebox.showinfo("Organization Summary", summary)

def undo_last_organize(log_callback=None):
    import tkinter.messagebox as messagebox
    if not undo_moves:
        messagebox.showwarning("Undo", "No organize operation to undo.")
        return
    
    moved_folders = set()
    for moved_to, original in reversed(undo_moves):
        if os.path.exists(moved_to):
            try:
                shutil.move(moved_to, original)
                moved_folders.add(os.path.dirname(moved_to))  # track category folder
                if log_callback:
                    log_callback(f"Undo: {os.path.basename(moved_to)} moved back.")
            except Exception as e:
                logging.error(f"Undo failed for {moved_to}: {e}")
                if log_callback:
                    log_callback(f"Undo failed: {moved_to} → {e}")

    # Cleanup: remove any empty folders that were used
    for folder in moved_folders:
        try:
            if os.path.exists(folder) and not os.listdir(folder):
                os.rmdir(folder)
                logging.info(f"Removed empty folder: {folder}")
        except Exception as e:
            logging.error(f"Failed to remove folder {folder}: {e}")

    undo_moves.clear()
    messagebox.showinfo("Undo", "Moved files restored to original locations and empty folders removed.")