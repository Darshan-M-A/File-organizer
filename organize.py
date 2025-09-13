import os
import shutil
import json
import logging
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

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

def log_to_console(message):
    console_text.config(state='normal')
    console_text.insert(tk.END, message + "\n")
    console_text.see(tk.END)
    console_text.config(state='disabled')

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
        categories_used.add("Empty")
    for category in categories_used:
        os.makedirs(os.path.join(destination_directory, category), exist_ok=True)
    if preview_only:
        preview_text = "\n".join([f"{os.path.basename(filepath)} → {category}" for filepath, category in moves])
        messagebox.showinfo("Preview — Files to be moved:", preview_text)
        return
    progress["maximum"] = len(moves)
    undo_moves.clear()
    console_text.config(state='normal')
    console_text.delete("1.0", tk.END)
    console_text.config(state='disabled')
    for idx, (filepath, category) in enumerate(moves):
        filename = os.path.basename(filepath)
        dest_folder = os.path.join(destination_directory, category)
        dest_path = os.path.join(dest_folder, filename)
        try:
            original = filepath
            if os.path.exists(dest_path):
                new_dest = safe_move(filepath, dest_path)
                logging.info(f"Duplicate detected. Renamed and moved: {filename} -> {new_dest}")
                log_to_console(f"Renamed & Moved: {filename} → {category}")
                duplicate_count += 1
                moved_to = new_dest
            else:
                shutil.move(filepath, dest_path)
                logging.info(f"Moved: {filename} -> {category}")
                log_to_console(f"Moved: {filename} → {category}")
                moved_to = dest_path
            undo_moves.append((moved_to, original))
            total_moved += 1
        except Exception as e:
            logging.error(f"Failed to move {filename}: {e}")
            log_to_console(f"Error moving {filename}: {e}")
        progress["value"] = idx + 1
        status_var.set(f"Moving {filename} ({idx+1}/{len(moves)})")
        status_label.config(fg="#2196F3")
        root.update_idletasks()
    status_var.set("Done!")
    status_label.config(fg="#228B22")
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
                log_to_console(f"Undo: {os.path.basename(moved_to)} moved back.")
            except Exception as e:
                logging.error(f"Undo failed for {moved_to}: {e}")
                log_to_console(f"Undo failed: {moved_to} → {e}")
    undo_moves.clear()
    messagebox.showinfo("Undo", "Moved files restored to original locations.")

def apply_theme(is_dark):
    colors = {
        True: {"bg": "#2e2e2e", "fg": "white", "entry": "#424242"},
        False: {"bg": "SystemButtonFace", "fg": "black", "entry": "white"}
    }
    c = colors[is_dark]
    root.configure(bg=c["bg"])
    for widget in root.winfo_children():
        try:
            widget.configure(bg=c["bg"], fg=c["fg"])
        except:
            pass
    source_entry.configure(bg=c["entry"], fg=c["fg"])
    target_entry.configure(bg=c["entry"], fg=c["fg"])
    console_text.configure(bg=c["entry"], fg=c["fg"])
    style.configure("TButton", background=c["bg"], foreground=c["fg"])
    style.configure("TLabel", background=c["bg"], foreground=c["fg"])

root = tk.Tk()
root.title("🗂 File Organizer Pro")
root.geometry("750x530")
root.resizable(False, False)

style = ttk.Style(root)
style.theme_use("clam")
style.configure("green.Horizontal.TProgressbar", background='#4CAF50', troughcolor='#f0f0f0')

def create_toggle_switch(parent, command=None, label_var=None):
    canvas = tk.Canvas(parent, width=52, height=28, bg=parent["bg"], highlightthickness=0)
    switch_bg = canvas.create_oval(0, 0, 52, 28, fill="#ccc", outline="#ccc")
    switch_knob = canvas.create_oval(2, 2, 24, 24, fill="white", outline="gray")
    state = {"on": False}
    def toggle(event=None):
        state["on"] = not state["on"]
        if state["on"]:
            canvas.itemconfig(switch_bg, fill="#4CAF50")
            canvas.coords(switch_knob, 26, 2, 48, 24)
            if label_var: label_var.set(" Dark Mode")
        else:
            canvas.itemconfig(switch_bg, fill="#ccc")
            canvas.coords(switch_knob, 2, 2, 24, 24)
            if label_var: label_var.set(" Light Mode")
        if command:
            command(state["on"])
    canvas.bind("<Button-1>", toggle)
    return canvas, toggle

toggle_container = tk.Frame(root, bg=root["bg"])
toggle_container.place(relx=1.0, rely=0.0, anchor="ne", x=-10, y=10)
mode_label_var = tk.StringVar(value=" Light Mode")
mode_label = tk.Label(toggle_container, textvariable=mode_label_var, font=("Arial", 10), bg=root["bg"])
mode_label.pack(side="left", padx=(0, 5))
toggle_switch, toggle_callback = create_toggle_switch(toggle_container, apply_theme, mode_label_var)
toggle_switch.pack(side="left")

tk.Label(root, text="Source Folder:", font=("Arial", 11)).pack(pady=(15, 0))
source_entry = tk.Entry(root, width=80)
source_entry.pack(pady=5)
tk.Button(root, text="📁 Browse", command=lambda: source_entry.insert(0, filedialog.askdirectory()), bg="#4CAF50", fg="white").pack()

tk.Label(root, text="Target Folder:", font=("Arial", 11)).pack(pady=(15, 0))
target_entry = tk.Entry(root, width=80)
target_entry.pack(pady=5)
tk.Button(root, text="📁 Browse", command=lambda: target_entry.insert(0, filedialog.askdirectory()), bg="#4CAF50", fg="white").pack()

progress = ttk.Progressbar(root, orient="horizontal", length=500, mode="determinate", style="green.Horizontal.TProgressbar")
progress.pack(pady=10)
status_var = tk.StringVar()
status_label = tk.Label(root, textvariable=status_var, font=("Arial", 10))
status_label.pack()

btn_frame = tk.Frame(root)
btn_frame.pack(pady=10)
tk.Button(btn_frame, text="👀 Preview Moves", command=lambda: organize_files(source_entry.get(), target_entry.get(), preview_only=True), bg="#FFC107", fg="black", width=20).grid(row=0, column=0, padx=5)
tk.Button(btn_frame, text="🚀 Organize Files", command=lambda: organize_files(source_entry.get(), target_entry.get(), preview_only=False), bg="#2196F3", fg="white", width=20).grid(row=0, column=1, padx=5)
tk.Button(btn_frame, text="↩ Undo Last Organize", command=undo_last_organize, bg="#FF5252", fg="white", width=20).grid(row=0, column=2, padx=5)

tk.Label(root, text="Console Output:", font=("Arial", 10)).pack(pady=(5, 0))
console_text = tk.Text(root, height=8, width=90, state='disabled', bg="white")
console_text.pack(pady=5)

if __name__ == "__main__":
    root.mainloop()