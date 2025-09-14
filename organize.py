import os
import shutil
import json
import logging
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from organizer_core import organize_files, undo_last_organize

with open("config.json") as f:
    CATEGORIES = json.load(f)

logging.basicConfig(filename="organizer.log",
                    level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")

undo_moves = []

def browse(entry):
    entry.delete(0, tk.END)
    entry.insert(0, filedialog.askdirectory())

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

# Wrappers to connect GUI to core logic

def gui_organize_files(source, target, preview_only=False):

    if not source.strip():
        messagebox.showerror("Error", "Please select a Source folder.")
        return
    if not target.strip():
        messagebox.showerror("Error", "Please select a Target folder.")
        return
    organize_files(
        source,
        target,
        log_callback=log_to_console,
        status_callback=lambda msg, color=None: (status_var.set(msg), status_label.config(fg=color or "#2196F3")),
        progress_callback=gui_progress_callback,
        preview_only=preview_only
    )

def gui_progress_callback(action, value):
    if action == "set_max":
        progress["maximum"] = value
    elif action == "set_value":
        progress["value"] = value

def gui_undo_last_organize():
    undo_last_organize(log_callback=log_to_console)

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
tk.Button(root, text="📁 Browse", command=lambda: browse(source_entry), bg="#4CAF50", fg="white").pack()

tk.Label(root, text="Target Folder:", font=("Arial", 11)).pack(pady=(15, 0))
target_entry = tk.Entry(root, width=80)
target_entry.pack(pady=5)
tk.Button(root, text="📁 Browse", command=lambda: browse(target_entry), bg="#4CAF50", fg="white").pack()

progress = ttk.Progressbar(root, orient="horizontal", length=500, mode="determinate", style="green.Horizontal.TProgressbar")
progress.pack(pady=10)
status_var = tk.StringVar()
status_label = tk.Label(root, textvariable=status_var, font=("Arial", 10))
status_label.pack()

btn_frame = tk.Frame(root)
btn_frame.pack(pady=10)
tk.Button(btn_frame, text="👀 Preview Moves", command=lambda: gui_organize_files(source_entry.get(), target_entry.get(), preview_only=True), bg="#FFC107", fg="black", width=20).grid(row=0, column=0, padx=5)
tk.Button(btn_frame, text="🚀 Organize Files", command=lambda: gui_organize_files(source_entry.get(), target_entry.get(), preview_only=False), bg="#2196F3", fg="white", width=20).grid(row=0, column=1, padx=5)
tk.Button(btn_frame, text="↩ Undo Last Organize", command=gui_undo_last_organize, bg="#FF5252", fg="white", width=20).grid(row=0, column=2, padx=5)

tk.Label(root, text="Console Output:", font=("Arial", 10)).pack(pady=(5, 0))
console_text = tk.Text(root, height=8, width=90, state='disabled', bg="white")
console_text.pack(pady=5)

if __name__ == "__main__":
    root.mainloop()