import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import json
import logging
from pathlib import Path
from organizer_core import organize_files, undo_last_organize, get_categories

class FileOrganizerApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        
        self.is_dark_mode = True
        self.selected_files = []
        self.selected_folders = []
        
        self.widgets = {
            'frames': [], 'labels': [], 'entries': [], 
            'buttons': [], 'listboxes': []
        }
        
        self.load_config()
        
        logging.basicConfig(
            filename="organizer.log", 
            level=logging.INFO,
            format="%(asctime)s - %(levelname)s - %(message)s"
        )
        
        self.create_ui()
        
    def load_config(self):
        try:
            with open("config.json", "r", encoding="utf-8") as f:
                self.categories = json.load(f)
        except FileNotFoundError:
            messagebox.showerror("Error", "config.json not found. Using default categories.")
            self.categories = get_categories()

    def log_to_console(self, message, color="white"):
        self.console_text.config(state='normal')
        self.console_text.insert(tk.END, message + "\n", color)
        self.console_text.see(tk.END)
        self.console_text.config(state='disabled')
        self.root.update_idletasks()

    def toggle_theme(self):
        self.is_dark_mode = not self.is_dark_mode
        
        if self.is_dark_mode:
            colors = {
                'bg': '#000000', 'fg': '#eee', 'accent': "#000000",
                'primary': "#000000", 'secondary': '#533483',
                'success': '#06d6a0', 'warning': '#ffd23f', 'error': '#f72585'
            }
            self.theme_btn.config(text="Dark")
        else:
            colors = {
                'bg': '#f8f9fa', 'fg': '#212529', 'accent': '#e9ecef',
                'primary': '#0d6efd', 'secondary': '#0d6efd',
                'success': "#0d6efd", 'warning': '#0d6efd', 'error': '#dc3545'
            }
            self.theme_btn.config(text="Light")
        
        self.root.configure(bg=colors['bg'])
        
        for frame in self.widgets['frames']:
            frame.configure(bg=colors['bg'])
        for label in self.widgets['labels']:
            label.configure(bg=colors['bg'], fg=colors['fg'])
        for entry in self.widgets['entries']:
            entry.configure(bg=colors['accent'], fg=colors['fg'], insertbackground=colors['fg'])
        
        self.console_text.configure(bg=colors['accent'], fg=colors['fg'], insertbackground=colors['fg'])
        
        self.style.configure("TButton", background=colors['primary'], foreground='white')
        self.style.configure("TLabel", background=colors['bg'], foreground=colors['fg'])

    def browse_folders(self):
        folder = filedialog.askdirectory(title="Select Source Folder")
        if folder:
            if folder not in self.selected_folders:
                self.selected_folders.append(folder)
                self.update_selection_display()

    def browse_files(self):
        files = filedialog.askopenfilenames(
            title="Select Files to Organize",
            filetypes=[
                ("All Files", "*.*"),
                ("Documents", "*.pdf;*.doc;*.docx;*.txt;*.rtf"),
                ("Images", "*.jpg;*.jpeg;*.png;*.gif;*.bmp;*.svg"),
                ("Videos", "*.mp4;*.avi;*.mov;*.mkv;*.wmv"),
                ("Audio", "*.mp3;*.wav;*.flac;*.aac"),
                ("Archives", "*.zip;*.rar;*.7z;*.tar;*.gz")
            ]
        )
        if files:
            for file in files:
                if file not in self.selected_files:
                    self.selected_files.append(file)
            self.update_selection_display()

    def clear_selection(self):
        self.selected_files.clear()
        self.selected_folders.clear()
        self.update_selection_display()

    def remove_selected_item(self):
        selection = self.files_listbox.curselection()
        if selection:
            idx = selection[0]
            total_folders = len(self.selected_folders)
            
            if idx < total_folders:
                self.selected_folders.pop(idx)
            else:
                self.selected_files.pop(idx - total_folders)
            
            self.update_selection_display()

    def update_selection_display(self):
        self.files_listbox.delete(0, tk.END)
        
        for folder in self.selected_folders:
            self.files_listbox.insert(tk.END, f"{Path(folder).name} (folder)")
        
        for file in self.selected_files:
            self.files_listbox.insert(tk.END, f"{Path(file).name}")
        
        total = len(self.selected_files) + len(self.selected_folders)
        self.selection_count_var.set(f"Selected: {total} items")

    def browse_target(self):
        folder = filedialog.askdirectory(title="Select Target Folder")
        if folder:
            self.target_entry.delete(0, tk.END)
            self.target_entry.insert(0, folder)

    def preview_organization(self):
        if not self._validate_selection():
            return
        
        all_paths = self.selected_folders + self.selected_files
        target = self.target_entry.get().strip()
        
        self.console_text.config(state='normal')
        self.console_text.delete("1.0", tk.END)
        self.console_text.config(state='disabled')
        
        organize_files(
            all_paths,
            target,
            log_callback=self.log_to_console,
            status_callback=self._update_status,
            progress_callback=self._update_progress,
            preview_only=True
        )

    def organize_files_gui(self):
        if not self._validate_selection():
            return
        
        all_paths = self.selected_folders + self.selected_files
        target = self.target_entry.get().strip()
        
        self.console_text.config(state='normal')
        self.console_text.delete("1.0", tk.END)
        self.console_text.config(state='disabled')
        
        stats = organize_files(
            all_paths,
            target,
            log_callback=self.log_to_console,
            status_callback=self._update_status,
            progress_callback=self._update_progress,
            preview_only=False
        )
        
        if stats:
            self._show_statistics(stats)

    def undo_organization(self):
        result = undo_last_organize(log_callback=self.log_to_console)
        if result:
            self._update_status("Undo completed successfully!", "#ffc107")

    def _validate_selection(self):
        if not self.selected_files and not self.selected_folders:
            messagebox.showerror("Error", "Please select files or folders to organize.")
            return False
        
        target = self.target_entry.get().strip()
        if not target:
            messagebox.showerror("Error", "Please select a target folder.")
            return False
        
        return True

    def _update_status(self, message, color="#0984e3"):
        self.status_var.set(message)
        try:
            self.status_label.config(fg=color)
        except:
            pass

    def _update_progress(self, action, value):
        if action == "set_max":
            self.progress_bar['maximum'] = value
        elif action == "set_value":
            self.progress_bar['value'] = value

    def _show_statistics(self, stats):
        pass

    def show_help(self):
        help_text = """
File Organizer Pro - Help

How to use:
1. Select files or folders using the 'Add Files' or 'Add Folders' buttons
2. Choose a target folder where organized files will be placed
3. Use 'Preview' to see what will happen without moving files
4. Click 'Organize Files' to perform the organization
5. Use 'Undo' to reverse the last organization

Features:
• Smart categorization based on file extensions
• Duplicate file handling (automatic renaming)
• Empty file detection
• Undo support
• Dark/Light theme toggle
• Detailed logging and progress tracking

Tips:
• You can mix files and folders in your selection
• The app will scan folders recursively
• All operations are logged to 'organizer.log'
• Categories can be customized in 'config.json'
        """
        messagebox.showinfo("Help - File Organizer Pro", help_text)

    def create_ui(self):
        self.root.deiconify()
        self.root.title("File Organizer Pro")
        self.root.geometry("800x600")
        self.root.resizable(True, True)
        self.root.minsize(700, 500)
        
        self.style = ttk.Style()
        self.style.theme_use("clam")
        
        main_frame = tk.Frame(self.root, bg="#1a1a2e", padx=20, pady=15)
        main_frame.pack(fill=tk.BOTH, expand=True)
        self.widgets['frames'].append(main_frame)
        
        self._create_header(main_frame)
        self._create_source_section(main_frame)
        self._create_target_section(main_frame)
        self._create_progress_section(main_frame)
        self._create_action_buttons(main_frame)
        self._create_console(main_frame)
        
        self.toggle_theme()

    def _create_header(self, parent):
        header_frame = tk.Frame(parent, bg=parent['bg'])
        header_frame.pack(fill=tk.X, pady=(0, 20))
        self.widgets['frames'].append(header_frame)
        
        title_label = tk.Label(
            header_frame, 
            text="File Organizer Pro", 
            font=("Segoe UI", 24, "bold"),
            bg=header_frame['bg'], 
            fg="#0984e3"
        )
        title_label.pack(side=tk.LEFT)
        self.widgets['labels'].append(title_label)
        
        controls_frame = tk.Frame(header_frame, bg=header_frame['bg'])
        controls_frame.pack(side=tk.RIGHT)
        self.widgets['frames'].append(controls_frame)
        
        help_btn = tk.Button(
            controls_frame,
            text="Help",
            font=("Segoe UI", 12),
            bg="#6c757d",
            fg="white",
            command=self.show_help,
            cursor="hand2",
            relief="flat"
        )
        help_btn.pack(side=tk.LEFT, padx=(0, 10))
        self.widgets['buttons'].append(help_btn)
        
        self.theme_btn = tk.Button(
            controls_frame,
            text="Dark",
            font=("Segoe UI", 14),
            bg=controls_frame['bg'],
            fg="#a0a0a0",
            command=self.toggle_theme,
            cursor="hand2",
            relief="flat",
            bd=0
        )
        self.theme_btn.pack(side=tk.LEFT)

    def _create_source_section(self, parent):
        source_frame = tk.LabelFrame(
            parent,
            text="Source Selection",
            font=("Segoe UI", 12, "bold"),
            bg=parent['bg'],
            fg="#0984e3",
            padx=15,
            pady=10
        )
        source_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 15))
        self.widgets['frames'].append(source_frame)
        
        btn_frame = tk.Frame(source_frame, bg=source_frame['bg'])
        btn_frame.pack(fill=tk.X, pady=(0, 10))
        self.widgets['frames'].append(btn_frame)
        
        buttons_config = [
            ("Add Folders", self.browse_folders, "#0984e3"),
            ("Add Files", self.browse_files, "#0d6efd"),
            ("Clear All", self.clear_selection, "#0d6efd"),
            ("Remove Selected", self.remove_selected_item, "#ff0019")
        ]
        
        for text, command, color in buttons_config:
            btn = tk.Button(
                btn_frame,
                text=text,
                command=command,
                bg=color,
                fg="white",
                font=("Segoe UI", 10, "bold"),
                relief="flat",
                padx=15,
                pady=5
            )
            btn.pack(side=tk.LEFT, padx=(0, 10))
            self.widgets['buttons'].append(btn)
        
        self.selection_count_var = tk.StringVar(value="Selected: 0 items")
        count_label = tk.Label(
            btn_frame,
            textvariable=self.selection_count_var,
            font=("Segoe UI", 10),
            bg=btn_frame['bg'],
            fg="#6c757d"
        )
        count_label.pack(side=tk.RIGHT)
        self.widgets['labels'].append(count_label)
        
        list_frame = tk.Frame(source_frame, bg=source_frame['bg'])
        list_frame.pack(fill=tk.BOTH, expand=True)
        self.widgets['frames'].append(list_frame)
        
        self.files_listbox = tk.Listbox(
            list_frame,
            font=("Consolas", 10),
            bg="#2d3748",
            fg="white",
            selectbackground="#4a5568",
            relief="flat",
            height=6
        )
        
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical")
        scrollbar.config(command=self.files_listbox.yview)
        self.files_listbox.config(yscrollcommand=scrollbar.set)
        
        self.files_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.widgets['listboxes'].append(self.files_listbox)

    def _create_target_section(self, parent):
        target_frame = tk.LabelFrame(
            parent,
            text="Target Folder",
            font=("Segoe UI", 12, "bold"),
            bg=parent['bg'],
            fg="#dc3545",
            padx=15,
            pady=10
        )
        target_frame.pack(fill=tk.X, pady=(0, 15))
        self.widgets['frames'].append(target_frame)
        
        entry_frame = tk.Frame(target_frame, bg=target_frame['bg'])
        entry_frame.pack(fill=tk.X)
        self.widgets['frames'].append(entry_frame)
        
        self.target_entry = tk.Entry(
            entry_frame,
            font=("Segoe UI", 11),
            bg="#2d3748",
            fg="white",
            insertbackground="white",
            relief="flat"
        )
        self.target_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        self.widgets['entries'].append(self.target_entry)
        
        browse_btn = tk.Button(
            entry_frame,
            text="Browse",
            command=self.browse_target,
            bg="#dc3545",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            padx=20
        )
        browse_btn.pack(side=tk.RIGHT)
        self.widgets['buttons'].append(browse_btn)

    def _create_progress_section(self, parent):
        progress_frame = tk.Frame(parent, bg=parent['bg'])
        progress_frame.pack(fill=tk.X, pady=(0, 15))
        self.widgets['frames'].append(progress_frame)
        
        self.progress_bar = ttk.Progressbar(
            progress_frame,
            orient="horizontal",
            mode="determinate",
            style="TProgressbar"
        )
        self.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 15))
        
        self.status_var = tk.StringVar(value="Ready to organize files")
        self.status_label = tk.Label(
            progress_frame,
            textvariable=self.status_var,
            font=("Segoe UI", 11, "bold"),
            bg=progress_frame['bg'],
            fg="#0d6efd"
        )
        self.status_label.pack(side=tk.LEFT)
        self.widgets['labels'].append(self.status_label)

    def _create_action_buttons(self, parent):
        btn_frame = tk.Frame(parent, bg=parent['bg'])
        btn_frame.pack(fill=tk.X, pady=(0, 15))
        self.widgets['frames'].append(btn_frame)
        
        buttons = [
            ("Preview Organization", self.preview_organization, "#17a2b8"),
            ("Organize Files", self.organize_files_gui, "#17a2b8"),
            ("Undo Last Operation", self.undo_organization, "#ff0000")
        ]
        
        for text, command, color in buttons:
            btn = tk.Button(
                btn_frame,
                text=text,
                command=command,
                bg=color,
                fg="white" if color != "#ffc107" else "black",
                font=("Segoe UI", 12, "bold"),
                relief="flat",
                padx=20,
                pady=8
            )
            btn.pack(side=tk.LEFT, padx=(0, 15), fill=tk.X, expand=True)
            self.widgets['buttons'].append(btn)

    def _create_console(self, parent):
        console_frame = tk.LabelFrame(
            parent,
            text="Console Output",
            font=("Segoe UI", 12, "bold"),
            bg=parent['bg'],
            fg="#6c757d",
            padx=15,
            pady=10
        )
        console_frame.pack(fill=tk.BOTH, expand=True)
        self.widgets['frames'].append(console_frame)
        
        console_container = tk.Frame(console_frame, bg=console_frame['bg'])
        console_container.pack(fill=tk.BOTH, expand=True)
        self.widgets['frames'].append(console_container)
        
        self.console_text = tk.Text(
            console_container,
            bg="#1a1a2e",
            fg="white",
            insertbackground="white",
            relief="flat",
            font=("Consolas", 10),
            wrap=tk.WORD,
            state='disabled'
        )
        
        console_scrollbar = ttk.Scrollbar(console_container, orient="vertical")
        console_scrollbar.config(command=self.console_text.yview)
        self.console_text.config(yscrollcommand=console_scrollbar.set)
        
        self.console_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        console_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.console_text.tag_config("green", foreground="#28a745")
        self.console_text.tag_config("red", foreground="#28a745")
        self.console_text.tag_config("yellow", foreground="#28a745")
        self.console_text.tag_config("blue", foreground="#28a745")

    def run(self):
        self.root.mainloop()

def main():
    app = FileOrganizerApp()
    app.run()

if __name__ == "__main__":
    main()
