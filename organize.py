#!/usr/bin/env python3
"""
File Organizer Pro - Main Entry Point
A professional-grade file organization desktop application
"""

import sys
import os
import logging
from pathlib import Path

# Add the application directory to Python path
app_dir = Path(__file__).parent
sys.path.insert(0, str(app_dir))

try:
    from gui.main_window import FileOrganizerApp
    from core.config import ConfigManager
    from core.database import DatabaseManager
except ImportError as e:
    print(f"Import error: {e}")
    print("Please ensure all required modules are available")
    print("Installing required dependencies...")
    try:
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("Dependencies installed. Please restart the application.")
    except Exception as install_error:
        print(f"Failed to install dependencies: {install_error}")
    sys.exit(1)

def setup_logging():
    """Setup application logging"""
    log_dir = app_dir / "logs"
    log_dir.mkdir(exist_ok=True)
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_dir / "app.log"),
            logging.StreamHandler()
        ]
    )

def main():
    """Main application entry point"""
    try:
        # Setup logging
        setup_logging()
        logger = logging.getLogger(__name__)
        logger.info("Starting File Organizer Pro")
        
        # Initialize configuration
        config = ConfigManager()
        
        # Initialize database
        db = DatabaseManager()
        db.initialize()
        
        # Create and run the application
        app = FileOrganizerApp(config, db)
        app.run()
        
    except Exception as e:
        logging.error(f"Failed to start application: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()