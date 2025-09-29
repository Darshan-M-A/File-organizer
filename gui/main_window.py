"""
main_window.py
Main GUI Window Module
Primary interface for File Organizer Pro - Fixed, completed and improved:
 - Thread-safe UI updates (marshal to main thread via root.after)
 - Robust config/database handling (defensive calls)
 - Graceful handling when optional modules are missing
 - Scanner / Malware Detector / Mail Reminder / Cloud Watch controls exposed
 - Duplicate detection scanning and results dialog integration (if available)
 - Undo support defensive for DB row access
 - Cleaner theming and widget tracking
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime
import json
import traceback

# Optional imports - handled gracefully
try:
    from gui.themes import ThemeManager
except Exception:
    ThemeManager = None

try:
    from gui.dialogs import (
        SettingsDialog,
        CustomRulesDialog,
        AboutDialog,
        DuplicatesDialog,
    )
except Exception:
    SettingsDialog = CustomRulesDialog = AboutDialog = DuplicatesDialog = None

try:
    from core.organizer import FileOrganizer
except Exception:
    FileOrganizer = None

try:
    from core.scheduler import TaskScheduler
except Exception:
    TaskScheduler = None

try:
    from core.watcher import FolderWatcher
except Exception:
    FolderWatcher: Any = None

try:
    from utils.hash_utils import DuplicateDetector
except Exception:
    DuplicateDetector = None

# Optional feature modules
try:
    from modules.mail_reminder import MailReminderService
except Exception:
    MailReminderService = None

try:
    from modules.scanner import FileScanner, SystemScanner
except Exception:
    FileScanner = SystemScanner = None

try:
    from modules.malware_detector import MalwareDetector
except Exception:
    MalwareDetector = None

# Fallback minimal theme manager to avoid crashes if not present
class _FallbackThemeManager:
    def __init__(self):
        self.current = "dark"

    def set_theme(self, name: str):
        self.current = name


# Helper - safe call to config that might be dict-like or provide methods
def _config_get(config, key, default=None):
    try:
        if hasattr(config, "get"):
            return config.get(key, default)
        # dict-style access
        return config[key] if key in config else default
    except Exception:
        return default


def _config_set(config, key, value):
    try:
        if hasattr(config, "set"):
            config.set(key, value)
            return
        if isinstance(config, dict):
            config[key] = value
            return
    except Exception:
        # Best-effort fallback: try attribute
        try:
            setattr(config, key, value)
        except Exception:
            pass


class FileOrganizerApp:
    """Main application class with improved stability and feature exposure"""

    def __init__(self, config, database):
        self.config = config
        self.db = database
        self.logger = logging.getLogger(__name__)
        logging.basicConfig(
            filename="organizer.log",
            level=logging.INFO,
            format="%(asctime)s - %(levelname)s - %(message)s",
        )

        # Core components: initialize if available, otherwise keep None
        try:
            self.organizer : Any= FileOrganizer(config, database) if FileOrganizer else None
        except Exception:
            self.organizer = None
            self.logger.exception("Failed to initialize FileOrganizer")

        try:
            self.scheduler = TaskScheduler(config, database, self.organizer) if TaskScheduler else None
        except Exception:
            self.scheduler = None
            self.logger.exception("Failed to initialize TaskScheduler")

        try:
            self.watcher = FolderWatcher(config, database, self.organizer) if FolderWatcher else None
        except Exception:
            self.watcher = None
            self.logger.exception("Failed to initialize FolderWatcher")

        # Optional services
        try:
            self.mail_service = MailReminderService(config) if MailReminderService else None
        except Exception:
            self.mail_service = None
            self.logger.exception("Failed to init MailReminderService")

        try:
            self.file_scanner: Any = FileScanner(config) if FileScanner else None
            self.system_scanner = SystemScanner(config) if SystemScanner else None
        except Exception:
            self.file_scanner = None
            self.system_scanner = None
            self.logger.exception("Failed to init scanner(s)")

        try:
            self.malware_detector = MalwareDetector(config) if MalwareDetector else None
        except Exception:
            self.malware_detector: Any = None
            self.logger.exception("Failed to init MalwareDetector")

        self.theme_manager = ThemeManager() if ThemeManager else _FallbackThemeManager()
        self.duplicate_detector = DuplicateDetector() if DuplicateDetector else None

        # GUI State
        self.root: Any = None
        self.is_dark_mode = True
        self.selected_files: List[str] = []
        self.selected_folders: List[str] = []
        self.current_operation: Optional[threading.Thread] = None
        self.cloud_watch_running = False

        # Widget tracking
        self.widgets = {"frames": [], "labels": [], "entries": [], "buttons": [], "listboxes": []}

        # Initialize GUI (this will build console_text and status vars before any logging)
        self._setup_gui()
        self._setup_callbacks()
        self._load_settings()

    # -------------------------
    # GUI boot / setup methods
    # -------------------------
    def _setup_gui(self):
        """Create root window and core UI pieces"""
        self.root = tk.Tk()
        self.root.withdraw()  # start hidden while building
        self.root.title("File Organizer Pro")
        self.root.geometry(_config_get(self.config, "window_geometry", "900x700"))
        self.root.minsize(800, 600)
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        self.style = ttk.Style()
        try:
            self.style.theme_use("clam")
        except Exception:
            pass

        # Build UI
        self.create_ui()
        self.root.deiconify()  # show after building

    def create_ui(self):
        """Create and layout all UI widgets"""
        # Determine and apply theme preference
        theme_name = _config_get(self.config, "theme", "dark")
        self.is_dark_mode = theme_name == "dark"
        self.theme_manager.set_theme(theme_name)

        main_frame = tk.Frame(self.root, bg="#1a1a2e", padx=12, pady=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        self.widgets["frames"].append(main_frame)

        # Header, source, target, progress, actions, console
        self._create_header(main_frame)
        self._create_source_section(main_frame)
        self._create_target_section(main_frame)
        self._create_progress_section(main_frame)
        self._create_action_buttons(main_frame)
        self._create_console(main_frame)

        # Footer area: optional feature controls (Scanner, Malware, Mail, Cloud watch)
        self._create_feature_controls(main_frame)

        # Final theme apply
        self.apply_theme(initial=True)

    # -------------------------
    # Header and sections
    # -------------------------
    def _create_header(self, parent):
        header_frame = tk.Frame(parent, bg=parent["bg"])
        header_frame.pack(fill=tk.X, pady=(0, 8))
        self.widgets["frames"].append(header_frame)

        title_label = tk.Label(
            header_frame,
            text="📁 File Organizer Pro",
            font=("Segoe UI", 20, "bold"),
            bg=header_frame["bg"],
            fg="#0984e3",
        )
        title_label.pack(side=tk.LEFT)
        self.widgets["labels"].append(title_label)

        controls_frame = tk.Frame(header_frame, bg=header_frame["bg"])
        controls_frame.pack(side=tk.RIGHT)
        self.widgets["frames"].append(controls_frame)

        # Menu buttons
        menu_buttons = [
            ("⚙️ Settings", self.show_settings),
            ("❓ Help", self.show_help),
            ("ℹ️ About", self.show_about),
        ]
        for text, command in menu_buttons:
            btn = tk.Button(
                controls_frame,
                text=text,
                font=("Segoe UI", 10),
                bg="#6c757d",
                fg="white",
                command=command,
                cursor="hand2",
                relief="flat",
                padx=8,
            )
            btn.pack(side=tk.LEFT, padx=(4, 4))
            self.widgets["buttons"].append(btn)

        self.theme_btn = tk.Button(
            controls_frame,
            text="🌙 Dark" if self.is_dark_mode else "☀️ Light",
            font=("Segoe UI", 10),
            bg=controls_frame["bg"],
            fg="#a0a0a0",
            command=self.toggle_theme,
            cursor="hand2",
            relief="flat",
            bd=0,
            padx=8,
        )
        self.theme_btn.pack(side=tk.LEFT, padx=(4, 0))

    def _create_source_section(self, parent):
        source_frame = tk.LabelFrame(
            parent,
            text="📂 Source Selection",
            font=("Segoe UI", 12, "bold"),
            bg=parent["bg"],
            fg="#0984e3",
            padx=8,
            pady=8,
        )
        source_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        self.widgets["frames"].append(source_frame)

        btn_frame = tk.Frame(source_frame, bg=source_frame["bg"])
        btn_frame.pack(fill=tk.X, pady=(0, 8))
        self.widgets["frames"].append(btn_frame)

        buttons_config = [
            ("📁 Add Folders", self.browse_folders),
            ("📄 Add Files", self.browse_files),
            ("🔍 Find Duplicates", self.find_duplicates),
            ("🗑️ Clear All", self.clear_selection),
            ("❌ Remove Selected", self.remove_selected_item),
        ]

        for text, command in buttons_config:
            btn = tk.Button(
                btn_frame,
                text=text,
                command=command,
                bg="#0d6efd",
                fg="white",
                font=("Segoe UI", 10, "bold"),
                relief="flat",
                padx=10,
                pady=5,
                cursor="hand2",
            )
            btn.pack(side=tk.LEFT, padx=(4, 6))
            self.widgets["buttons"].append(btn)

        self.selection_count_var = tk.StringVar(value="Selected: 0 items")
        count_label = tk.Label(
            btn_frame,
            textvariable=self.selection_count_var,
            font=("Segoe UI", 10, "bold"),
            bg=btn_frame["bg"],
            fg="#28a745",
        )
        count_label.pack(side=tk.RIGHT)
        self.widgets["labels"].append(count_label)

        list_frame = tk.Frame(source_frame, bg=source_frame["bg"])
        list_frame.pack(fill=tk.BOTH, expand=True)
        self.widgets["frames"].append(list_frame)

        self.files_listbox = tk.Listbox(
            list_frame,
            font=("Consolas", 11),
            bg="#2d3748",
            fg="white",
            selectbackground="#4a5568",
            relief="flat",
            height=8,
        )
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical")
        scrollbar.config(command=self.files_listbox.yview)
        self.files_listbox.config(yscrollcommand=scrollbar.set)

        self.files_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.widgets["listboxes"].append(self.files_listbox)

    def _create_target_section(self, parent):
        target_frame = tk.LabelFrame(
            parent,
            text="🎯 Target Folder",
            font=("Segoe UI", 12, "bold"),
            bg=parent["bg"],
            fg="#dc3545",
            padx=8,
            pady=8,
        )
        target_frame.pack(fill=tk.X, pady=(0, 8))
        self.widgets["frames"].append(target_frame)

        entry_frame = tk.Frame(target_frame, bg=target_frame["bg"])
        entry_frame.pack(fill=tk.X)
        self.widgets["frames"].append(entry_frame)

        self.target_entry = tk.Entry(
            entry_frame,
            font=("Segoe UI", 12),
            bg="#2d3748",
            fg="white",
            insertbackground="white",
            relief="flat",
        )
        self.target_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        self.widgets["entries"].append(self.target_entry)

        browse_btn = tk.Button(
            entry_frame,
            text="📁 Browse",
            command=self.browse_target,
            bg="#dc3545",
            fg="white",
            font=("Segoe UI", 11, "bold"),
            relief="flat",
            padx=16,
            cursor="hand2",
        )
        browse_btn.pack(side=tk.RIGHT)
        self.widgets["buttons"].append(browse_btn)

    def _create_progress_section(self, parent):
        progress_frame = tk.Frame(parent, bg=parent["bg"])
        progress_frame.pack(fill=tk.X, pady=(0, 8))
        self.widgets["frames"].append(progress_frame)

        self.progress_bar = ttk.Progressbar(progress_frame, orient="horizontal", mode="determinate", length=300)
        self.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 12))

        self.status_var = tk.StringVar(value="Ready to organize files")
        self.status_label = tk.Label(
            progress_frame,
            textvariable=self.status_var,
            font=("Segoe UI", 10, "bold"),
            bg=progress_frame["bg"],
            fg="#0d6efd",
        )
        self.status_label.pack(side=tk.LEFT)
        self.widgets["labels"].append(self.status_label)

    def _create_action_buttons(self, parent):
        btn_frame = tk.Frame(parent, bg=parent["bg"])
        btn_frame.pack(fill=tk.X, pady=(0, 8))
        self.widgets["frames"].append(btn_frame)

        buttons = [
            ("👁️ Preview Organization", self.preview_organization),
            ("🚀 Organize Files", self.organize_files_gui),
            ("↶ Undo Last Operation", self.undo_organization),
        ]
        for text, command in buttons:
            color = "#17a2b8" if "Preview" in text else ("#28a745" if "Organize" in text else "#ffc107")
            fg = "white" if color != "#ffc107" else "black"
            btn = tk.Button(
                btn_frame,
                text=text,
                command=command,
                bg=color,
                fg=fg,
                font=("Segoe UI", 11, "bold"),
                relief="flat",
                padx=16,
                pady=8,
                cursor="hand2",
            )
            btn.pack(side=tk.LEFT, padx=(6, 8), fill=tk.X, expand=True)
            self.widgets["buttons"].append(btn)

    def _create_console(self, parent):
        console_frame = tk.LabelFrame(
            parent,
            text="📋 Console Output",
            font=("Segoe UI", 12, "bold"),
            bg=parent["bg"],
            fg="#6c757d",
            padx=8,
            pady=8,
        )
        console_frame.pack(fill=tk.BOTH, expand=True)
        self.widgets["frames"].append(console_frame)

        console_container = tk.Frame(console_frame, bg=console_frame["bg"])
        console_container.pack(fill=tk.BOTH, expand=True)
        self.widgets["frames"].append(console_container)

        self.console_text = tk.Text(
            console_container,
            bg="#1a1a2e",
            fg="white",
            insertbackground="white",
            relief="flat",
            font=("Consolas", 10),
            wrap=tk.WORD,
            state="disabled",
        )

        console_scrollbar = ttk.Scrollbar(console_container, orient="vertical")
        console_scrollbar.config(command=self.console_text.yview)
        self.console_text.config(yscrollcommand=console_scrollbar.set)
        self.console_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        console_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # text tags (colors)
        try:
            self.console_text.tag_config("green", foreground="#28a745")
            self.console_text.tag_config("red", foreground="#dc3545")
            self.console_text.tag_config("yellow", foreground="#ffc107")
            self.console_text.tag_config("blue", foreground="#007bff")
            self.console_text.tag_config("white", foreground="#ffffff")
        except Exception:
            pass

    def _create_feature_controls(self, parent):
        """Buttons and status for optional features: scanner, malware, mail reminder, cloud watch"""
        feature_frame = tk.LabelFrame(parent, text="🔧 Features", bg=parent["bg"], padx=8, pady=8)
        feature_frame.pack(fill=tk.X, pady=(8, 0))
        self.widgets["frames"].append(feature_frame)

        left = tk.Frame(feature_frame, bg=feature_frame["bg"])
        left.pack(side=tk.LEFT)
        right = tk.Frame(feature_frame, bg=feature_frame["bg"])
        right.pack(side=tk.RIGHT)
        self.widgets["frames"].append(left)
        self.widgets["frames"].append(right)

        # Scanner controls
        self.scanner_btn = tk.Button(left, text="🧭 Run File Scan", command=self.scan_files, bg="#17a2b8", fg="white")
        self.scanner_btn.pack(side=tk.LEFT, padx=(4, 6))
        self.widgets["buttons"].append(self.scanner_btn)

        self.malware_btn = tk.Button(
            left,
            text="🛡️ Run Malware Scan",
            command=self.malware_scan,
            bg="#dc3545",
            fg="white",
        )
        self.malware_btn.pack(side=tk.LEFT, padx=(4, 6))
        self.widgets["buttons"].append(self.malware_btn)

        # Mail setup
        self.mail_btn = tk.Button(right, text="✉️ Configure Email", command=self.setup_mail, bg="#6c757d", fg="white")
        self.mail_btn.pack(side=tk.LEFT, padx=(4, 6))
        self.widgets["buttons"].append(self.mail_btn)

        # Cloud watch toggle (Folder watcher)
        self.cloud_btn = tk.Button(
            right,
            text="☁️ Start Cloud Watch",
            command=self.toggle_cloud_watch,
            bg="#0d6efd",
            fg="white",
        )
        self.cloud_btn.pack(side=tk.LEFT, padx=(4, 6))
        self.widgets["buttons"].append(self.cloud_btn)

    # -------------------------
    # Theme and UI helpers
    # -------------------------
    def apply_theme(self, initial=False):
        """Apply colors and styles across widgets according to is_dark_mode"""
        if self.is_dark_mode:
            colors = {
                "bg": "#1a1a2e",
                "fg": "#eee",
                "accent": "#2d3748",
                "primary": "#0984e3",
                "secondary": "#533483",
                "success": "#06d6a0",
                "warning": "#ffd23f",
                "error": "#f72585",
            }
            self.theme_btn.config(text="🌙 Dark")
        else:
            colors = {
                "bg": "#f8f9fa",
                "fg": "#212529",
                "accent": "#e9ecef",
                "primary": "#0d6efd",
                "secondary": "#6c757d",
                "success": "#28a745",
                "warning": "#ffc107",
                "error": "#dc3545",
            }
            self.theme_btn.config(text="☀️ Light")

        # Root
        try:
            self.root.configure(bg=colors["bg"])
        except Exception:
            pass

        # Frames
        for f in self.widgets["frames"]:
            try:
                f.configure(bg=colors["bg"])
            except Exception:
                pass

        # Labels
        for lbl in self.widgets["labels"]:
            try:
                lbl.configure(bg=colors["bg"], fg=colors["fg"])
            except Exception:
                pass

        # Entries
        for ent in self.widgets["entries"]:
            try:
                ent.configure(bg=colors["accent"], fg=colors["fg"], insertbackground=colors["fg"])
            except Exception:
                pass

        # Listboxes
        for lb in self.widgets["listboxes"]:
            try:
                lb.configure(bg=colors["accent"], fg=colors["fg"], selectbackground=colors["primary"])
            except Exception:
                pass

        # Console
        try:
            self.console_text.configure(bg=colors["accent"], fg=colors["fg"], insertbackground=colors["fg"])
        except Exception:
            pass

        # ttk style updates
        try:
            self.style.configure("TButton", background=colors["primary"], foreground="white")
            self.style.configure("TLabel", background=colors["bg"], foreground=colors["fg"])
            self.style.configure("TProgressbar", background=colors["primary"])
        except Exception:
            pass

        # Save theme preference
        _config_set(self.config, "theme", "dark" if self.is_dark_mode else "light")
        if initial:
            # minor delay to ensure UI is ready
            self.root.after(100, lambda: self.log_to_console("Theme applied", "white"))

    def toggle_theme(self):
        self.is_dark_mode = not self.is_dark_mode
        self.apply_theme()

    # -------------------------
    # Selection / browsing
    # -------------------------
    def browse_folders(self):
        folder = filedialog.askdirectory(title="Select Source Folder")
        if folder:
            if folder not in self.selected_folders:
                self.selected_folders.append(folder)
                self.update_selection_display()
                self.log_to_console(f"Added folder: {Path(folder).name}", "green")
                _config_set(self.config, "selected_folders", self.selected_folders)

    def browse_files(self):
        files = filedialog.askopenfilenames(
            title="Select Files to Organize",
            filetypes=[
                ("All Files", "*.*"),
                ("Documents", "*.pdf;*.doc;*.docx;*.txt;*.rtf"),
                ("Images", "*.jpg;*.jpeg;*.png;*.gif;*.bmp;*.svg"),
                ("Videos", "*.mp4;*.avi;*.mov;*.mkv;*.wmv"),
                ("Audio", "*.mp3;*.wav;*.flac;*.aac"),
                ("Archives", "*.zip;*.rar;*.7z;*.tar;*.gz"),
            ],
        )
        if files:
            added_count = 0
            for file in files:
                if file not in self.selected_files:
                    self.selected_files.append(file)
                    added_count += 1

            if added_count > 0:
                self.update_selection_display()
                self.log_to_console(f"Added {added_count} files", "green")

    def clear_selection(self):
        count = len(self.selected_files) + len(self.selected_folders)
        self.selected_files.clear()
        self.selected_folders.clear()
        self.update_selection_display()
        if count > 0:
            self.log_to_console(f"Cleared {count} items from selection", "yellow")
            _config_set(self.config, "selected_folders", self.selected_folders)

    def remove_selected_item(self):
        selection = self.files_listbox.curselection()
        if selection:
            idx = selection[0]
            total_folders = len(self.selected_folders)
            if idx < total_folders:
                removed = self.selected_folders.pop(idx)
                self.log_to_console(f"Removed folder: {Path(removed).name}", "yellow")
            else:
                removed = self.selected_files.pop(idx - total_folders)
                self.log_to_console(f"Removed file: {Path(removed).name}", "yellow")
            self.update_selection_display()
            _config_set(self.config, "selected_folders", self.selected_folders)

    def update_selection_display(self):
        """Update listbox, selection count and persist folders"""
        # marshal to UI thread
        def _update():
            self.files_listbox.delete(0, tk.END)
            for folder in self.selected_folders:
                self.files_listbox.insert(tk.END, f"📁 {Path(folder).name}")
            for file in self.selected_files:
                self.files_listbox.insert(tk.END, f"📄 {Path(file).name}")
            total = len(self.selected_files) + len(self.selected_folders)
            self.selection_count_var.set(f"Selected: {total} items")

        try:
            self.root.after(0, _update)
        except Exception:
            _update()

    # -------------------------
    # Target selection
    # -------------------------
    def browse_target(self):
        folder = filedialog.askdirectory(title="Select Target Folder")
        if folder:
            self.target_entry.delete(0, tk.END)
            self.target_entry.insert(0, folder)
            self.log_to_console(f"Target folder set: {Path(folder).name}", "blue")
            _config_set(self.config, "last_target", folder)

    # -------------------------
    # Organization flows
    # -------------------------
    def preview_organization(self):
        if not self._validate_selection():
            return
        self.log_to_console("=== PREVIEW MODE ===", "yellow")
        self.log_to_console("No files will be moved during preview", "yellow")
        # clear console area (thread-safe)
        try:
            self.root.after(0, lambda: self._clear_console())
        except Exception:
            self._clear_console()
        self._start_organization_thread(preview_only=True)

    def organize_files_gui(self):
        if not self._validate_selection():
            return
        total_items = len(self.selected_files) + len(self.selected_folders)
        result = messagebox.askyesno("Confirm Organization", f"This will organize {total_items} items. Continue?")
        if not result:
            return
        self.log_to_console("=== STARTING ORGANIZATION ===", "green")
        try:
            self.root.after(0, lambda: self._clear_console())
        except Exception:
            self._clear_console()
        self._start_organization_thread(preview_only=False)

    def _start_organization_thread(self, preview_only=False):
        # disable organize-like buttons
        def _disable():
            for btn in self.widgets["buttons"]:
                try:
                    if "Organize" in btn.cget("text") or "Preview" in btn.cget("text"):
                        btn.config(state="disabled")
                except Exception:
                    pass

        def _enable():
            for btn in self.widgets["buttons"]:
                try:
                    if "Organize" in btn.cget("text") or "Preview" in btn.cget("text"):
                        btn.config(state="normal")
                except Exception:
                    pass

        try:
            self.root.after(0, _disable)
        except Exception:
            _disable()

        def target():
            try:
                all_paths = self.selected_folders + self.selected_files
                target = self.target_entry.get().strip()
                # set callbacks to marshal progress/status updates
                if self.organizer:
                    self.organizer.set_progress_callback(self._update_progress)
                    self.organizer.set_status_callback(self._update_status)
                if preview_only:
                    self._update_status("Analyzing files for preview...")
                    session_id = None
                    try:
                        if hasattr(self.db, "start_session"):
                            session_id = self.db.start_session()
                        total_files = 0
                        for path_str in all_paths:
                            p = Path(path_str)
                            if p.is_file():
                                total_files += 1
                            elif p.is_dir():
                                total_files += sum(1 for f in p.rglob("*") if f.is_file())
                        self._thread_safe_log(f"Would process {total_files} files", "blue")
                        self._update_status("Preview complete")
                    finally:
                        try:
                            if session_id and hasattr(self.db, "end_session"):
                                self.db.end_session(session_id)
                        except Exception:
                            pass
                else:
                    if not self.organizer:
                        raise RuntimeError("Organizer core is not available (FileOrganizer missing).")
                    stats = self.organizer.organize_folders(all_paths, target_folder=target)
                    # marshal completion to main thread
                    self.root.after(0, lambda: self._organization_complete(stats))
            except Exception as e:
                self.logger.exception("Organization error")
                self.root.after(0, lambda: self._organization_error(str(e)))
            finally:
                try:
                    self.root.after(0, _enable)
                except Exception:
                    _enable()

        self.current_operation = threading.Thread(target=target, daemon=True)
        self.current_operation.start()

    def _organization_complete(self, stats: Dict[str, int]):
        message = (
            f"Organization complete! Organized: {stats.get('organized_files', 0)}, "
            f"Skipped: {stats.get('skipped_files', 0)}, Errors: {stats.get('errors', 0)}"
        )
        self._update_status(message)
        self.log_to_console(message, "green")
        try:
            self._update_progress("set_value", 100)
        except Exception:
            pass
        messagebox.showinfo("Organization Complete", message)

    def _organization_error(self, error_message):
        self._update_status(f"Organization failed: {error_message}")
        self.log_to_console(f"ERROR: {error_message}", "red")
        messagebox.showerror("Organization Error", f"An error occurred: {error_message}")

    # -------------------------
    # Undo operation
    # -------------------------
    def undo_organization(self):
        try:
            cursor = getattr(self.db, "conn", None)
            if cursor is None:
                # maybe db offers helper
                if hasattr(self.db, "get_last_session_id"):
                    session_id = self.db.get_last_session_id()
                else:
                    session_id = None
            else:
                try:
                    cur = self.db.conn.cursor()
                    cur.execute("SELECT session_id FROM sessions ORDER BY start_time DESC LIMIT 1")
                    row = cur.fetchone()
                    if isinstance(row, dict):
                        session_id = row.get("session_id")
                    elif isinstance(row, (list, tuple)):
                        session_id = row[0] if row else None
                    else:
                        # sqlite3.Row fallback (mapping)
                        session_id = row["session_id"] if row and "session_id" in row else None
                except Exception:
                    session_id = None

            if not session_id:
                messagebox.showinfo("No Operations", "No operations to undo.")
                return

            result = messagebox.askyesno("Confirm Undo", "This will undo all file movements from the last session. Continue?")
            if not result:
                return

            self.log_to_console("Starting undo operation...", "yellow")
            if hasattr(self.db, "rollback_session"):
                success = self.db.rollback_session(session_id)
            else:
                # fallback: try organizer undo if available
                success = False
                if self.organizer and hasattr(self.organizer, "undo_session"):
                    success = self.organizer.undo_session(session_id)

            if success:
                message = "Undo operation completed successfully"
                self.log_to_console(message, "green")
                self._update_status(message)
                messagebox.showinfo("Undo Complete", message)
            else:
                message = "Could not undo the operation"
                self.log_to_console(message, "red")
                self._update_status(message)
                messagebox.showwarning("Undo Failed", message)
        except Exception as e:
            self.logger.exception("Undo error")
            error_msg = f"Error during undo: {e}"
            self.log_to_console(error_msg, "red")
            messagebox.showerror("Undo Error", error_msg)

    # -------------------------
    # Duplicate scanning
    # -------------------------
    def find_duplicates(self):
        if not self.selected_files and not self.selected_folders:
            messagebox.showwarning("No Selection", "Please select folders or files to scan for duplicates.")
            return

        self.log_to_console("Searching for duplicates...", "blue")
        self._update_status("Scanning for duplicates...")

        def scan_duplicates():
            try:
                paths_to_scan = []
                for folder_str in self.selected_folders:
                    p = Path(folder_str)
                    if p.exists():
                        paths_to_scan.append(p)
                file_dirs = set()
                for file_str in self.selected_files:
                    p = Path(file_str)
                    if p.exists():
                        file_dirs.add(p.parent)
                paths_to_scan.extend(file_dirs)
                if not paths_to_scan:
                    self.root.after(0, lambda: messagebox.showwarning("No Valid Paths", "No valid paths found to scan."))
                    return

                if not self.duplicate_detector:
                    raise RuntimeError("Duplicate detector module not available.")
                duplicates = self.duplicate_detector.find_duplicates_across_directories(paths_to_scan)
                self.root.after(0, lambda: self._show_duplicates_result(duplicates))
            except Exception as e:
                self.logger.exception("Duplicate scan error")
                self.root.after(0, lambda: self._duplicates_error(str(e)))

        threading.Thread(target=scan_duplicates, daemon=True).start()

    def _show_duplicates_result(self, duplicates):
        if not duplicates:
            messagebox.showinfo("No Duplicates", "No duplicate files found.")
            self.log_to_console("Duplicate scan complete - no duplicates found", "green")
            self._update_status("No duplicates found")
            return

        # If dialog class exists, use it; otherwise log and show summary
        if DuplicatesDialog:
            try:
                dialog = DuplicatesDialog(self.root, duplicates, self.theme_manager)
                self.log_to_console(f"Found {len(duplicates)} groups of duplicate files", "yellow")
                self._update_status(f"Found {len(duplicates)} groups of duplicates")
            except Exception:
                # fallback
                self.log_to_console(f"Found {len(duplicates)} groups of duplicate files", "yellow")
                messagebox.showinfo("Duplicates Found", f"Found {len(duplicates)} groups of duplicate files")
        else:
            self.log_to_console(f"Found {len(duplicates)} groups of duplicate files", "yellow")
            messagebox.showinfo("Duplicates Found", f"Found {len(duplicates)} groups of duplicate files")

    def _duplicates_error(self, error_message):
        self._update_status(f"Duplicate scan failed: {error_message}")
        self.log_to_console(f"Duplicate scan error: {error_message}", "red")
        messagebox.showerror("Scan Error", f"Error scanning for duplicates: {error_message}")

    # -------------------------
    # Scanning & malware
    # -------------------------
    def scan_files(self):
        if not self.selected_folders and not self.selected_files:
            messagebox.showwarning("No Selection", "Please select folders or files to scan.")
            return
        if not self.file_scanner:
            messagebox.showerror("Not Available", "File scanner module is not available.")
            return

        self.log_to_console("Starting file scan...", "blue")
        self._update_status("Scanning files...")

        def perform_scan():
            try:
                scan_results = []
                for folder_str in self.selected_folders:
                    p = Path(folder_str)
                    if p.exists():
                        res = self.file_scanner.scan_directory(p)
                        scan_results.append(res)
                scanned_dirs = set()
                for file_str in self.selected_files:
                    p = Path(file_str)
                    if p.exists():
                        parent = p.parent
                        if str(parent) not in scanned_dirs:
                            res = self.file_scanner.scan_directory(parent, recursive=False)
                            scan_results.append(res)
                            scanned_dirs.add(str(parent))
                self.root.after(0, lambda: self._show_scan_results(scan_results))
            except Exception as e:
                self.logger.exception("File scan error")
                self.root.after(0, lambda: self._scan_error(str(e)))

        threading.Thread(target=perform_scan, daemon=True).start()

    def _show_scan_results(self, scan_results):
        total_files = sum(result.get("statistics", {}).get("total_files", 0) for result in scan_results if isinstance(result, dict))
        total_size = sum(result.get("statistics", {}).get("total_size", 0) for result in scan_results if isinstance(result, dict))
        message = f"Scan complete!\nFiles scanned: {total_files}\nTotal size: {self._format_size(total_size)}"
        messagebox.showinfo("Scan Complete", message)
        self.log_to_console(f"File scan complete - {total_files} files analyzed", "green")
        self._update_status("Scan complete")

    def _scan_error(self, error_message):
        self._update_status(f"Scan failed: {error_message}")
        self.log_to_console(f"Scan error: {error_message}", "red")
        messagebox.showerror("Scan Error", f"Error during scan: {error_message}")

    def malware_scan(self):
        if not self.selected_folders and not self.selected_files:
            messagebox.showwarning("No Selection", "Please select folders or files to scan for malware.")
            return
        if not self.malware_detector:
            messagebox.showerror("Not Available", "Malware detector module is not available.")
            return

        self.log_to_console("Starting malware scan...", "blue")
        self._update_status("Scanning for malware...")

        def perform_malware_scan():
            try:
                scan_results = []
                for folder_str in self.selected_folders:
                    p = Path(folder_str)
                    if p.exists():
                        res = self.malware_detector.scan_directory(p)
                        scan_results.append(res)
                for file_str in self.selected_files:
                    p = Path(file_str)
                    if p.exists():
                        res = self.malware_detector.scan_file(p)
                        scan_results.append(res)
                self.root.after(0, lambda: self._show_malware_results(scan_results))
            except Exception as e:
                self.logger.exception("Malware scan error")
                self.root.after(0, lambda: self._malware_scan_error(str(e)))

        threading.Thread(target=perform_malware_scan, daemon=True).start()

    def _show_malware_results(self, scan_results):
        total_threats = 0
        malware_files = 0
        suspicious_files = 0
        for result in scan_results:
            if isinstance(result, dict):
                if "threats_found" in result and isinstance(result["threats_found"], list):
                    total_threats += len(result["threats_found"])
                    lvl = result.get("threat_level")
                    if lvl == "malware":
                        malware_files += 1
                    elif lvl == "suspicious":
                        suspicious_files += 1
                else:
                    total_threats += int(result.get("threats_found", 0))
                    malware_files += int(result.get("malware_files", 0))
                    suspicious_files += int(result.get("suspicious_files", 0))

        if total_threats > 0:
            message = (
                f"⚠️ Malware scan complete!\n\nThreats found: {total_threats}\n"
                f"Malware files: {malware_files}\nSuspicious files: {suspicious_files}\n\nCheck the console for details."
            )
            messagebox.showwarning("Threats Detected", message)
            self.log_to_console(f"MALWARE SCAN: {total_threats} threats detected!", "red")
        else:
            message = "✅ Malware scan complete!\n\nNo threats detected. All files appear clean."
            messagebox.showinfo("Scan Clean", message)
            self.log_to_console("Malware scan complete - no threats detected", "green")
        self._update_status("Malware scan complete")

    def _malware_scan_error(self, error_message):
        self._update_status(f"Malware scan failed: {error_message}")
        self.log_to_console(f"Malware scan error: {error_message}", "red")
        messagebox.showerror("Malware Scan Error", f"Error during malware scan: {error_message}")

    # -------------------------
    # Mail setup
    # -------------------------
    def setup_mail(self):
        try:
            from gui.dialogs import MailSetupDialog  # import lazily
            dialog = MailSetupDialog(self.root, self.config, self.theme_manager)
            if getattr(dialog, "result", False):
                self.log_to_console("Email settings configured", "green")
                self._update_status("Email configured")
        except Exception:
            if not MailReminderService:
                messagebox.showerror("Not Available", "Mail reminder service is not available.")
            else:
                self.log_to_console("Mail setup dialog could not be opened", "red")
                self.logger.exception("Mail setup error")
                messagebox.showerror("Error", "Could not open mail setup dialog.")

    # -------------------------
    # Cloud watch (FolderWatcher) control
    # -------------------------
    def toggle_cloud_watch(self):
        if not self.watcher:
            messagebox.showerror("Not Available", "Folder watcher (cloud watch) is not available.")
            return

        if not self.cloud_watch_running:
            try:
                self.watcher.start(self.selected_folders or None)
                self.cloud_watch_running = True
                self.cloud_btn.config(text="☁️ Stop Cloud Watch", bg="#dc3545")
                self.log_to_console("Cloud Watch started", "green")
                self._update_status("Cloud Watch running")
            except Exception as e:
                self.logger.exception("Failed to start cloud watch")
                self.log_to_console(f"Failed to start Cloud Watch: {e}", "red")
                messagebox.showerror("Error", f"Could not start Cloud Watch: {e}")
        else:
            try:
                self.watcher.stop()
                self.cloud_watch_running = False
                self.cloud_btn.config(text="☁️ Start Cloud Watch", bg="#0d6efd")
                self.log_to_console("Cloud Watch stopped", "yellow")
                self._update_status("Cloud Watch stopped")
            except Exception as e:
                self.logger.exception("Failed to stop cloud watch")
                self.log_to_console(f"Failed to stop Cloud Watch: {e}", "red")
                messagebox.showerror("Error", f"Could not stop Cloud Watch: {e}")

    # -------------------------
    # Status / progress / console helpers
    # -------------------------
    def log_to_console(self, message: str, tag: str = "white"):
        """Public method to log to console. Thread-safe wrapper."""
        try:
            self.root.after(0, lambda: self._thread_safe_log(message, tag))
        except Exception:
            self._thread_safe_log(message, tag)

    def _thread_safe_log(self, message: str, tag: str = "white"):
        """Actual insertion into text widget (must run on main thread)."""
        try:
            self.console_text.config(state="normal")
            # Add timestamp
            now = datetime.now().strftime("%H:%M:%S")
            self.console_text.insert(tk.END, f"[{now}] {message}\n", tag)
            self.console_text.see(tk.END)
            self.console_text.config(state="disabled")
        except Exception:
            # last-resort: print to stdout
            print(f"[CONSOLE] {message}")

    def _clear_console(self):
        try:
            self.console_text.config(state="normal")
            self.console_text.delete("1.0", tk.END)
            self.console_text.config(state="disabled")
        except Exception:
            pass

    def _update_status(self, message: str, color: str = "#0984e3"):
        try:
            def _set():
                self.status_var.set(message)
                try:
                    self.status_label.config(fg=color)
                except Exception:
                    pass

            self.root.after(0, _set)
        except Exception:
            try:
                self.status_var.set(message)
            except Exception:
                pass

    def _update_progress(self, action: str, value: int = 0):
        def _do():
            try:
                if action == "set_max":
                    self.progress_bar["maximum"] = value
                elif action == "set_value":
                    self.progress_bar["value"] = value
            except Exception:
                pass

        try:
            self.root.after(0, _do)
        except Exception:
            _do()

    # -------------------------
    # Utilities & validation
    # -------------------------
    def _format_size(self, size_bytes):
        try:
            size = float(size_bytes)
        except Exception:
            return "0 B"
        for unit in ["B", "KB", "MB", "GB", "TB"]:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} PB"

    def _validate_selection(self):
        if not self.selected_files and not self.selected_folders:
            messagebox.showerror("Error", "Please select files or folders to organize.")
            return False
        target = self.target_entry.get().strip()
        if not target:
            messagebox.showerror("Error", "Please select a target folder.")
            return False
        if not Path(target).exists():
            messagebox.showerror("Error", "Target folder does not exist.")
            return False
        return True

    # -------------------------
    # Settings / help / about
    # -------------------------
    def show_help(self):
        help_text = (
            "File Organizer Pro - Help\n\n"
            "How to use:\n"
            "1. Select files or folders using the 'Add Files' or 'Add Folders' buttons\n"
            "2. Choose a target folder where organized files will be placed\n"
            "3. Use 'Preview' to see what will happen without moving files\n"
            "4. Click 'Organize Files' to perform the organization\n"
            "5. Use 'Undo' to reverse the last organization\n\n"
            "Features:\n"
            "• Smart categorization based on file extensions\n"
            "• Duplicate file handling (automatic renaming)\n"
            "• Empty file detection and handling\n"
            "• Complete undo support with database logging\n"
            "• Dark/Light theme toggle\n"
            "• Detailed logging and progress tracking\n            "
        )
        messagebox.showinfo("Help - File Organizer Pro", help_text)

    def show_settings(self):
        if not SettingsDialog:
            messagebox.showerror("Not Available", "Settings dialog is not available (missing gui.dialogs).")
            return
        dialog = SettingsDialog(self.root, self.config, self.theme_manager)
        if getattr(dialog, "result", False):
            try:
                self.load_config()
                self.log_to_console("Settings updated", "green")
            except Exception:
                self.log_to_console("Error applying settings", "red")

    def show_about(self):
        if AboutDialog:
            try:
                AboutDialog(self.root, self.theme_manager)
            except Exception:
                messagebox.showinfo("About", "File Organizer Pro\n(About dialog failed to open)")
        else:
            messagebox.showinfo("About", "File Organizer Pro\nVersion: (dialogs not available)")

    # -------------------------
    # Config loading and callbacks
    # -------------------------
    def _setup_callbacks(self):
        def progress_callback(percentage, message=""):
            self._update_progress("set_value", percentage)
            if message:
                self._update_status(message)

        try:
            if self.organizer:
                self.organizer.set_progress_callback(progress_callback)
                self.organizer.set_status_callback(self._update_status)
        except Exception:
            pass

    def load_config(self):
        """Load configuration categories and apply defaults if missing"""
        try:
            categories = None
            if hasattr(self.config, "get_categories"):
                categories = self.config.get_categories()
            else:
                categories = _config_get(self.config, "categories", None)

            if not categories:
                categories = {
                    "Images": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".webp"],
                    "Videos": [".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm"],
                    "Documents": [".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".xls", ".xlsx"],
                    "Audio": [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"],
                    "Archives": [".zip", ".rar", ".7z", ".tar", ".gz", ".bz2"],
                    "Executables": [".exe", ".msi", ".dmg", ".deb", ".rpm", ".app"],
                }
                _config_set(self.config, "categories", categories)

            self.categories = categories
        except Exception:
            self.logger.exception("Error loading config")
            messagebox.showerror("Error", "Error loading configuration. Using defaults.")
            self.categories = {}

    def _load_settings(self):
        """Load saved settings like selected folders and categories"""
        try:
            folders = _config_get(self.config, "selected_folders", [])
            for folder in folders:
                if Path(folder).exists() and folder not in self.selected_folders:
                    self.selected_folders.append(folder)
            self.update_selection_display()
            self.load_config()
        except Exception:
            self.logger.exception("Error loading settings")

    # -------------------------
    # App lifecycle
    # -------------------------
    def on_closing(self):
        try:
            # Stop components
            try:
                if self.organizer:
                    self.organizer.stop_organization()
            except Exception:
                pass

            try:
                if self.watcher and self.cloud_watch_running:
                    self.watcher.stop()
            except Exception:
                pass

            # Save geometry
            try:
                geometry = self.root.winfo_geometry()
                _config_set(self.config, "window_geometry", geometry)
            except Exception:
                pass

            # Close DB if available
            try:
                if self.db and hasattr(self.db, "close"):
                    self.db.close()
            except Exception:
                self.logger.exception("Error closing database")

            self.root.destroy()
        except Exception:
            self.logger.exception("Error during shutdown")
            try:
                self.root.destroy()
            except Exception:
                pass

    def run(self):
        try:
            self.log_to_console("File Organizer Pro started", "green")
            self._update_status("Ready to organize files")
            self.root.mainloop()
        except KeyboardInterrupt:
            self.on_closing()
        except Exception:
            self.logger.exception("Application died unexpectedly")
            messagebox.showerror("Fatal Error", "Application crashed. See logs for details.")
