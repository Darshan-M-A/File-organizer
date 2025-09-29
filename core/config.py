"""
Configuration Management Module
Handles application settings and user preferences
"""

import json
import os
from pathlib import Path
from typing import Dict, Any, List, Optional

class ConfigManager:
    """Manages application configuration and settings"""
    
    def __init__(self):
        self.app_dir = Path(__file__).parent.parent
        self.config_dir = self.app_dir / "config"
        self.config_file = self.config_dir / "settings.json"
        self.config_dir.mkdir(exist_ok=True)
        self._config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file or create default"""
        default_config = {
            "theme": "light",
            "auto_organize": False,
            "schedule_frequency": "daily",
            "schedule_time": "09:00",
            "watch_mode": False,
            "conflict_resolution": "rename",  # skip, rename, overwrite
            "organize_subdirs": False,
            "backup_enabled": True,
            "log_level": "INFO",
            "categories": {
                "Images": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".webp"],
                "Videos": [".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm"],
                "Documents": [".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".xls", ".xlsx"],
                "Audio": [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"],
                "Archives": [".zip", ".rar", ".7z", ".tar", ".gz", ".bz2"],
                "Executables": [".exe", ".msi", ".dmg", ".deb", ".rpm", ".app"]
            },
            "custom_rules": [],
            "selected_folders": [],
            "window_geometry": "1200x800+100+100",
            "cloud_config": {
                "enabled": False,
                "provider": None,
                "credentials": {}
            }
        }
        
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r') as f:
                    config = json.load(f)
                # Merge with defaults to ensure all keys exist
                for key, value in default_config.items():
                    if key not in config:
                        config[key] = value
                return config
            except Exception:
                return default_config
        else:
            self.save_config(default_config)
            return default_config
    
    def save_config(self, config: Optional[Dict[str, Any]] = None):
        """Save configuration to file"""
        if config is None:
            config = self._config
        else:
            self._config = config
        
        try:
            with open(self.config_file, 'w') as f:
                json.dump(config, f, indent=2)
        except Exception as e:
            print(f"Error saving config: {e}")
    
    def get(self, key: str, default=None):
        """Get configuration value"""
        return self._config.get(key, default)
    
    def set(self, key: str, value: Any):
        """Set configuration value"""
        self._config[key] = value
        self.save_config()
    
    def get_categories(self) -> Dict[str, List[str]]:
        """Get file categories and extensions"""
        return self._config.get("categories", {})
    
    def add_custom_rule(self, rule: Dict[str, Any]):
        """Add custom organization rule"""
        custom_rules = self._config.get("custom_rules", [])
        custom_rules.append(rule)
        self.set("custom_rules", custom_rules)
    
    def remove_custom_rule(self, index: int):
        """Remove custom organization rule"""
        custom_rules = self._config.get("custom_rules", [])
        if 0 <= index < len(custom_rules):
            custom_rules.pop(index)
            self.set("custom_rules", custom_rules)
