# gui/auth_window.py
"""
AuthWindow - simple blocking tkinter login/signup dialog
Returns (username, mode) on success where mode is 'login' or 'signup'
Usage:
    root = tk.Tk(); root.withdraw()
    auth = AuthWindow(root, security_manager)
    user = auth.show()  # returns username or None if cancelled
"""

import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from typing import Optional
from core.security import SecurityManager

class AuthWindow:
    def __init__(self, parent, security_manager: SecurityManager):
        self.parent = parent
        self.sm = security_manager
        self.result = None  # (username, mode)
        self.window = tk.Toplevel(parent)
        self.window.title("File Organizer Pro - Sign In")
        self.window.resizable(False, False)
        self.window.protocol("WM_DELETE_WINDOW", self._on_close)

        # center window
        self.window.geometry("+%d+%d" % (parent.winfo_screenwidth()//2 - 180, parent.winfo_screenheight()//2 - 120))

        self._build()

    def _build(self):
        frm = ttk.Frame(self.window, padding=12)
        frm.grid()

        ttk.Label(frm, text="Username:").grid(row=0, column=0, sticky="w")
        self.user_entry = ttk.Entry(frm, width=30)
        self.user_entry.grid(row=0, column=1, pady=4)

        ttk.Label(frm, text="Password:").grid(row=1, column=0, sticky="w")
        self.pass_entry = ttk.Entry(frm, show="*", width=30)
        self.pass_entry.grid(row=1, column=1, pady=4)

        btn_frame = ttk.Frame(frm)
        btn_frame.grid(row=2, column=0, columnspan=2, pady=8)

        self.login_btn = ttk.Button(btn_frame, text="Login", command=self._on_login)
        self.login_btn.grid(row=0, column=0, padx=6)

        self.signup_btn = ttk.Button(btn_frame, text="Sign Up", command=self._on_signup)
        self.signup_btn.grid(row=0, column=1, padx=6)

        self.cancel_btn = ttk.Button(btn_frame, text="Cancel", command=self._on_close)
        self.cancel_btn.grid(row=0, column=2, padx=6)

        # quick hint for first-time install
        if not self.sm.has_user():
            ttk.Label(frm, text="No user found — please Sign Up.", foreground="blue").grid(row=3, column=0, columnspan=2, pady=(8,0))

    def _on_login(self):
        username = self.user_entry.get().strip()
        password = self.pass_entry.get()
        if not username or not password:
            messagebox.showwarning("Missing", "Please enter username and password.")
            return
        ok, msg = self.sm.authenticate(username, password)
        if ok:
            self.result = (username, "login")
            self.window.destroy()
        else:
            messagebox.showerror("Login failed", msg)

    def _on_signup(self):
        username = self.user_entry.get().strip()
        password = self.pass_entry.get()
        if not username or not password:
            messagebox.showwarning("Missing", "Please enter username and password.")
            return
        ok, msg = self.sm.register_user(username, password)
        if ok:
            messagebox.showinfo("Success", "User registered. You are now logged in.")
            self.result = (username, "signup")
            self.window.destroy()
        else:
            messagebox.showerror("Sign up failed", msg)

    def _on_close(self):
        self.result = None
        self.window.destroy()

    def show(self) -> Optional[tuple]:
        # make modal
        self.window.transient(self.parent)
        self.window.grab_set()
        self.parent.wait_window(self.window)
        return self.result
