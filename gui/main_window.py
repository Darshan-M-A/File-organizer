"""
Main GUI Window Module
Primary interface for File Organizer Pro - Updated with cleaner UI
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime
import json

from gui.themes import ThemeManager
from gui.dialogs import SettingsDialog, CustomRulesDialog, AboutDialog, DuplicatesDialog
from core.organizer import FileOrganizer
from core.scheduler import TaskScheduler
from core.watcher import FolderWatcher
from utils.hash_utils import DuplicateDetector

class FileOrganizerApp:
    """Main application class with updated GUI"""
    
    def __init__(self, config, database):
        self.config = config
        self.db = database
        self.logger = logging.getLogger(__name__)
        
        # Initialize core components
        self.organizer = FileOrganizer(config, database)
        self.scheduler = TaskScheduler(config, database, self.organizer)
        self.watcher = FolderWatcher(config, database, self.organizer)
        
        # Import new modules
        from modules.mail_reminder import MailReminderService
        from modules.scanner import FileScanner, SystemScanner
        from modules.malware_detector import MalwareDetector
        
        self.mail_service = MailReminderService(config)
        self.file_scanner = FileScanner(config)
        self.system_scanner = SystemScanner(config)
        self.malware_detector = MalwareDetector(config)
        
        self.theme_manager = ThemeManager()
        self.duplicate_detector = DuplicateDetector()
        
        # GUI state
        self.root:Any = None
        self.is_dark_mode = True
        self.selected_files = []
        self.selected_folders = []
        self.current_operation = None
        
        # Widget tracking for theme changes
        self.widgets = {
            'frames': [], 'labels': [], 'entries': [], 
            'buttons': [], 'listboxes': []
        }
        
        # GUI setup
        self._setup_gui()
        self._setup_callbacks()
        self._load_settings()
    
    def _setup_gui(self):
        """Setup the main GUI window"""
        self.root = tk.Tk()
        self.root.withdraw()  # Hide initially
        
        # Load theme preference
        theme = self.config.get("theme", "dark")
        self.is_dark_mode = (theme == "dark")
        self.theme_manager.set_theme(theme)
        
        # Setup logging
        logging.basicConfig(
            filename="organizer.log", 
            level=logging.INFO,
            format="%(asctime)s - %(levelname)s - %(message)s"
        )
        
        self.create_ui()
    
    def load_config(self):
        """Load configuration from file"""
        try:
            categories = self.config.get_categories()
            if not categories:
                # Fallback to default categories
                categories = {
                    "Images": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".webp"],
                    "Videos": [".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm"],
                    "Documents": [".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".xls", ".xlsx"],
                    "Audio": [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"],
                    "Archives": [".zip", ".rar", ".7z", ".tar", ".gz", ".bz2"],
                    "Executables": [".exe", ".msi", ".dmg", ".deb", ".rpm", ".app"]
                }
                # Save default categories
                for category, extensions in categories.items():
                    current_categories = self.config.get('categories', {})
                    current_categories[category] = extensions
                    self.config.set('categories', current_categories)
            
            self.categories = categories
        except Exception as e:
            self.logger.error(f"Error loading config: {e}")
            messagebox.showerror("Error", "Error loading configuration. Using defaults.")

    def log_to_console(self, message, color="white"):
        """Log message to console with color"""
        self.console_text.config(state='normal')
        self.console_text.insert(tk.END, message + "\n", color)
        self.console_text.see(tk.END)
        self.console_text.config(state='disabled')
        self.root.update_idletasks()

    def toggle_theme(self):
        """Toggle between light and dark theme"""
        self.is_dark_mode = not self.is_dark_mode
        
        if self.is_dark_mode:
            colors = {
                'bg': '#1a1a2e', 'fg': '#eee', 'accent': "#2d3748",
                'primary': "#0984e3", 'secondary': '#533483',
                'success': '#06d6a0', 'warning': '#ffd23f', 'error': '#f72585'
            }
            self.theme_btn.config(text="🌙 Dark")
            theme_name = "dark"
        else:
            colors = {
                'bg': '#f8f9fa', 'fg': '#212529', 'accent': '#e9ecef',
                'primary': '#0d6efd', 'secondary': '#6c757d',
                'success': "#28a745", 'warning': '#ffc107', 'error': '#dc3545'
            }
            self.theme_btn.config(text="☀️ Light")
            theme_name = "light"
        
        # Save theme preference
        self.config.set("theme", theme_name)
        
        # Apply colors to all widgets
        self.root.configure(bg=colors['bg'])
        
        for frame in self.widgets['frames']:
            frame.configure(bg=colors['bg'])
        for label in self.widgets['labels']:
            label.configure(bg=colors['bg'], fg=colors['fg'])
        for entry in self.widgets['entries']:
            entry.configure(bg=colors['accent'], fg=colors['fg'], insertbackground=colors['fg'])
        
        # Update console
        self.console_text.configure(bg=colors['accent'], fg=colors['fg'], insertbackground=colors['fg'])
        
        # Update listbox
        for listbox in self.widgets['listboxes']:
            listbox.configure(bg=colors['accent'], fg=colors['fg'], selectbackground=colors['primary'])
        
        # Update ttk styles
        self.style.configure("TButton", background=colors['primary'], foreground='white')
        self.style.configure("TLabel", background=colors['bg'], foreground=colors['fg'])
        self.style.configure("TProgressbar", background=colors['primary'])

    def browse_folders(self):
        """Browse and add folders"""
        folder = filedialog.askdirectory(title="Select Source Folder")
        if folder:
            if folder not in self.selected_folders:
                self.selected_folders.append(folder)
                self.update_selection_display()
                self.log_to_console(f"Added folder: {Path(folder).name}", "green")

    def browse_files(self):
        """Browse and add files"""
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
            added_count = 0
            for file in files:
                if file not in self.selected_files:
                    self.selected_files.append(file)
                    added_count += 1
            
            if added_count > 0:
                self.update_selection_display()
                self.log_to_console(f"Added {added_count} files", "green")

    def clear_selection(self):
        """Clear all selected files and folders"""
        count = len(self.selected_files) + len(self.selected_folders)
        self.selected_files.clear()
        self.selected_folders.clear()
        self.update_selection_display()
        if count > 0:
            self.log_to_console(f"Cleared {count} items from selection", "yellow")

    def remove_selected_item(self):
        """Remove selected item from list"""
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

    def update_selection_display(self):
        """Update the selection display listbox"""
        self.files_listbox.delete(0, tk.END)
        
        # Add folders first
        for folder in self.selected_folders:
            self.files_listbox.insert(tk.END, f"📁 {Path(folder).name}")
        
        # Add files
        for file in self.selected_files:
            self.files_listbox.insert(tk.END, f"📄 {Path(file).name}")
        
        # Update count
        total = len(self.selected_files) + len(self.selected_folders)
        self.selection_count_var.set(f"Selected: {total} items")
        
        # Save selection to config
        self.config.set('selected_folders', self.selected_folders)

    def browse_target(self):
        """Browse for target folder"""
        folder = filedialog.askdirectory(title="Select Target Folder")
        if folder:
            self.target_entry.delete(0, tk.END)
            self.target_entry.insert(0, folder)
            self.log_to_console(f"Target folder set: {Path(folder).name}", "blue")

    def preview_organization(self):
        """Preview organization without moving files"""
        if not self._validate_selection():
            return
        
        self.log_to_console("=== PREVIEW MODE ===", "yellow")
        self.log_to_console("No files will be moved during preview", "yellow")
        
        # Clear console for preview
        self.console_text.config(state='normal')
        self.console_text.delete("1.0", tk.END)
        self.console_text.config(state='disabled')
        
        # Start preview in thread
        self._start_organization_thread(preview_only=True)

    def organize_files_gui(self):
        """Organize files with GUI feedback"""
        if not self._validate_selection():
            return
        
        # Confirm action
        total_items = len(self.selected_files) + len(self.selected_folders)
        result = messagebox.askyesno(
            "Confirm Organization",
            f"This will organize {total_items} items. Continue?"
        )
        
        if not result:
            return
        
        self.log_to_console("=== STARTING ORGANIZATION ===", "green")
        
        # Clear console
        self.console_text.config(state='normal')
        self.console_text.delete("1.0", tk.END)
        self.console_text.config(state='disabled')
        
        # Start organization in thread
        self._start_organization_thread(preview_only=False)

    def _start_organization_thread(self, preview_only=False):
        """Start organization in background thread"""
        # Disable organize button
        for btn in self.widgets['buttons']:
            try:
                btn_text = btn.cget('text')
                if 'Organize' in btn_text:
                    btn.config(state='disabled')
            except:
                pass

        # Start thread
        self.current_operation = threading.Thread(
            target=self._run_organization,
            args=(preview_only,),
            daemon=True
        )
        self.current_operation.start()

    def _run_organization(self, preview_only=False):
        """Run organization process"""
        try:
            # Prepare paths
            all_paths = self.selected_folders + self.selected_files
            target = self.target_entry.get().strip()
            
            # Set up organizer callbacks
            self.organizer.set_progress_callback(self._update_progress)
            self.organizer.set_status_callback(self._update_status)
            
            if preview_only:
                # For preview, just analyze what would happen
                self._update_status("Analyzing files for preview...")
                session_id = self.db.start_session()
                
                try:
                    total_files = 0
                    for path_str in all_paths:
                        path = Path(path_str)
                        if path.is_file():
                            total_files += 1
                        elif path.is_dir():
                            total_files += sum(1 for f in path.rglob('*') if f.is_file())
                    
                    self.root.after(0, lambda: self.log_to_console(f"Would process {total_files} files", "blue"))
                    self.root.after(0, lambda: self._update_status("Preview complete"))
                    
                finally:
                    self.db.end_session(session_id)
            else:
                # Actual organization
                stats = self.organizer.organize_folders(all_paths,target)
                
                # Update UI in main thread
                self.root.after(0, self._organization_complete, stats)
            
        except Exception as e:
            self.logger.error(f"Organization error: {e}")
            self.root.after(0, self._organization_error, str(e))
        finally:
            # Re-enable buttons
            self.root.after(0, self._enable_organize_buttons)

    def _enable_organize_buttons(self):
        """Re-enable organize buttons"""
        for btn in self.widgets['buttons']:
            try:
                btn_text = btn.cget('text')
                if 'Organize' in btn_text:
                    btn.config(state='normal')
            except:
                pass

    def _organization_complete(self, stats):
        """Handle organization completion"""
        message = (f"Organization complete! "
                  f"Organized: {stats['organized_files']}, "
                  f"Skipped: {stats['skipped_files']}, "
                  f"Errors: {stats['errors']}")
        
        self._update_status(message)
        self.log_to_console(message, "green")
        self._update_progress("set_value", 100)
        
        messagebox.showinfo("Organization Complete", message)

    def _organization_error(self, error_message):
        """Handle organization error"""
        self._update_status(f"Organization failed: {error_message}")
        self.log_to_console(f"ERROR: {error_message}", "red")
        messagebox.showerror("Organization Error", f"An error occurred: {error_message}")

    def undo_organization(self):
        """Undo the last organization operation"""
        try:
            # Get the most recent session
            cursor = self.db.conn.cursor()
            cursor.execute(
                'SELECT session_id FROM sessions ORDER BY start_time DESC LIMIT 1'
            )
            session = cursor.fetchone()
            
            if not session:
                messagebox.showinfo("No Operations", "No operations to undo.")
                return
            
            session_id = session['session_id']
            
            # Confirm action
            result = messagebox.askyesno(
                "Confirm Undo",
                f"This will undo all file movements from the last session. Continue?"
            )
            
            if result:
                self.log_to_console("Starting undo operation...", "yellow")
                success = self.db.rollback_session(session_id)
                
                if success:
                    message = "Undo operation completed successfully"
                    self.log_to_console(message, "green")
                    self._update_status(message)
                    messagebox.showinfo("Undo Complete", message)
                else:
                    message = "Could not undo the operation"
                    self.log_to_console(message, "red")
                    messagebox.showwarning("Undo Failed", message)
                    
        except Exception as e:
            self.logger.error(f"Undo error: {e}")
            error_msg = f"Error during undo: {e}"
            self.log_to_console(error_msg, "red")
            messagebox.showerror("Undo Error", error_msg)

    def find_duplicates(self):
        """Find duplicate files"""
        if not self.selected_folders and not self.selected_files:
            messagebox.showwarning("No Selection", "Please select folders or files to scan for duplicates.")
            return
        
        self.log_to_console("Searching for duplicates...", "blue")
        self._update_status("Scanning for duplicates...")
        
        def scan_duplicates():
            try:
                # Collect all paths to scan
                paths_to_scan = []
                
                # Add folders
                for folder_str in self.selected_folders:
                    folder_path = Path(folder_str)
                    if folder_path.exists():
                        paths_to_scan.append(folder_path)
                
                # Add individual files by their parent directories
                file_dirs = set()
                for file_str in self.selected_files:
                    file_path = Path(file_str)
                    if file_path.exists():
                        file_dirs.add(file_path.parent)
                
                paths_to_scan.extend(file_dirs)
                
                if not paths_to_scan:
                    self.root.after(0, lambda: messagebox.showwarning("No Valid Paths", "No valid paths found to scan."))
                    return
                
                duplicates = self.duplicate_detector.find_duplicates_across_directories(paths_to_scan)
                self.root.after(0, self._show_duplicates_result, duplicates)
                
            except Exception as e:
                self.root.after(0, self._duplicates_error, str(e))
        
        threading.Thread(target=scan_duplicates, daemon=True).start()

    def _show_duplicates_result(self, duplicates):
        """Show duplicate files result"""
        if not duplicates:
            messagebox.showinfo("No Duplicates", "No duplicate files found.")
            self.log_to_console("Duplicate scan complete - no duplicates found", "green")
            self._update_status("No duplicates found")
            return
        
        # Show duplicates dialog
        dialog = DuplicatesDialog(self.root, duplicates, self.theme_manager)
        self.log_to_console(f"Found {len(duplicates)} groups of duplicate files", "yellow")
        self._update_status(f"Found {len(duplicates)} groups of duplicates")

    def _duplicates_error(self, error_message):
        """Handle duplicates scan error"""
        self._update_status(f"Duplicate scan failed: {error_message}")
        self.log_to_console(f"Duplicate scan error: {error_message}", "red")
        messagebox.showerror("Scan Error", f"Error scanning for duplicates: {error_message}")
    
    def scan_files(self):
        """Scan selected files/folders for detailed analysis"""
        if not self.selected_folders and not self.selected_files:
            messagebox.showwarning("No Selection", "Please select folders or files to scan.")
            return
        
        self.log_to_console("Starting file scan...", "blue")
        self._update_status("Scanning files...")
        
        def perform_scan():
            try:
                scan_results = []
                
                # Scan folders
                for folder_str in self.selected_folders:
                    folder_path = Path(folder_str)
                    if folder_path.exists():
                        result = self.file_scanner.scan_directory(folder_path)
                        scan_results.append(result)
                
                # For individual files, scan their parent directories
                scanned_dirs = set()
                for file_str in self.selected_files:
                    file_path = Path(file_str)
                    if file_path.exists():
                        parent_dir = file_path.parent
                        if str(parent_dir) not in scanned_dirs:
                            result = self.file_scanner.scan_directory(parent_dir, recursive=False)
                            scan_results.append(result)
                            scanned_dirs.add(str(parent_dir))
                
                self.root.after(0, self._show_scan_results, scan_results)
                
            except Exception as e:
                self.root.after(0, self._scan_error, str(e))
        
        threading.Thread(target=perform_scan, daemon=True).start()
    
    def malware_scan(self):
        """Scan selected files for malware"""
        if not self.selected_folders and not self.selected_files:
            messagebox.showwarning("No Selection", "Please select folders or files to scan for malware.")
            return
        
        self.log_to_console("Starting malware scan...", "blue")
        self._update_status("Scanning for malware...")
        
        def perform_malware_scan():
            try:
                scan_results = []
                
                # Scan folders
                for folder_str in self.selected_folders:
                    folder_path = Path(folder_str)
                    if folder_path.exists():
                        result = self.malware_detector.scan_directory(folder_path)
                        scan_results.append(result)
                
                # Scan individual files
                for file_str in self.selected_files:
                    file_path = Path(file_str)
                    if file_path.exists():
                        result = self.malware_detector.scan_file(file_path)
                        scan_results.append(result)
                
                self.root.after(0, self._show_malware_results, scan_results)
                
            except Exception as e:
                self.root.after(0, self._malware_scan_error, str(e))
        
        threading.Thread(target=perform_malware_scan, daemon=True).start()
    
    def setup_mail(self):
        """Setup email notifications"""
        from gui.dialogs import MailSetupDialog
        dialog = MailSetupDialog(self.root, self.config, self.theme_manager)
        if dialog.result:
            self.log_to_console("Email settings configured", "green")
            
    
    from tkinter import messagebox

    def _show_scan_results(self, scan_results):
        """Display a summary popup for one or more scan results."""

        # Handle both single and list cases
        if isinstance(scan_results, list):
            total_files = 0
            total_size = 0
            total_errors = 0
            total_duplicates = 0
            total_duration = 0.0

            for result in scan_results:
                stats = result.get("statistics", {})
                total_files += stats.get("total_files", 0)
                total_size += stats.get("total_size", 0)
                total_duplicates += len(stats.get("duplicate_groups", {}))
                total_errors += len(result.get("errors", []))
                total_duration += result.get("scan_duration", 0.0)

            # Format total size nicely
            total_size_formatted = self.file_scanner._format_size(total_size) \
                if hasattr(self, "file_scanner") else f"{total_size/1024:.1f} KB"

            msg_lines = [
                "Scan complete!",
                f"Directories scanned: {len(scan_results)}",
                f"Files scanned: {total_files}",
                f"Total size: {total_size_formatted}",
                f"Time taken: {total_duration:.2f} sec"
            ]
            if total_errors > 0:
                msg_lines.append(f"Errors: {total_errors}")
            if total_duplicates > 0:
                msg_lines.append(f"Duplicate groups: {total_duplicates}")

        else:
            # Single scan dictionary
            stats = scan_results.get("statistics", {})
            errors = scan_results.get("errors", [])
            total_files = stats.get("total_files", 0)
            total_size = stats.get("total_size_formatted", "0 KB")
            duplicate_groups = len(stats.get("duplicate_groups", {}))
            error_count = len(errors)
            duration = scan_results.get("scan_duration", 0.0)

            msg_lines = [
                "Scan complete!",
                f"Files scanned: {total_files}",
                f"Total size: {total_size}",
                f"Time taken: {duration:.2f} sec"
            ]
            if error_count > 0:
                msg_lines.append(f"Errors: {error_count}")
            if duplicate_groups > 0:
                msg_lines.append(f"Duplicate groups: {duplicate_groups}")

        # Show final popup
        message = "\n".join(msg_lines)
        messagebox.showinfo("Scan Complete", message)

    
    def _show_malware_results(self, scan_results):
        """Show malware scan results"""
        total_threats = 0
        malware_files = 0
        suspicious_files = 0

        for result in scan_results:
            if not isinstance(result, dict):
                continue

            threats = result.get("threats_found", 0)

            # ✅ Handle both list and integer values
            if isinstance(threats, list):
                total_threats += len(threats)
            else:
                try:
                    total_threats += int(threats)
                except Exception:
                    pass  # ignore weird values

            level = result.get("threat_level", "").lower()
            if level == "malware":
                malware_files += 1
            elif level == "suspicious":
                suspicious_files += 1

            # Optional: log each detected threat to console
            if isinstance(threats, list) and threats:
                for t in threats:
                    self.log_to_console(f"⚠️ Threat detected: {t}", "red")

        # ---- Summary dialog ----
        if total_threats > 0:
            message = (
                f"⚠️ Malware scan complete!\n\n"
                f"Threats found: {total_threats}\n"
                f"Malware files: {malware_files}\n"
                f"Suspicious files: {suspicious_files}\n\n"
                f"Check the console for details."
            )
            messagebox.showwarning("Threats Detected", message)
            self.log_to_console(f"MALWARE SCAN: {total_threats} threats detected!", "red")
        else:
            message = (
                "✅ Malware scan complete!\n\n"
                "No threats detected. All files appear clean."
            )
            messagebox.showinfo("Scan Clean", message)
            self.log_to_console("Malware scan complete - no threats detected", "green")

        self._update_status("Malware scan complete")

    def _scan_error(self, error_message):
        """Handle scan error"""
        self._update_status(f"Scan failed: {error_message}")
        self.log_to_console(f"Scan error: {error_message}", "red")
        messagebox.showerror("Scan Error", f"Error during scan: {error_message}")
    
    def _malware_scan_error(self, error_message):
        """Handle malware scan error"""
        self._update_status(f"Malware scan failed: {error_message}")
        self.log_to_console(f"Malware scan error: {error_message}", "red")
        messagebox.showerror("Malware Scan Error", f"Error during malware scan: {error_message}")
    
    def _format_size(self, size_bytes):
        """Format file size"""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} PB"

    def _validate_selection(self):
        """Validate current selection"""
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

    def _update_status(self, message, color="#0984e3"):
        """Update status display"""
        self.status_var.set(message)
        try:
            self.status_label.config(fg=color)
        except:
            pass

    def _update_progress(self, action, value):
        """Update progress bar"""
        if action == "set_max":
            self.progress_bar['maximum'] = value
        elif action == "set_value":
            self.progress_bar['value'] = value

    def show_help(self):
        """Show help dialog"""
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
• Empty file detection and handling
• Complete undo support with database logging
• Dark/Light theme toggle
• Detailed logging and progress tracking
• Find duplicates across selected files/folders

Tips:
• You can mix files and folders in your selection
• The app will scan folders recursively
• All operations are logged to 'organizer.log'
• Categories can be customized via Settings
• Use Preview mode to test before organizing
        """
        messagebox.showinfo("Help - File Organizer Pro", help_text)

    def show_settings(self):
        """Show settings dialog"""
        dialog = SettingsDialog(self.root, self.config, self.theme_manager)
        if dialog.result:
            self.load_config()  # Reload configuration
            self.log_to_console("Settings updated", "green")

    def show_about(self):
        """Show about dialog"""
        AboutDialog(self.root, self.theme_manager)

    def _setup_callbacks(self):
        """Setup callbacks for core components"""
        def progress_callback(percentage, message=""):
            self._update_progress("set_value", percentage)
            if message:
                self._update_status(message)
        
        self.organizer.set_progress_callback(progress_callback)
        self.organizer.set_status_callback(self._update_status)

    def _load_settings(self):
        """Load saved settings"""
        # Load selected folders
        folders = self.config.get('selected_folders', [])
        for folder in folders:
            if Path(folder).exists() and folder not in self.selected_folders:
                self.selected_folders.append(folder)
        
        self.update_selection_display()
        self.load_config()

    def create_ui(self):
        """Create the user interface"""
        self.root.deiconify()
        self.root.title("File Organizer Pro")
        self.root.geometry("900x700")
        self.root.resizable(True, True)
        self.root.minsize(800, 600)
        
        # Configure window close
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        self.style = ttk.Style()
        self.style.theme_use("clam")
        
        main_frame = tk.Frame(self.root, bg="#1a1a2e", padx=20, pady=15)
        main_frame.pack(fill=tk.BOTH, expand=True)
        self.widgets['frames'].append(main_frame)
        
        self._create_header(main_frame)
        self._create_source_section(main_frame)
        self._create_target_section(main_frame)
        self._create_features_section(main_frame)
        self._create_progress_section(main_frame)
        self._create_action_buttons(main_frame)
        self._create_console(main_frame)
        
        # Apply initial theme
        self.toggle_theme()

    def _create_header(self, parent):
        """Create header section"""
        header_frame = tk.Frame(parent, bg=parent['bg'])
        header_frame.pack(fill=tk.X, pady=(0, 20))
        self.widgets['frames'].append(header_frame)
        
        title_label = tk.Label(
            header_frame, 
            text="📁 File Organizer Pro", 
            font=("Segoe UI", 24, "bold"),
            bg=header_frame['bg'], 
            fg="#0984e3"
        )
        title_label.pack(side=tk.LEFT)
        self.widgets['labels'].append(title_label)
        
        controls_frame = tk.Frame(header_frame, bg=header_frame['bg'])
        controls_frame.pack(side=tk.RIGHT)
        self.widgets['frames'].append(controls_frame)
        
        # Menu buttons
        menu_buttons = [
            ("⚙️ Settings", self.show_settings, "#6c757d"),
            ("❓ Help", self.show_help, "#6c757d"),
            ("ℹ️ About", self.show_about, "#6c757d")
        ]
        
        for text, command, color in menu_buttons:
            btn = tk.Button(
                controls_frame,
                text=text,
                font=("Segoe UI", 10),
                bg=color,
                fg="white",
                command=command,
                cursor="hand2",
                relief="flat",
                padx=10
            )
            btn.pack(side=tk.LEFT, padx=(0, 5))
            self.widgets['buttons'].append(btn)
        
        self.theme_btn = tk.Button(
            controls_frame,
            text="🌙 Dark",
            font=("Segoe UI", 12),
            bg=controls_frame['bg'],
            fg="#a0a0a0",
            command=self.toggle_theme,
            cursor="hand2",
            relief="flat",
            bd=0
        )
        self.theme_btn.pack(side=tk.LEFT)

    def _create_source_section(self, parent):
        """Create source selection section"""
        source_frame = tk.LabelFrame(
            parent,
            text="📂 Source Selection",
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
            ("📁 Add Folders", self.browse_folders, "#0984e3"),
            ("📄 Add Files", self.browse_files, "#0d6efd"),
            ("🔍 Find Duplicates", self.find_duplicates, "#17a2b8"),
            ("🗑️ Clear All", self.clear_selection, "#6c757d"),
            ("❌ Remove Selected", self.remove_selected_item, "#dc3545")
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
                padx=12,
                pady=5,
                cursor="hand2"
            )
            btn.pack(side=tk.LEFT, padx=(0, 8))
            self.widgets['buttons'].append(btn)
        
        self.selection_count_var = tk.StringVar(value="Selected: 0 items")
        count_label = tk.Label(
            btn_frame,
            textvariable=self.selection_count_var,
            font=("Segoe UI", 11, "bold"),
            bg=btn_frame['bg'],
            fg="#28a745"
        )
        count_label.pack(side=tk.RIGHT)
        self.widgets['labels'].append(count_label)
        
        list_frame = tk.Frame(source_frame, bg=source_frame['bg'])
        list_frame.pack(fill=tk.BOTH, expand=True)
        self.widgets['frames'].append(list_frame)
        
        self.files_listbox = tk.Listbox(
            list_frame,
            font=("Consolas", 11),
            bg="#2d3748",
            fg="white",
            selectbackground="#4a5568",
            relief="flat",
            height=8
        )
        
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical")
        scrollbar.config(command=self.files_listbox.yview)
        self.files_listbox.config(yscrollcommand=scrollbar.set)
        
        self.files_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.widgets['listboxes'].append(self.files_listbox)

    def _create_target_section(self, parent):
        """Create target folder section"""
        target_frame = tk.LabelFrame(
            parent,
            text="🎯 Target Folder",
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
            font=("Segoe UI", 12),
            bg="#2d3748",
            fg="white",
            insertbackground="white",
            relief="flat"
        )
        self.target_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        self.widgets['entries'].append(self.target_entry)
        
        browse_btn = tk.Button(
            entry_frame,
            text="📁 Browse",
            command=self.browse_target,
            bg="#dc3545",
            fg="white",
            font=("Segoe UI", 11, "bold"),
            relief="flat",
            padx=20,
            cursor="hand2"
        )
        browse_btn.pack(side=tk.RIGHT)
        self.widgets['buttons'].append(browse_btn)

    def _create_features_section(self, parent):
        """Create advanced features section"""
        features_frame = tk.LabelFrame(
            parent,
            text="🔧 Advanced Features",
            font=("Segoe UI", 12, "bold"),
            bg=parent['bg'],
            fg="#28a745",
            padx=15,
            pady=10
        )
        features_frame.pack(fill=tk.X, pady=(0, 15))
        self.widgets['frames'].append(features_frame)

        features_buttons = [
            ("🔍 Scan Files", self.scan_files, "#17a2b8", "Analyze files and extract metadata"),
            ("🛡️ Malware Scan", self.malware_scan, "#dc3545", "Scan for suspicious files"),
            ("📧 Email Setup", self.setup_mail, "#28a745", "Configure email notifications")
        ]

        for text, command, color, tooltip in features_buttons:
            btn = tk.Button(
                features_frame,
                text=text,
                command=command,
                bg=color,
                fg="white",
                font=("Segoe UI", 10, "bold"),
                relief="flat",
                padx=15,
                pady=8,
                cursor="hand2"
            )
            btn.pack(side=tk.LEFT, padx=(0, 10))
            self.widgets['buttons'].append(btn)

    def _create_progress_section(self, parent):
        """Create progress section"""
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
        """Create action buttons section"""
        btn_frame = tk.Frame(parent, bg=parent['bg'])
        btn_frame.pack(fill=tk.X, pady=(0, 15))
        self.widgets['frames'].append(btn_frame)
        
        buttons = [
            ("👁️ Preview Organization", self.preview_organization, "#17a2b8"),
            ("🚀 Organize Files", self.organize_files_gui, "#28a745"),
            ("↶ Undo Last Operation", self.undo_organization, "#ffc107")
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
                pady=10,
                cursor="hand2"
            )
            btn.pack(side=tk.LEFT, padx=(0, 15), fill=tk.X, expand=True)
            self.widgets['buttons'].append(btn)

    def _create_console(self, parent):
        """Create console output section"""
        console_frame = tk.LabelFrame(
            parent,
            text="📋 Console Output",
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
        
        # Configure text tags for colors
        self.console_text.tag_config("green", foreground="#28a745")
        self.console_text.tag_config("red", foreground="#dc3545")
        self.console_text.tag_config("yellow", foreground="#ffc107")
        self.console_text.tag_config("blue", foreground="#007bff")
        self.console_text.tag_config("white", foreground="#ffffff")

    def on_closing(self):
        """Handle application closing"""
        try:
            # Stop any running operations
            if self.organizer:
                self.organizer.stop_organization()
            
            # Save window geometry
            geometry = self.root.winfo_geometry()
            self.config.set('window_geometry', geometry)
            
            # Close database
            if self.db:
                self.db.close()
            
            self.root.destroy()
            
        except Exception as e:
            self.logger.error(f"Error during shutdown: {e}")
            self.root.destroy()

    def run(self):
        """Start the application"""
        try:
            self.log_to_console("File Organizer Pro started", "green")
            self._update_status("Ready to organize files")
            self.root.mainloop()
        except KeyboardInterrupt:
            self.on_closing()