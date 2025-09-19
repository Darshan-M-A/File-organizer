"""
GUI Components Module
Reusable GUI components for File Organizer Pro
"""

import tkinter as tk
from tkinter import ttk
from typing import List, Optional, Dict, Any
import os
from pathlib import Path
from datetime import datetime

class FolderListWidget(tk.Frame):
    """Widget for displaying and managing selected folders"""
    
    def __init__(self, parent, theme_manager):
        super().__init__(parent)
        self.theme_manager = theme_manager
        self.folders = []
        self._setup_widget()
    
    def _setup_widget(self):
        """Setup the folder list widget"""
        theme = self.theme_manager.get_theme()
        self.configure(bg=theme['bg'])
        
        # Create treeview for folder list
        self.tree = ttk.Treeview(
            self, style="Modern.Treeview",
            columns=('path', 'files', 'size'),
            show='tree headings',
            height=10
        )
        
        # Configure columns
        self.tree.heading('#0', text='Folder', anchor='w')
        self.tree.heading('path', text='Path', anchor='w')
        self.tree.heading('files', text='Files', anchor='center')
        self.tree.heading('size', text='Size', anchor='center')
        
        self.tree.column('#0', width=200, minwidth=150)
        self.tree.column('path', width=300, minwidth=200)
        self.tree.column('files', width=80, minwidth=60)
        self.tree.column('size', width=100, minwidth=80)
        
        # Create scrollbar
        scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        # Pack widgets
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Enable drag and drop
        self._setup_drag_drop()
    
    def _setup_drag_drop(self):
        """Setup drag and drop functionality"""
        # Bind drop events
        self.tree.bind('<Button-1>', self._on_click)
        self.tree.bind('<B1-Motion>', self._on_drag)
        self.tree.bind('<ButtonRelease-1>', self._on_drop)
        
    
    def _on_click(self, event):
        """Handle mouse click"""
        pass
    
    def _on_drag(self, event):
        """Handle mouse drag"""
        pass
    
    def _on_drop(self, event):
        """Handle mouse drop"""
        pass
    
    def _on_file_drop(self, event):
        """Handle file drop event"""
        # Placeholder for drag and drop functionality
        # Would require tkdnd or similar library
        pass
    
    def add_folder(self, folder_path: str):
        """Add folder to the list"""
        if folder_path in self.folders:
            return False
        
        try:
            path = Path(folder_path)
            if not path.exists() or not path.is_dir():
                return False
            
            # Count files and calculate size
            file_count = sum(1 for f in path.rglob('*') if f.is_file())
            total_size = sum(f.stat().st_size for f in path.rglob('*') if f.is_file() and f.exists())
            
            # Format size
            size_str = self._format_size(total_size)
            
            # Add to tree
            item_id = self.tree.insert(
                '', 'end',
                text=path.name,
                values=(str(path), file_count, size_str),
                tags=('folder',)
            )
            
            self.folders.append(folder_path)
            return True
            
        except Exception as e:
            print(f"Error adding folder {folder_path}: {e}")
            return False
    
    def remove_selected(self) -> int:
        """Remove selected folders from list"""
        selection = self.tree.selection()
        removed_count = 0
        
        for item in selection:
            try:
                values = self.tree.item(item)['values']
                if values:
                    folder_path = values[0]
                    if folder_path in self.folders:
                        self.folders.remove(folder_path)
                        removed_count += 1
                
                self.tree.delete(item)
            except Exception as e:
                print(f"Error removing item: {e}")
        
        return removed_count
    
    def get_all_folders(self) -> List[str]:
        """Get all folder paths"""
        return self.folders.copy()
    
    def clear_all(self):
        """Clear all folders"""
        self.tree.delete(*self.tree.get_children())
        self.folders.clear()
    
    def _format_size(self, size_bytes: float) -> str:
        """Format file size in human readable format"""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} PB"

class LogPanel(tk.Frame):
    """Panel for displaying logs and status messages"""
    
    def __init__(self, parent, theme_manager):
        super().__init__(parent)
        self.theme_manager = theme_manager
        self.max_logs = 1000
        self._setup_widget()
    
    def _setup_widget(self):
        """Setup the log panel"""
        theme = self.theme_manager.get_theme()
        self.configure(bg=theme['bg'])
        
        # Create text widget with scrollbar
        self.text = tk.Text(
            self, wrap=tk.WORD, state=tk.DISABLED,
            bg=theme['input'], fg=theme['fg'],
            font=('Consolas', 9), height=15
        )
        
        scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.text.yview)
        self.text.configure(yscrollcommand=scrollbar.set)
        
        # Pack widgets
        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Configure text tags for different log levels
        self.text.tag_configure('info', foreground=theme['fg'])
        self.text.tag_configure('success', foreground=theme['success'])
        self.text.tag_configure('warning', foreground=theme['warning'])
        self.text.tag_configure('error', foreground=theme['error'])
    
    def add_log(self, message: str, level: str = 'info'):
        """Add log message"""
        self.text.configure(state=tk.NORMAL)
        
        # Add timestamp if not present
        if not message.startswith('['):
            timestamp = datetime.now().strftime("[%H:%M:%S]")
            message = f"{timestamp} {message}"
        
        # Insert message with appropriate tag
        self.text.insert(tk.END, message + '\n', level)
        
        # Limit number of log entries
        lines = int(self.text.index('end-1c').split('.')[0])
        if lines > self.max_logs:
            self.text.delete('1.0', '2.0')
        
        # Auto-scroll to bottom
        self.text.see(tk.END)
        self.text.configure(state=tk.DISABLED)
        
        # Update display
        self.text.update_idletasks()
    
    def clear_logs(self):
        """Clear all log messages"""
        self.text.configure(state=tk.NORMAL)
        self.text.delete('1.0', tk.END)
        self.text.configure(state=tk.DISABLED)
    
    def export_logs(self) -> str:
        """Export current logs as string"""
        return self.text.get('1.0', tk.END)

class ProgressPanel(tk.Frame):
    """Panel for displaying progress information"""
    
    def __init__(self, parent, theme_manager):
        super().__init__(parent)
        self.theme_manager = theme_manager
        self._setup_widget()
    
    def _setup_widget(self):
        """Setup the progress panel"""
        theme = self.theme_manager.get_theme()
        self.configure(bg=theme['bg'])
        
        # Progress section
        progress_frame = tk.Frame(self, bg=theme['bg'])
        progress_frame.pack(fill=tk.X, padx=20, pady=20)
        
        # Progress label
        self.progress_label = tk.Label(
            progress_frame, text="Ready to organize",
            bg=theme['bg'], fg=theme['fg'],
            font=('Segoe UI', 12, 'bold')
        )
        self.progress_label.pack(anchor=tk.W, pady=(0, 10))
        
        # Progress bar
        self.progress_var = tk.IntVar()
        self.progress_bar = ttk.Progressbar(
            progress_frame, variable=self.progress_var,
            maximum=100, length=400,
            style="Modern.Horizontal.TProgressbar"
        )
        self.progress_bar.pack(fill=tk.X, pady=(0, 10))
        
        # Progress percentage
        self.percentage_label = tk.Label(
            progress_frame, text="0%",
            bg=theme['bg'], fg=theme['secondary'],
            font=('Segoe UI', 10)
        )
        self.percentage_label.pack(anchor=tk.W)
        
        # Statistics section
        stats_frame = tk.Frame(self, bg=theme['panel'], relief='solid', bd=1)
        stats_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 20))
        
        stats_title = tk.Label(
            stats_frame, text="📊 Current Operation Statistics",
            bg=theme['panel'], fg=theme['fg'],
            font=('Segoe UI', 11, 'bold')
        )
        stats_title.pack(anchor=tk.W, padx=10, pady=10)
        
        # Create statistics labels
        self.stats_labels = {}
        stats_info = [
            ('files_processed', 'Files Processed', '0'),
            ('files_organized', 'Files Organized', '0'),
            ('files_skipped', 'Files Skipped', '0'),
            ('errors', 'Errors', '0'),
            ('current_file', 'Current File', 'None'),
            ('elapsed_time', 'Elapsed Time', '00:00:00')
        ]
        
        for key, label, default in stats_info:
            frame = tk.Frame(stats_frame, bg=theme['panel'])
            frame.pack(fill=tk.X, padx=10, pady=2)
            
            tk.Label(
                frame, text=f"{label}:",
                bg=theme['panel'], fg=theme['fg'],
                font=('Segoe UI', 9), width=15, anchor='w'
            ).pack(side=tk.LEFT)
            
            value_label = tk.Label(
                frame, text=default,
                bg=theme['panel'], fg=theme['accent'],
                font=('Segoe UI', 9, 'bold'), anchor='w'
            )
            value_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
            
            self.stats_labels[key] = value_label
        
        # Start time tracking
        self.start_time = None
        self._update_elapsed_time()
    
    def set_progress(self, percentage: int, message: str = ""):
        """Set progress percentage and message"""
        self.progress_var.set(percentage)
        self.percentage_label.configure(text=f"{percentage}%")
        
        if message:
            self.progress_label.configure(text=message)
        
        # Start timing on first progress update
        if percentage > 0 and self.start_time is None:
            self.start_time = datetime.now()
    
    def update_statistics(self, stats: Dict[str, Any]):
        """Update statistics display"""
        for key, value in stats.items():
            if key in self.stats_labels:
                self.stats_labels[key].configure(text=str(value))
    
    def _update_elapsed_time(self):
        """Update elapsed time display"""
        if self.start_time:
            elapsed = datetime.now() - self.start_time
            hours, remainder = divmod(elapsed.total_seconds(), 3600)
            minutes, seconds = divmod(remainder, 60)
            time_str = f"{int(hours):02d}:{int(minutes):02d}:{int(seconds):02d}"
            self.stats_labels['elapsed_time'].configure(text=time_str)
        
        # Schedule next update
        self.after(1000, self._update_elapsed_time)
    
    def reset(self):
        """Reset progress panel"""
        self.progress_var.set(0)
        self.percentage_label.configure(text="0%")
        self.progress_label.configure(text="Ready to organize")
        self.start_time = None
        
        # Reset statistics
        self.stats_labels['files_processed'].configure(text='0')
        self.stats_labels['files_organized'].configure(text='0')
        self.stats_labels['files_skipped'].configure(text='0')
        self.stats_labels['errors'].configure(text='0')
        self.stats_labels['current_file'].configure(text='None')
        self.stats_labels['elapsed_time'].configure(text='00:00:00')
