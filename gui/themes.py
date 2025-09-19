"""
Theme Management Module
Handles light/dark themes and visual styling
"""

import tkinter as tk
from tkinter import ttk
from typing import Dict, Any

class ThemeManager:
    """Manages application themes and styling"""
    
    def __init__(self):
        self.current_theme = "light"
        self.themes = {
            "light": {
                "bg": "#ffffff",
                "fg": "#1f2937",
                "select_bg": "#dbeafe",
                "select_fg": "#1e40af",
                "accent": "#2563eb",
                "accent_hover": "#1d4ed8",
                "success": "#16a34a",
                "warning": "#ea580c",
                "error": "#dc2626",
                "border": "#e5e7eb",
                "secondary": "#6b7280",
                "panel": "#f9fafb",
                "button": "#f3f4f6",
                "button_hover": "#e5e7eb",
                "input": "#ffffff",
                "disabled": "#9ca3af"
            },
            "dark": {
                "bg": "#111827",
                "fg": "#f9fafb",
                "select_bg": "#374151",
                "select_fg": "#60a5fa",
                "accent": "#3b82f6",
                "accent_hover": "#2563eb",
                "success": "#22c55e",
                "warning": "#f97316",
                "error": "#ef4444",
                "border": "#374151",
                "secondary": "#9ca3af",
                "panel": "#1f2937",
                "button": "#374151",
                "button_hover": "#4b5563",
                "input": "#1f2937",
                "disabled": "#6b7280"
            }
        }
    
    def get_theme(self, theme_name: str ) -> Dict[str, str]:
        """Get theme colors"""
        if theme_name is None:
            theme_name = self.current_theme
        return self.themes.get(theme_name, self.themes["light"])
    
    def set_theme(self, theme_name: str):
        """Set current theme"""
        if theme_name in self.themes:
            self.current_theme = theme_name
    
    def apply_theme(self, root: tk.Tk):
        """Apply theme to root window and configure ttk styles"""
        theme = self.get_theme(theme_name=self.current_theme)

        # Configure root window
        root.configure(bg=theme["bg"])
        
        # Create custom style
        style = ttk.Style()
        
        # Configure ttk styles
        style.theme_use('clam')  # Base theme
        
        # Frame styles
        style.configure("Card.TFrame",
                       background=theme["panel"],
                       relief="solid",
                       borderwidth=1,
                       bordercolor=theme["border"])
        
        # Button styles
        style.configure("Action.TButton",
                       background=theme["accent"],
                       foreground="white",
                       borderwidth=0,
                       focuscolor="none",
                       padding=(12, 8))
        
        style.map("Action.TButton",
                 background=[("active", theme["accent_hover"]),
                           ("pressed", theme["accent_hover"])])
        
        style.configure("Secondary.TButton",
                       background=theme["button"],
                       foreground=theme["fg"],
                       borderwidth=1,
                       bordercolor=theme["border"],
                       focuscolor="none",
                       padding=(12, 8))
        
        style.map("Secondary.TButton",
                 background=[("active", theme["button_hover"])])
        
        # Success/Warning/Error button styles
        style.configure("Success.TButton",
                       background=theme["success"],
                       foreground="white",
                       borderwidth=0,
                       focuscolor="none",
                       padding=(8, 6))
        
        style.configure("Warning.TButton",
                       background=theme["warning"],
                       foreground="white",
                       borderwidth=0,
                       focuscolor="none",
                       padding=(8, 6))
        
        style.configure("Error.TButton",
                       background=theme["error"],
                       foreground="white",
                       borderwidth=0,
                       focuscolor="none",
                       padding=(8, 6))
        
        # Entry styles
        style.configure("Modern.TEntry",
                       fieldbackground=theme["input"],
                       borderwidth=1,
                       bordercolor=theme["border"],
                       focuscolor=theme["accent"],
                       padding=(8, 6))
        
        # Label styles
        style.configure("Heading.TLabel",
                       background=theme["bg"],
                       foreground=theme["fg"],
                       font=("Segoe UI", 12, "bold"))
        
        style.configure("Body.TLabel",
                       background=theme["bg"],
                       foreground=theme["fg"],
                       font=("Segoe UI", 9))
        
        style.configure("Secondary.TLabel",
                       background=theme["bg"],
                       foreground=theme["secondary"],
                       font=("Segoe UI", 8))
        
        # Progressbar style
        style.configure("Modern.Horizontal.TProgressbar",
                       background=theme["accent"],
                       troughcolor=theme["border"],
                       borderwidth=0,
                       lightcolor=theme["accent"],
                       darkcolor=theme["accent"])
        
        # Treeview styles
        style.configure("Modern.Treeview",
                       background=theme["bg"],
                       foreground=theme["fg"],
                       fieldbackground=theme["bg"],
                       borderwidth=1,
                       bordercolor=theme["border"])
        
        style.configure("Modern.Treeview.Heading",
                       background=theme["panel"],
                       foreground=theme["fg"],
                       borderwidth=1,
                       bordercolor=theme["border"],
                       font=("Segoe UI", 9, "bold"))
        
        style.map("Modern.Treeview",
                 background=[("selected", theme["select_bg"])],
                 foreground=[("selected", theme["select_fg"])])
        
        # Notebook styles
        style.configure("Modern.TNotebook",
                       background=theme["bg"],
                       borderwidth=0)
        
        style.configure("Modern.TNotebook.Tab",
                       background=theme["button"],
                       foreground=theme["fg"],
                       padding=(12, 8),
                       borderwidth=1,
                       bordercolor=theme["border"])
        
        style.map("Modern.TNotebook.Tab",
                 background=[("selected", theme["accent"]),
                           ("active", theme["button_hover"])],
                 foreground=[("selected", "white")])
        
        # Scrollbar styles
        style.configure("Modern.Vertical.TScrollbar",
                       background=theme["button"],
                       troughcolor=theme["panel"],
                       borderwidth=0,
                       arrowcolor=theme["fg"])
        
        style.configure("Modern.Horizontal.TScrollbar",
                       background=theme["button"],
                       troughcolor=theme["panel"],
                       borderwidth=0,
                       arrowcolor=theme["fg"])
    
    def get_icon_color(self) -> str:
        """Get appropriate icon color for current theme"""
        theme = self.get_theme(theme_name=self.current_theme)
        return theme["fg"]
    
    def create_gradient_frame(self, parent, height: int = 2) -> tk.Frame:
        """Create a gradient separator frame"""
        theme = self.get_theme(theme_name=self.current_theme)
        frame = tk.Frame(parent, height=height, bg=theme["border"])
        return frame

def create_custom_widgets():
    """Create custom widget classes with theme support"""
    
    class ThemedFrame(tk.Frame):
        def __init__(self, parent, theme_manager=None, **kwargs):
            self.theme_manager = theme_manager
            if theme_manager:
                theme = theme_manager.get_theme()
                kwargs.setdefault('bg', theme['panel'])
                kwargs.setdefault('relief', 'solid')
                kwargs.setdefault('bd', 1)
            super().__init__(parent, **kwargs)
    
    class ThemedLabel(tk.Label):
        def __init__(self, parent, theme_manager=None, style="body", **kwargs):
            self.theme_manager = theme_manager
            if theme_manager:
                theme = theme_manager.get_theme()
                kwargs.setdefault('bg', theme['bg'])
                kwargs.setdefault('fg', theme['fg'])
                
                if style == "heading":
                    kwargs.setdefault('font', ('Segoe UI', 12, 'bold'))
                elif style == "secondary":
                    kwargs.setdefault('fg', theme['secondary'])
                    kwargs.setdefault('font', ('Segoe UI', 8))
                else:
                    kwargs.setdefault('font', ('Segoe UI', 9))
                    
            super().__init__(parent, **kwargs)
    
    class ThemedButton(tk.Button):
        def __init__(self, parent, theme_manager=None, style="primary", **kwargs):
            self.theme_manager = theme_manager
            if theme_manager:
                theme = theme_manager.get_theme()
                
                if style == "primary":
                    kwargs.setdefault('bg', theme['accent'])
                    kwargs.setdefault('fg', 'white')
                    kwargs.setdefault('activebackground', theme['accent_hover'])
                    kwargs.setdefault('activeforeground', 'white')
                elif style == "secondary":
                    kwargs.setdefault('bg', theme['button'])
                    kwargs.setdefault('fg', theme['fg'])
                    kwargs.setdefault('activebackground', theme['button_hover'])
                elif style == "success":
                    kwargs.setdefault('bg', theme['success'])
                    kwargs.setdefault('fg', 'white')
                elif style == "warning":
                    kwargs.setdefault('bg', theme['warning'])
                    kwargs.setdefault('fg', 'white')
                elif style == "error":
                    kwargs.setdefault('bg', theme['error'])
                    kwargs.setdefault('fg', 'white')
                
                kwargs.setdefault('relief', 'flat')
                kwargs.setdefault('bd', 0)
                kwargs.setdefault('font', ('Segoe UI', 9))
                kwargs.setdefault('cursor', 'hand2')
                
            super().__init__(parent, **kwargs)
    
    return ThemedFrame, ThemedLabel, ThemedButton