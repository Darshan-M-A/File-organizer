import os
import shutil
import json
import logging

# Load categories from config.json
with open("config.json") as f:
    CATEGORIES = json.load(f)

# Configure logging
logging.basicConfig(filename="organizer.log",
                    level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")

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

def organize_files(source_directory, destination_directory, preview_only=False):
    if not os.path.exists(source_directory):
        print("Source folder does not exist.")
        return

    all_files = list(find_files_recursive(source_directory))
    moves = []

    for filepath in all_files:
        if not os.path.isfile(filepath):
            continue
        size = os.path.getsize(filepath)
        if size == 0:
            category = "Empty"
        else:
            _, ext = os.path.splitext(filepath)
            category = get_category(ext)
        moves.append((filepath, category))

    categories_used = set([cat for _, cat in moves])
    if "Empty" in categories_used:
        categories_used.add("Empty")  # Ensure 'Empty' folder is created if needed

    # Create only required folders
    for category in categories_used:
        os.makedirs(os.path.join(destination_directory, category), exist_ok=True)

    if preview_only:
        print("\nPreview — Files to be moved:")
        for filepath, category in moves:
            print(f"{filepath} -> {category}")
        return

    for filepath, category in moves:
        filename = os.path.basename(filepath)
        dest_folder = os.path.join(destination_directory, category)
        dest_path = os.path.join(dest_folder, filename)
        try:
            # Detect duplicate and rename
            if os.path.exists(dest_path):
                new_dest = safe_move(filepath, dest_path)
                logging.info(f"Duplicate detected. Renamed and moved: {filename} -> {new_dest}")
            else:
                shutil.move(filepath, dest_path)
                logging.info(f"Moved: {filename} -> {category}")
        except Exception as e:
            logging.error(f"Failed to move {filename}: {e}")

if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.abspath(__file__))
    source_folder = os.path.join(base_dir, "messed_files")
    target_folder = os.path.join(base_dir, "target_folder")

    # Make sure target_folder exists
    os.makedirs(target_folder, exist_ok=True)

    print(f"Organizing files from '{source_folder}' into '{target_folder}'...")

    preview = input("Show preview before moving files? (y/n): ").strip().lower() == "y"
    organize_files(source_folder, target_folder, preview_only=preview)

    if not preview:
        print("Organizing complete. Check organizer.log for details.")
