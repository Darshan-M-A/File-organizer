#!/usr/bin/env python3
"""
File Organizer Pro - Main Entry Point
A professional-grade file organization desktop application
"""

import sys
import os
import logging
import subprocess
from pathlib import Path

# Add the application directory to Python path
app_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(app_dir))

try:
    from gui.main_window import FileOrganizerApp
    from core.config import ConfigManager
    from core.database import DatabaseManager
except ImportError as e:
    print(f"Import error: {e}")
    print("Please ensure all required modules are installed (check requirements.txt).")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", str(app_dir / "requirements.txt")])
        print("Dependencies installed. Please restart the application.")
    except Exception as install_error:
        print(f"Failed to install dependencies: {install_error}")
    sys.exit(1)


def setup_logging():
    """Setup application logging"""
    log_dir = app_dir / "logs"
    log_dir.mkdir(exist_ok=True)

    # Avoid duplicate handlers
    for handler in logging.root.handlers[:]:
        logging.root.removeHandler(handler)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler(log_dir / "app.log", encoding="utf-8"),
            logging.StreamHandler()
        ]
    )


def main():
    """Main application entry point (with auth + scanner)"""
    try:
        # Setup logging
        setup_logging()
        logger = logging.getLogger(__name__)
        logger.info("Starting File Organizer Pro")

        # Initialize configuration & database
        config = ConfigManager()
        db = DatabaseManager()
        db.initialize()

        # Initialize security manager and scanner
        from core.security import SecurityManager
        from core.scanner import Scanner
        from gui.auth_window import AuthWindow

        security = SecurityManager(app_dir)
        scanner = Scanner(app_dir)

        # Tkinter root (hidden until auth passes)
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()

        # Authentication
        auth = AuthWindow(root, security)
        auth_result = auth.show()

        if not auth_result:
            logger.info("Authentication cancelled by user. Exiting.")
            sys.exit(0)

        if not isinstance(auth_result, tuple) or len(auth_result) != 2:
            logger.error("Invalid authentication result. Exiting.")
            sys.exit(1)

        username, mode = auth_result
        logger.info(f"User '{username}' authenticated via {mode}.")

        # Start application
        app = FileOrganizerApp(config, db, security=security, scanner=scanner, current_user=username, root=root)
        root.deiconify()
        app.run()

    except Exception as e:
        logging.exception("Failed to start application")
        sys.exit(1)


if __name__ == "__main__":
    main()
