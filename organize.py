import os
import shutil
import json
import logging
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# Load categories from config.json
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

def organize_files(source_directory, destination_directory, preview_only=False):
    if not os.path.exists(source_directory):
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
        categories_used.add("Empty")  # Ensure 'Empty' folder is created if needed

    # Create only required folders
    for category in categories_used:
        os.makedirs(os.path.join(destination_directory, category), exist_ok=True)

    if preview_only:
        preview_text = "\n".join([f"{os.path.basename(filepath)} → {category}" for filepath, category in moves])
        messagebox.showinfo("Preview — Files to be moved:", preview_text)
        return

    # Progress bar setup
    progress["maximum"] = len(moves)
    undo_moves.clear()

    for idx, (filepath, category) in enumerate(moves):
        filename = os.path.basename(filepath)
        dest_folder = os.path.join(destination_directory, category)
        dest_path = os.path.join(dest_folder, filename)
        try:
            # Detect duplicate and rename
            original = filepath
            if os.path.exists(dest_path):
                new_dest = safe_move(filepath, dest_path)
                logging.info(f"Duplicate detected. Renamed and moved: {filename} -> {new_dest}")
                duplicate_count += 1
                moved_to = new_dest
            else:
                shutil.move(filepath, dest_path)
                logging.info(f"Moved: {filename} -> {category}")
                moved_to = dest_path
            undo_moves.append((moved_to, original))  # For undo
            total_moved += 1
        except Exception as e:
            logging.error(f"Failed to move {filename}: {e}")
        progress["value"] = idx + 1
        status_var.set(f"Moving {filename} ({idx+1}/{len(moves)})")
        root.update_idletasks()
    status_var.set("Done!")
    summary = (
        f"Total files organized: {total_moved}\n"
        f"Empty files sent to 'Empty': {empty_count}\n"
        f"Duplicates renamed: {duplicate_count}\n\n"
        f"See 'organizer.log' for details."
    )
    messagebox.showinfo("Organization Summary", summary)

def undo_last_organize():
    if not undo_moves:
        messagebox.showwarning("Undo", "No organize operation to undo.")
        return
    for moved_to, original in reversed(undo_moves):
        if os.path.exists(moved_to):
            try:
                shutil.move(moved_to, original)
            except Exception as e:
                logging.error(f"Undo failed for {moved_to}: {e}")
    undo_moves.clear()
    messagebox.showinfo("Undo", "Moved files restored to original locations.")

# GUI Setup
root = tk.Tk()
root.title("🗂 File Organizer Pro")
root.geometry("650x400")
root.resizable(False, False)

style = ttk.Style(root)
style.theme_use("clam")

# Source Folder
tk.Label(root, text="Source Folder:", font=("Arial", 11)).pack(pady=(15, 0))
source_entry = tk.Entry(root, width=70)
source_entry.pack(pady=5)
tk.Button(root, text="📁 Browse", command=lambda: source_entry.insert(0, filedialog.askdirectory()), bg="#4CAF50", fg="white").pack()

# Target Folder
tk.Label(root, text="Target Folder:", font=("Arial", 11)).pack(pady=(15, 0))
target_entry = tk.Entry(root, width=70)
target_entry.pack(pady=5)
tk.Button(root, text="📁 Browse", command=lambda: target_entry.insert(0, filedialog.askdirectory()), bg="#4CAF50", fg="white").pack()

# Progress Bar and Status
progress = ttk.Progressbar(root, orient="horizontal", length=500, mode="determinate")
progress.pack(pady=15)
status_var = tk.StringVar()
tk.Label(root, textvariable=status_var, font=("Arial", 10), fg="#333").pack()

# Action Buttons
btn_frame = tk.Frame(root)
btn_frame.pack(pady=15)
tk.Button(btn_frame, text="👀 Preview Moves", command=lambda: organize_files(source_entry.get(), target_entry.get(), preview_only=True), bg="#FFC107", fg="black", width=20).grid(row=0, column=0, padx=10)
tk.Button(btn_frame, text="🚀 Organize Files", command=lambda: organize_files(source_entry.get(), target_entry.get(), preview_only=False), bg="#2196F3", fg="white", width=20).grid(row=0, column=1, padx=10)
tk.Button(btn_frame, text="↩️ Undo Last Organize", command=undo_last_organize, bg="#FF5252", fg="white", width=20).grid(row=0, column=2, padx=10)

# Launch
if __name__ == "__main__":
    root.mainloop()
