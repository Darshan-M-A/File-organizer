"""
Dialog Windows Module
Various dialog windows for File Organizer Pro
"""

import tkinter as tk
from tkinter import ttk, messagebox, colorchooser, filedialog
from typing import Dict, List, Any, Optional
import json
from pathlib import Path
from datetime import datetime, time

class SettingsDialog:
    """Settings configuration dialog"""
    
    def __init__(self, parent, config, theme_manager):
        self.parent = parent
        self.config = config
        self.theme_manager = theme_manager
        self.result = False
        self.dialog : Any = None
        self._create_dialog()
    
    def _create_dialog(self):
        """Create the settings dialog"""
        self.dialog = tk.Toplevel(self.parent)
        self.dialog.title("Settings - File Organizer Pro")
        self.dialog.geometry("600x500")
        self.dialog.resizable(True, True)
        self.dialog.transient(self.parent)
        self.dialog.grab_set()
        
        # Apply theme
        theme = self.theme_manager.get_theme()
        self.dialog.configure(bg=theme['bg'])
        
        # Create notebook for different settings categories
        notebook = ttk.Notebook(self.dialog, style="Modern.TNotebook")
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Create tabs
        self._create_general_tab(notebook)
        self._create_organization_tab(notebook)
        self._create_scheduling_tab(notebook)
        self._create_advanced_tab(notebook)
        
        # Buttons frame
        button_frame = tk.Frame(self.dialog, bg=theme['bg'])
        button_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
        
        ttk.Button(
            button_frame, text="Cancel",
            command=self._cancel, style="Secondary.TButton"
        ).pack(side=tk.RIGHT, padx=(5, 0))
        
        ttk.Button(
            button_frame, text="Apply",
            command=self._apply, style="Action.TButton"
        ).pack(side=tk.RIGHT)
        
        # Center dialog
        self.dialog.update_idletasks()
        x = (self.dialog.winfo_screenwidth() // 2) - (self.dialog.winfo_width() // 2)
        y = (self.dialog.winfo_screenheight() // 2) - (self.dialog.winfo_height() // 2)
        self.dialog.geometry(f"+{x}+{y}")
        
        self.dialog.wait_window()
    
    def _create_general_tab(self, notebook):
        """Create general settings tab"""
        frame = tk.Frame(notebook, bg=self.theme_manager.get_theme()['bg'])
        notebook.add(frame, text="General")
        
        # Theme selection
        theme_frame = tk.LabelFrame(frame, text="Appearance", bg=frame['bg'], fg=self.theme_manager.get_theme()['fg'])
        theme_frame.pack(fill=tk.X, padx=10, pady=5)
        
        tk.Label(theme_frame, text="Theme:", bg=frame['bg'], fg=self.theme_manager.get_theme()['fg']).pack(anchor=tk.W, padx=5, pady=5)
        
        self.theme_var = tk.StringVar(value=self.config.get('theme', 'light'))
        theme_combo = ttk.Combobox(theme_frame, textvariable=self.theme_var, values=['light', 'dark'], state='readonly')
        theme_combo.pack(fill=tk.X, padx=5, pady=5)
        
        # Log level
        log_frame = tk.LabelFrame(frame, text="Logging", bg=frame['bg'], fg=self.theme_manager.get_theme()['fg'])
        log_frame.pack(fill=tk.X, padx=10, pady=5)
        
        tk.Label(log_frame, text="Log Level:", bg=frame['bg'], fg=self.theme_manager.get_theme()['fg']).pack(anchor=tk.W, padx=5, pady=5)
        
        self.log_level_var = tk.StringVar(value=self.config.get('log_level', 'INFO'))
        log_combo = ttk.Combobox(log_frame, textvariable=self.log_level_var, 
                                values=['DEBUG', 'INFO', 'WARNING', 'ERROR'], state='readonly')
        log_combo.pack(fill=tk.X, padx=5, pady=5)
    
    def _create_organization_tab(self, notebook):
        """Create organization settings tab"""
        frame = tk.Frame(notebook, bg=self.theme_manager.get_theme()['bg'])
        notebook.add(frame, text="Organization")
        
        # Conflict resolution
        conflict_frame = tk.LabelFrame(frame, text="Conflict Resolution", bg=frame['bg'], fg=self.theme_manager.get_theme()['fg'])
        conflict_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.conflict_var = tk.StringVar(value=self.config.get('conflict_resolution', 'rename'))
        
        for option, desc in [
            ('skip', 'Skip files that already exist'),
            ('rename', 'Rename files with timestamp'),
            ('overwrite', 'Overwrite existing files')
        ]:
            rb = ttk.Radiobutton(conflict_frame, text=f"{option.title()}: {desc}", 
                                variable=self.conflict_var, value=option)
            rb.pack(anchor=tk.W, padx=5, pady=2)
        
        # Organization options
        options_frame = tk.LabelFrame(frame, text="Organization Options", bg=frame['bg'], fg=self.theme_manager.get_theme()['fg'])
        options_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.organize_subdirs_var = tk.BooleanVar(value=self.config.get('organize_subdirs', False))
        ttk.Checkbutton(options_frame, text="Include subdirectories",
                       variable=self.organize_subdirs_var).pack(anchor=tk.W, padx=5, pady=2)
        
        self.backup_enabled_var = tk.BooleanVar(value=self.config.get('backup_enabled', True))
        ttk.Checkbutton(options_frame, text="Create backup before organizing",
                       variable=self.backup_enabled_var).pack(anchor=tk.W, padx=5, pady=2)
    
    def _create_scheduling_tab(self, notebook):
        """Create scheduling settings tab"""
        frame = tk.Frame(notebook, bg=self.theme_manager.get_theme()['bg'])
        notebook.add(frame, text="Scheduling")
        
        # Auto-organize settings
        auto_frame = tk.LabelFrame(frame, text="Automatic Organization", bg=frame['bg'], fg=self.theme_manager.get_theme()['fg'])
        auto_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.auto_organize_var = tk.BooleanVar(value=self.config.get('auto_organize', False))
        ttk.Checkbutton(auto_frame, text="Enable scheduled organization",
                       variable=self.auto_organize_var, command=self._toggle_schedule_options).pack(anchor=tk.W, padx=5, pady=5)
        
        # Schedule options frame
        self.schedule_frame = tk.Frame(auto_frame, bg=frame['bg'])
        self.schedule_frame.pack(fill=tk.X, padx=20, pady=5)
        
        # Frequency
        tk.Label(self.schedule_frame, text="Frequency:", bg=frame['bg'], fg=self.theme_manager.get_theme()['fg']).pack(anchor=tk.W, pady=2)
        self.frequency_var = tk.StringVar(value=self.config.get('schedule_frequency', 'daily'))
        freq_combo = ttk.Combobox(self.schedule_frame, textvariable=self.frequency_var,
                                 values=['hourly', 'daily', 'weekly'], state='readonly')
        freq_combo.pack(fill=tk.X, pady=2)
        
        # Time
        tk.Label(self.schedule_frame, text="Time (HH:MM):", bg=frame['bg'], fg=self.theme_manager.get_theme()['fg']).pack(anchor=tk.W, pady=(10, 2))
        self.time_var = tk.StringVar(value=self.config.get('schedule_time', '09:00'))
        time_entry = ttk.Entry(self.schedule_frame, textvariable=self.time_var)
        time_entry.pack(fill=tk.X, pady=2)
        
        # Watch mode
        watch_frame = tk.LabelFrame(frame, text="Real-time Monitoring", bg=frame['bg'], fg=self.theme_manager.get_theme()['fg'])
        watch_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.watch_mode_var = tk.BooleanVar(value=self.config.get('watch_mode', False))
        ttk.Checkbutton(watch_frame, text="Monitor folders for changes",
                       variable=self.watch_mode_var).pack(anchor=tk.W, padx=5, pady=5)
        
        self._toggle_schedule_options()
    
    def _create_advanced_tab(self, notebook):
        """Create advanced settings tab"""
        frame = tk.Frame(notebook, bg=self.theme_manager.get_theme()['bg'])
        notebook.add(frame, text="Advanced")
        
        # Cloud integration
        cloud_frame = tk.LabelFrame(frame, text="Cloud Integration", bg=frame['bg'], fg=self.theme_manager.get_theme()['fg'])
        cloud_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.cloud_enabled_var = tk.BooleanVar(value=self.config.get('cloud_config', {}).get('enabled', False))
        ttk.Checkbutton(cloud_frame, text="Enable cloud integration",
                       variable=self.cloud_enabled_var).pack(anchor=tk.W, padx=5, pady=5)
        
        # Cloud provider selection
        tk.Label(cloud_frame, text="Provider:", bg=frame['bg'], fg=self.theme_manager.get_theme()['fg']).pack(anchor=tk.W, padx=5)
        self.cloud_provider_var = tk.StringVar(value=self.config.get('cloud_config', {}).get('provider', ''))
        provider_combo = ttk.Combobox(cloud_frame, textvariable=self.cloud_provider_var,
                                    values=['Google Drive', 'OneDrive', 'Dropbox', 'AWS S3'], state='readonly')
        provider_combo.pack(fill=tk.X, padx=5, pady=5)
        
        # Performance settings
        perf_frame = tk.LabelFrame(frame, text="Performance", bg=frame['bg'], fg=self.theme_manager.get_theme()['fg'])
        perf_frame.pack(fill=tk.X, padx=10, pady=5)
        
        tk.Label(perf_frame, text="Max concurrent operations:", bg=frame['bg'], fg=self.theme_manager.get_theme()['fg']).pack(anchor=tk.W, padx=5, pady=2)
        self.max_workers_var = tk.IntVar(value=self.config.get('max_workers', 4))
        workers_spinbox = ttk.Spinbox(perf_frame, from_=1, to=16, textvariable=self.max_workers_var)
        workers_spinbox.pack(fill=tk.X, padx=5, pady=2)
    
    def _toggle_schedule_options(self):
        """Toggle schedule options based on auto-organize setting"""
        state = tk.NORMAL if self.auto_organize_var.get() else tk.DISABLED
        for child in self.schedule_frame.winfo_children():
            if hasattr(child, 'configure'):
                try:
                    if isinstance(child, (ttk.Combobox, ttk.Entry, ttk.Checkbutton, ttk.Button, tk.Entry)):
                        child.configure(state=state)
                except:
                    pass
    
    def _apply(self):
        """Apply settings"""
        try:
            # Save all settings
            self.config.set('theme', self.theme_var.get())
            self.config.set('log_level', self.log_level_var.get())
            self.config.set('conflict_resolution', self.conflict_var.get())
            self.config.set('organize_subdirs', self.organize_subdirs_var.get())
            self.config.set('backup_enabled', self.backup_enabled_var.get())
            self.config.set('auto_organize', self.auto_organize_var.get())
            self.config.set('schedule_frequency', self.frequency_var.get())
            self.config.set('schedule_time', self.time_var.get())
            self.config.set('watch_mode', self.watch_mode_var.get())
            self.config.set('max_workers', self.max_workers_var.get())
            
            # Cloud config
            cloud_config = {
                'enabled': self.cloud_enabled_var.get(),
                'provider': self.cloud_provider_var.get(),
                'credentials': self.config.get('cloud_config', {}).get('credentials', {})
            }
            self.config.set('cloud_config', cloud_config)
            
            self.result = True
            self.dialog.destroy()
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save settings: {e}")
    
    def _cancel(self):
        """Cancel dialog"""
        self.dialog.destroy()

class CustomRulesDialog:
    """Dialog for managing custom organization rules"""
    
    def __init__(self, parent, config, theme_manager):
        self.parent = parent
        self.config = config
        self.theme_manager = theme_manager
        self.result = False
        custom_rules = config.get('custom_rules', [])
        self.rules = custom_rules.copy() if custom_rules else []
        self._create_dialog()
    
    def _create_dialog(self):
        """Create the custom rules dialog"""
        self.dialog = tk.Toplevel(self.parent)
        self.dialog.title("Custom Organization Rules")
        self.dialog.geometry("700x600")
        self.dialog.resizable(True, True)
        self.dialog.transient(self.parent)
        self.dialog.grab_set()
        
        theme = self.theme_manager.get_theme()
        self.dialog.configure(bg=theme['bg'])
        
        # Main frame
        main_frame = tk.Frame(self.dialog, bg=theme['bg'])
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Rules list
        list_frame = tk.LabelFrame(main_frame, text="Custom Rules", bg=theme['bg'], fg=theme['fg'])
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Treeview for rules
        self.rules_tree = ttk.Treeview(
            list_frame, style="Modern.Treeview",
            columns=('type', 'pattern', 'category'),
            show='headings', height=12
        )
        
        self.rules_tree.heading('type', text='Type', anchor='w')
        self.rules_tree.heading('pattern', text='Pattern', anchor='w')
        self.rules_tree.heading('category', text='Category', anchor='w')
        
        self.rules_tree.column('type', width=100)
        self.rules_tree.column('pattern', width=200)
        self.rules_tree.column('category', width=150)
        
        # Scrollbar for rules tree
        rules_scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.rules_tree.yview)
        self.rules_tree.configure(yscrollcommand=rules_scrollbar.set)
        
        self.rules_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        rules_scrollbar.pack(side=tk.RIGHT, fill=tk.Y, pady=5)
        
        # Rule buttons
        rule_buttons_frame = tk.Frame(main_frame, bg=theme['bg'])
        rule_buttons_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Button(rule_buttons_frame, text="Add Rule", command=self._add_rule, style="Action.TButton").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(rule_buttons_frame, text="Edit Rule", command=self._edit_rule, style="Secondary.TButton").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(rule_buttons_frame, text="Delete Rule", command=self._delete_rule, style="Error.TButton").pack(side=tk.LEFT, padx=(0, 5))
        
        # Dialog buttons
        button_frame = tk.Frame(main_frame, bg=theme['bg'])
        button_frame.pack(fill=tk.X)
        
        ttk.Button(button_frame, text="Cancel", command=self._cancel, style="Secondary.TButton").pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(button_frame, text="Save", command=self._save, style="Action.TButton").pack(side=tk.RIGHT)
        
        # Load existing rules
        self._refresh_rules_list()
        
        # Center dialog
        self.dialog.update_idletasks()
        x = (self.dialog.winfo_screenwidth() // 2) - (self.dialog.winfo_width() // 2)
        y = (self.dialog.winfo_screenheight() // 2) - (self.dialog.winfo_height() // 2)
        self.dialog.geometry(f"+{x}+{y}")
        
        self.dialog.wait_window()
    
    def _refresh_rules_list(self):
        """Refresh the rules list display"""
        # Clear existing items
        for item in self.rules_tree.get_children():
            self.rules_tree.delete(item)
        
        # Add rules
        for rule in self.rules:
            self.rules_tree.insert('', 'end', values=(
                rule.get('type', ''),
                rule.get('pattern', ''),
                rule.get('category', '')
            ))
    
    def _add_rule(self):
        """Add new custom rule"""
        rule = self._show_rule_dialog()
        if rule:
            self.rules.append(rule)
            self._refresh_rules_list()
    
    def _edit_rule(self):
        """Edit selected rule"""
        selection = self.rules_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a rule to edit.")
            return
        
        index = self.rules_tree.index(selection[0])
        rule = self._show_rule_dialog(self.rules[index])
        if rule:
            self.rules[index] = rule
            self._refresh_rules_list()
    
    def _delete_rule(self):
        """Delete selected rule"""
        selection = self.rules_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a rule to delete.")
            return
        
        if messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this rule?"):
            index = self.rules_tree.index(selection[0])
            self.rules.pop(index)
            self._refresh_rules_list()
    
    def _show_rule_dialog(self, existing_rule=None):
        """Show rule creation/editing dialog"""
        dialog = RuleEditDialog(self.dialog, self.theme_manager, existing_rule)
        return dialog.result
    
    def _save(self):
        """Save custom rules"""
        self.config.set('custom_rules', self.rules)
        self.result = True
        self.dialog.destroy()
    
    def _cancel(self):
        """Cancel dialog"""
        self.dialog.destroy()

class RuleEditDialog:
    """Dialog for editing individual rules"""
    
    def __init__(self, parent, theme_manager, existing_rule=None):
        self.parent = parent
        self.theme_manager = theme_manager
        self.result = None
        self.existing_rule = existing_rule or {}
        self._create_dialog()
    
    def _create_dialog(self):
        """Create rule edit dialog"""
        self.dialog = tk.Toplevel(self.parent)
        self.dialog.title("Edit Rule" if self.existing_rule else "Add Rule")
        self.dialog.geometry("400x300")
        self.dialog.resizable(False, False)
        self.dialog.transient(self.parent)
        self.dialog.grab_set()
        
        theme = self.theme_manager.get_theme()
        self.dialog.configure(bg=theme['bg'])
        
        # Main frame
        main_frame = tk.Frame(self.dialog, bg=theme['bg'])
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Rule type
        tk.Label(main_frame, text="Rule Type:", bg=theme['bg'], fg=theme['fg']).pack(anchor=tk.W, pady=(0, 5))
        self.type_var = tk.StringVar(value=self.existing_rule.get('type', 'extension'))
        type_combo = ttk.Combobox(main_frame, textvariable=self.type_var,
                                 values=['extension', 'regex', 'date'], state='readonly')
        type_combo.pack(fill=tk.X, pady=(0, 10))
        type_combo.bind('<<ComboboxSelected>>', self._on_type_change)
        
        # Pattern
        tk.Label(main_frame, text="Pattern:", bg=theme['bg'], fg=theme['fg']).pack(anchor=tk.W, pady=(0, 5))
        self.pattern_var = tk.StringVar(value=self.existing_rule.get('pattern', ''))
        self.pattern_entry = ttk.Entry(main_frame, textvariable=self.pattern_var)
        self.pattern_entry.pack(fill=tk.X, pady=(0, 10))
        
        # Pattern help
        self.help_label = tk.Label(main_frame, text="", bg=theme['bg'], fg=theme['secondary'], 
                                  font=('Segoe UI', 8), wraplength=350, justify=tk.LEFT)
        self.help_label.pack(anchor=tk.W, pady=(0, 10))
        
        # Category
        tk.Label(main_frame, text="Category:", bg=theme['bg'], fg=theme['fg']).pack(anchor=tk.W, pady=(0, 5))
        self.category_var = tk.StringVar(value=self.existing_rule.get('category', ''))
        category_entry = ttk.Entry(main_frame, textvariable=self.category_var)
        category_entry.pack(fill=tk.X, pady=(0, 20))
        
        # Buttons
        button_frame = tk.Frame(main_frame, bg=theme['bg'])
        button_frame.pack(fill=tk.X)
        
        ttk.Button(button_frame, text="Cancel", command=self._cancel, style="Secondary.TButton").pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(button_frame, text="Save", command=self._save, style="Action.TButton").pack(side=tk.RIGHT)
        
        # Update help text
        self._on_type_change()
        
        # Center dialog
        self.dialog.update_idletasks()
        x = (self.parent.winfo_x() + self.parent.winfo_width() // 2) - (self.dialog.winfo_width() // 2)
        y = (self.parent.winfo_y() + self.parent.winfo_height() // 2) - (self.dialog.winfo_height() // 2)
        self.dialog.geometry(f"+{x}+{y}")
        
        self.dialog.wait_window()
    
    def _on_type_change(self, event=None):
        """Update help text based on rule type"""
        rule_type = self.type_var.get()
        help_texts = {
            'extension': 'Enter file extensions separated by commas (e.g., .txt,.doc,.pdf)',
            'regex': 'Enter a regular expression pattern to match filenames',
            'date': 'Enter date in ISO format (YYYY-MM-DD) to match files modified after this date'
        }
        self.help_label.configure(text=help_texts.get(rule_type, ''))
    
    def _save(self):
        """Save the rule"""
        if not all([self.type_var.get(), self.pattern_var.get(), self.category_var.get()]):
            messagebox.showwarning("Incomplete", "Please fill in all fields.")
            return
        
        self.result = {
            'type': self.type_var.get(),
            'pattern': self.pattern_var.get(),
            'category': self.category_var.get()
        }
        self.dialog.destroy()
    
    def _cancel(self):
        """Cancel dialog"""
        self.dialog.destroy()

class DuplicatesDialog:
    """Dialog for viewing and managing duplicate files"""
    
    def __init__(self, parent, duplicates, theme_manager):
        self.parent = parent
        self.duplicates = duplicates
        self.theme_manager = theme_manager
        self._create_dialog()
    
    def _create_dialog(self):
        """Create duplicates dialog"""
        self.dialog = tk.Toplevel(self.parent)
        self.dialog.title(f"Duplicate Files Found - {len(self.duplicates)} groups")
        self.dialog.geometry("800x600")
        self.dialog.resizable(True, True)
        self.dialog.transient(self.parent)
        self.dialog.grab_set()
        
        theme = self.theme_manager.get_theme()
        self.dialog.configure(bg=theme['bg'])
        
        # Main frame
        main_frame = tk.Frame(self.dialog, bg=theme['bg'])
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Info label
        total_duplicates = sum(len(files) for files in self.duplicates.values())
        info_label = tk.Label(
            main_frame, 
            text=f"Found {len(self.duplicates)} groups of duplicate files ({total_duplicates} total files)",
            bg=theme['bg'], fg=theme['fg'], font=('Segoe UI', 11, 'bold')
        )
        info_label.pack(anchor=tk.W, pady=(0, 10))
        
        # Treeview for duplicates
        self.dup_tree = ttk.Treeview(
            main_frame, style="Modern.Treeview",
            columns=('size', 'path'),
            show='tree headings'
        )
        
        self.dup_tree.heading('#0', text='File Name', anchor='w')
        self.dup_tree.heading('size', text='Size', anchor='center')
        self.dup_tree.heading('path', text='Path', anchor='w')
        
        self.dup_tree.column('#0', width=200)
        self.dup_tree.column('size', width=100)
        self.dup_tree.column('path', width=400)
        
        # Scrollbars
        dup_v_scrollbar = ttk.Scrollbar(main_frame, orient=tk.VERTICAL, command=self.dup_tree.yview)
        dup_h_scrollbar = ttk.Scrollbar(main_frame, orient=tk.HORIZONTAL, command=self.dup_tree.xview)
        self.dup_tree.configure(yscrollcommand=dup_v_scrollbar.set, xscrollcommand=dup_h_scrollbar.set)
        
        # Pack treeview and scrollbars
        self.dup_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        dup_v_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        dup_h_scrollbar.pack(side=tk.BOTTOM, fill=tk.X)
        
        # Buttons frame
        button_frame = tk.Frame(main_frame, bg=theme['bg'])
        button_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Button(button_frame, text="Delete Selected", command=self._delete_selected, style="Error.TButton").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(button_frame, text="Open Location", command=self._open_location, style="Secondary.TButton").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(button_frame, text="Close", command=self.dialog.destroy, style="Secondary.TButton").pack(side=tk.RIGHT)
        
        # Populate tree
        self._populate_tree()
        
        # Center dialog
        self.dialog.update_idletasks()
        x = (self.dialog.winfo_screenwidth() // 2) - (self.dialog.winfo_width() // 2)
        y = (self.dialog.winfo_screenheight() // 2) - (self.dialog.winfo_height() // 2)
        self.dialog.geometry(f"+{x}+{y}")
    
    def _populate_tree(self):
        """Populate the duplicates tree"""
        group_num = 1
        for hash_val, files in self.duplicates.items():
            # Create group node
            group_item = self.dup_tree.insert('', 'end', text=f"Duplicate Group {group_num}", values=('', ''))
            
            for file_path in files:
                try:
                    path = Path(file_path)
                    if path.exists():
                        size = path.stat().st_size
                        size_str = self._format_size(size)
                        
                        # Add file to group
                        self.dup_tree.insert(group_item, 'end', text=path.name, 
                                           values=(size_str, str(path.parent)))
                except Exception as e:
                    # Add with error info
                    self.dup_tree.insert(group_item, 'end', text=file_path, 
                                       values=('Error', f'Could not access: {e}'))
            
            group_num += 1
        
        # Expand first group
        if self.dup_tree.get_children():
            self.dup_tree.item(self.dup_tree.get_children()[0], open=True)
    
    def _format_size(self, size_bytes):
        """Format file size"""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} PB"
    
    def _delete_selected(self):
        """Delete selected duplicate files"""
        selection = self.dup_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select files to delete.")
            return
        
        files_to_delete = []
        for item in selection:
            # Skip group headers
            if self.dup_tree.parent(item):  # This is a file, not a group
                values = self.dup_tree.item(item)['values']
                if len(values) >= 2 and values[1] != 'Could not access':
                    file_path = Path(values[1]) / self.dup_tree.item(item)['text']
                    files_to_delete.append(str(file_path))
        
        if not files_to_delete:
            messagebox.showinfo("No Files", "No valid files selected for deletion.")
            return
        
        if messagebox.askyesno("Confirm Delete", 
                              f"Are you sure you want to delete {len(files_to_delete)} file(s)?\n\n"
                              "This action cannot be undone."):
            deleted_count = 0
            for file_path in files_to_delete:
                try:
                    Path(file_path).unlink()
                    deleted_count += 1
                except Exception as e:
                    messagebox.showerror("Delete Error", f"Could not delete {file_path}: {e}")
            
            messagebox.showinfo("Delete Complete", f"Successfully deleted {deleted_count} file(s).")
            
            # Refresh the tree
            self.dup_tree.delete(*self.dup_tree.get_children())
            # Note: Would need to re-scan for duplicates here
    
    def _open_location(self):
        """Open selected file location"""
        selection = self.dup_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a file.")
            return
        
        item = selection[0]
        if self.dup_tree.parent(item):  # This is a file
            values = self.dup_tree.item(item)['values']
            if len(values) >= 2:
                folder_path = values[1]
                try:
                    import subprocess
                    import sys
                    import os
                    if sys.platform == 'win32':
                        os.startfile(folder_path)
                    elif sys.platform == 'darwin':
                        subprocess.run(['open', folder_path])
                    else:
                        subprocess.run(['xdg-open', folder_path])
                except Exception as e:
                    messagebox.showerror("Error", f"Could not open location: {e}")

class AboutDialog:
    """About dialog"""
    
    def __init__(self, parent, theme_manager):
        self.parent = parent
        self.theme_manager = theme_manager
        self._create_dialog()
    
    def _create_dialog(self):
        """Create about dialog"""
        dialog = tk.Toplevel(self.parent)
        dialog.title("About File Organizer Pro")
        dialog.geometry("500x400")
        dialog.resizable(False, False)
        dialog.transient(self.parent)
        dialog.grab_set()
        
        theme = self.theme_manager.get_theme()
        dialog.configure(bg=theme['bg'])
        
        # Main frame
        main_frame = tk.Frame(dialog, bg=theme['bg'])
        main_frame.pack(fill=tk.BOTH, expand=True, padx=30, pady=30)
        
        # App icon/title
        title_label = tk.Label(
            main_frame, text="📁 File Organizer Pro",
            bg=theme['bg'], fg=theme['accent'],
            font=('Segoe UI', 24, 'bold')
        )
        title_label.pack(pady=(0, 10))
        
        # Version
        version_label = tk.Label(
            main_frame, text="Version 1.0.0",
            bg=theme['bg'], fg=theme['secondary'],
            font=('Segoe UI', 12)
        )
        version_label.pack(pady=(0, 20))
        
        # Description
        desc_text = """A professional-grade file organization desktop application
with automatic categorization, scheduling, and advanced features.

Features:
• Multi-folder organization with drag & drop
• Smart file categorization with custom rules
• Real-time monitoring and scheduling
• Undo/rollback with SQLite logging
• Duplicate detection and management
• Modern GUI with light/dark themes
• Cross-platform compatibility"""
        
        desc_label = tk.Label(
            main_frame, text=desc_text,
            bg=theme['bg'], fg=theme['fg'],
            font=('Segoe UI', 10), justify=tk.LEFT,
            wraplength=440
        )
        desc_label.pack(pady=(0, 20))
        
        # Copyright
        copyright_label = tk.Label(
            main_frame, text="© 2024 File Organizer Pro",
            bg=theme['bg'], fg=theme['secondary'],
            font=('Segoe UI', 9)
        )
        copyright_label.pack(pady=(0, 20))
        
        # Close button
        ttk.Button(main_frame, text="Close", command=dialog.destroy, 
                  style="Action.TButton").pack()
        
        # Center dialog
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (dialog.winfo_width() // 2)
        y = (dialog.winfo_screenheight() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")
        
        dialog.wait_window()

class MailSetupDialog:
    """Email setup dialog"""
    
    def __init__(self, parent, config, theme_manager):
        self.parent = parent
        self.config = config
        self.theme_manager = theme_manager
        self.result = False
        self.dialog : Any = None
        self._create_dialog()
    
    def _create_dialog(self):
        """Create the mail setup dialog"""
        self.dialog = tk.Toplevel(self.parent)
        self.dialog.title("Email Setup - File Organizer Pro")
        self.dialog.geometry("500x500")
        self.dialog.resizable(False, False)
        self.dialog.transient(self.parent)
        self.dialog.grab_set()
        
        theme = self.theme_manager.get_theme()
        self.dialog.configure(bg=theme['bg'])
        
        # Main frame
        main_frame = tk.Frame(self.dialog, bg=theme['bg'])
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Title
        title_label = tk.Label(
            main_frame, text="📧 Email Notifications Setup",
            bg=theme['bg'], fg=theme['accent'],
            font=('Segoe UI', 16, 'bold')
        )
        title_label.pack(pady=(0, 20))
        
        # Email settings
        settings_frame = tk.LabelFrame(main_frame, text="SMTP Settings", bg=theme['bg'], fg=theme['fg'])
        settings_frame.pack(fill=tk.X, pady=(0, 10))
        
        # SMTP Server
        tk.Label(settings_frame, text="SMTP Server:", bg=theme['bg'], fg=theme['fg']).pack(anchor=tk.W, padx=5, pady=2)
        self.smtp_server_var = tk.StringVar(value="smtp.gmail.com")
        smtp_entry = ttk.Entry(settings_frame, textvariable=self.smtp_server_var)
        smtp_entry.pack(fill=tk.X, padx=5, pady=2)
        
        # SMTP Port
        tk.Label(settings_frame, text="SMTP Port:", bg=theme['bg'], fg=theme['fg']).pack(anchor=tk.W, padx=5, pady=2)
        self.smtp_port_var = tk.StringVar(value="587")
        port_entry = ttk.Entry(settings_frame, textvariable=self.smtp_port_var)
        port_entry.pack(fill=tk.X, padx=5, pady=2)
        
        # Email
        tk.Label(settings_frame, text="Your Email:", bg=theme['bg'], fg=theme['fg']).pack(anchor=tk.W, padx=5, pady=2)
        self.email_var = tk.StringVar()
        email_entry = ttk.Entry(settings_frame, textvariable=self.email_var)
        email_entry.pack(fill=tk.X, padx=5, pady=2)
        
        # Password
        tk.Label(settings_frame, text="Password/App Password:", bg=theme['bg'], fg=theme['fg']).pack(anchor=tk.W, padx=5, pady=2)
        self.password_var = tk.StringVar()
        password_entry = ttk.Entry(settings_frame, textvariable=self.password_var, show="*")
        password_entry.pack(fill=tk.X, padx=5, pady=2)
        
        # Recipients
        recipients_frame = tk.LabelFrame(main_frame, text="Recipients", bg=theme['bg'], fg=theme['fg'])
        recipients_frame.pack(fill=tk.X, pady=(0, 10))
        
        tk.Label(recipients_frame, text="Notification Recipients (one per line):", bg=theme['bg'], fg=theme['fg']).pack(anchor=tk.W, padx=5, pady=2)
        self.recipients_text = tk.Text(recipients_frame, height=4, bg=theme['input'], fg=theme['fg'])
        self.recipients_text.pack(fill=tk.X, padx=5, pady=2)
        
        # Buttons
        button_frame = tk.Frame(main_frame, bg=theme['bg'])
        button_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Button(button_frame, text="Test Connection", command=self._test_connection, style="Secondary.TButton").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(button_frame, text="Cancel", command=self._cancel, style="Secondary.TButton").pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(button_frame, text="Save", command=self._save, style="Action.TButton").pack(side=tk.RIGHT)
        
        # Load existing settings
        self._load_existing_settings()
        
        # Center dialog
        self.dialog.update_idletasks()
        x = (self.dialog.winfo_screenwidth() // 2) - (self.dialog.winfo_width() // 2)
        y = (self.dialog.winfo_screenheight() // 2) - (self.dialog.winfo_height() // 2)
        self.dialog.geometry(f"+{x}+{y}")
        
        self.dialog.wait_window()
    
    def _load_existing_settings(self):
        """Load existing email settings"""
        email_config = self.config.get('email_config', {})
        
        self.smtp_server_var.set(email_config.get('smtp_server', 'smtp.gmail.com'))
        self.smtp_port_var.set(str(email_config.get('smtp_port', 587)))
        self.email_var.set(email_config.get('email', ''))
        
        recipients = email_config.get('recipients', [])
        self.recipients_text.insert('1.0', '\n'.join(recipients))
    
    def _test_connection(self):
        """Test email connection with clear Gmail instructions"""
        try:
            from modules.mail_reminder import MailReminderService
            mail_service = MailReminderService(self.config)

            smtp_server = self.smtp_server_var.get().strip()
            smtp_port = int(self.smtp_port_var.get())
            email = self.email_var.get().strip()
            password = self.password_var.get().strip()

            if not all([smtp_server, smtp_port, email, password]):
                messagebox.showwarning("Missing Info", "Please fill in all fields before testing.")
                return

            success = mail_service._test_connection(smtp_server, smtp_port, email, password)

            if success:
                messagebox.showinfo("Test Successful", "Email connection test successful!")
            else:
                # Give Gmail-specific guidance if using smtp.gmail.com
                if smtp_server.lower() == "smtp.gmail.com":
                    messagebox.showerror(
                        "Test Failed",
                        ("Email connection test failed.\n\n"
                        "Possible reasons for Gmail:\n"
                        "1. Incorrect email or App Password\n"
                        "2. Two-factor authentication enabled\n"
                        "3. You must use an App Password: https://support.google.com/mail/?p=BadCredentials")
                    )
                else:
                    messagebox.showerror(
                        "Test Failed",
                        "Email connection test failed. Please check your email, password, and SMTP settings."
                    )

        except Exception as e:
            messagebox.showerror("Test Error", f"Error testing connection:\n{e}")

    
    def _save(self):
        """Save email settings"""
        try:
            recipients_text = self.recipients_text.get('1.0', tk.END).strip()
            recipients = [line.strip() for line in recipients_text.split('\n') if line.strip()]
            
            email_config = {
                'enabled': True,
                'smtp_server': self.smtp_server_var.get(),
                'smtp_port': int(self.smtp_port_var.get()),
                'email': self.email_var.get(),
                'password': self.password_var.get(),
                'recipients': recipients
            }
            
            self.config.set('email_config', email_config)
            self.result = True
            self.dialog.destroy()
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save email settings: {e}")
    
    def _cancel(self):
        """Cancel dialog"""
        self.dialog.destroy()