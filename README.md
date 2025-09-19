# File Organizer Pro

A professional-grade Python desktop application for intelligent file organization with advanced features including automatic categorization, real-time monitoring, duplicate detection, and cloud integration.

## ✨ Features

### Core Functionality
- **Multi-Folder Organization**: Select and organize multiple folders simultaneously
- **Smart Categorization**: Automatic file sorting into predefined categories (Images, Videos, Documents, Audio, Archives, Executables, Others)
- **Custom Rules**: Create custom organization rules using file extensions, regex patterns, or date criteria
- **Conflict Resolution**: Configurable handling of duplicate files (skip, rename with timestamp, or overwrite)

### Automation & Monitoring
- **Scheduled Organization**: Set up daily, weekly, or hourly automatic organization
- **Real-time Monitoring**: Watch folders for changes and organize files automatically
- **Background Processing**: Non-blocking operations with progress tracking

### Advanced Features
- **Undo & Rollback**: Complete operation history with SQLite logging and rollback capability
- **Duplicate Detection**: Advanced hash-based duplicate file detection across multiple directories
- **File Preview**: Basic metadata display and thumbnail preview for images
- **Archive Integration**: Optional compression and archiving of old files
- **Cloud Sync**: Integration with Google Drive, OneDrive, Dropbox, and AWS S3

### User Interface
- **Modern GUI**: Clean, professional Tkinter interface with custom theming
- **Light/Dark Themes**: Toggle between light and dark modes
- **Drag & Drop**: Intuitive folder selection with drag-and-drop support
- **Progress Tracking**: Real-time progress bars and status updates
- **Detailed Logging**: Comprehensive log panel with different message types

### Cross-Platform
- **Windows**: Native .exe executable with installer
- **macOS**: .app bundle with DMG distribution
- **Linux**: Native executable with optional package creation

## 📦 Installation

### From Source
```bash
# Clone the repository
git clone https://github.com/fileorganizerpro/file-organizer-pro.git
cd file-organizer-pro

# Install dependencies
pip install -r requirements.txt

# Run the application
python main.py
```

### Using Setup.py
```bash
# Install the package
pip install -e .

# Run the application
file-organizer-pro
```

### Building Executable
```bash
# Build executable for your platform
python build_executable.py

# Build with installer
python build_executable.py --installer

# Clean build files
python build_executable.py --clean
```

## 🚀 Quick Start

1. **Launch the Application**
   ```bash
   python main.py
   ```

2. **Add Folders to Organize**
   - Click "📁 Add Folders" or use Ctrl+O
   - Select one or more folders to organize
   - Folders will appear in the left panel

3. **Configure Settings** (Optional)
   - Use quick settings in the left panel
   - Or access full settings via Edit → Settings
   - Set conflict resolution, scheduling, and other preferences

4. **Start Organization**
   - Click "🚀 Organize" to begin
   - Monitor progress in the Progress tab
   - View detailed logs in the Logs tab

5. **Advanced Features**
   - Enable real-time monitoring for automatic organization
   - Set up scheduled organization for regular maintenance
   - Use "🔍 Find Duplicates" to locate and manage duplicate files
   - Use "↶ Undo" to rollback recent operations

## ⚙️ Configuration

### File Categories
Default categories and their extensions:
- **Images**: .jpg, .jpeg, .png, .gif, .bmp, .tiff, .webp
- **Videos**: .mp4, .avi, .mkv, .mov, .wmv, .flv, .webm
- **Documents**: .pdf, .doc, .docx, .txt, .rtf, .odt, .xls, .xlsx
- **Audio**: .mp3, .wav, .flac, .aac, .ogg, .m4a
- **Archives**: .zip, .rar, .7z, .tar, .gz, .bz2
- **Executables**: .exe, .msi, .dmg, .deb, .rpm, .app

### Custom Rules
Create custom organization rules based on:
- **File Extensions**: Specify custom extensions for categories
- **Regex Patterns**: Use regular expressions to match filenames
- **Date Criteria**: Organize files by creation or modification date

### Scheduling Options
- **Frequency**: Hourly, daily, or weekly organization
- **Time**: Specify exact time for scheduled runs
- **Auto-start**: Automatically start with system (platform dependent)

### Cloud Integration
Supported providers:
- **Google Drive**: Requires API credentials
- **OneDrive**: Microsoft account integration
- **Dropbox**: OAuth authentication
- **AWS S3**: Access key and secret key

## 🖥️ System Requirements

### Minimum Requirements
- **Operating System**: Windows 10+, macOS 10.14+, or Linux (Ubuntu 18.04+)
- **Python**: 3.8 or higher (for source installation)
- **RAM**: 512 MB minimum, 1 GB recommended
- **Storage**: 100 MB for installation, additional space for file operations
- **Display**: 1024x768 minimum resolution

### Optional Dependencies
- **Cloud Integration**: Provider-specific SDKs (google-api-python-client, boto3, etc.)
- **Advanced Image Preview**: Additional PIL/Pillow codecs
- **File Watching**: watchdog package (included in requirements)

## 📁 Project Structure

```
file-organizer-pro/
├── main.py                 # Application entry point
├── requirements.txt        # Python dependencies
├── setup.py               # Package setup configuration
├── build_executable.py    # Executable building script
├── README.md              # This file
├── core/                  # Core functionality modules
│   ├── __init__.py
│   ├── config.py         # Configuration management
│   ├── database.py       # SQLite operations
│   ├── organizer.py      # Main organization logic
│   ├── scheduler.py      # Task scheduling
│   └── watcher.py        # File system monitoring
├── gui/                   # User interface modules
│   ├── __init__.py
│   ├── main_window.py    # Main application window
│   ├── themes.py         # Theme management
│   ├── components.py     # Reusable GUI components
│   └── dialogs.py        # Dialog windows
├── utils/                 # Utility modules
│   ├── __init__.py
│   ├── file_utils.py     # File operations utilities
│   ├── hash_utils.py     # Duplicate detection
│   └── archive_utils.py  # Compression and archiving
├── cloud/                 # Cloud integration
│   ├── __init__.py
│   └── cloud_integration.py
├── config/                # Configuration files
│   └── settings.json     # Default settings
├── data/                  # Application data
│   └── file_operations.db # SQLite database
├── logs/                  # Log files
│   └── app.log           # Application logs
└── assets/                # Static assets
    └── icons/            # Application icons
        ├── app.ico       # Windows icon
        ├── app.icns      # macOS icon
        └── app.png       # Linux icon
```

## 🧪 Testing

Run the test suite:
```bash
# Install test dependencies
pip install pytest pytest-cov

# Run tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=. --cov-report=html
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Setup
```bash
# Clone your fork
git clone https://github.com/yourusername/file-organizer-pro.git
cd file-organizer-pro

# Install in development mode
pip install -e .[dev]

# Install pre-commit hooks (optional)
pre-commit install
```

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🔧 Troubleshooting

### Common Issues

**Application won't start**
- Ensure Python 3.8+ is installed
- Check that all dependencies are installed: `pip install -r requirements.txt`
- Try running with verbose output: `python main.py --debug`

**File operations fail**
- Check file permissions in target directories
- Ensure sufficient disk space
- Verify antivirus software isn't blocking operations

**Duplicate detection is slow**
- Reduce the number of files being scanned
- Close other resource-intensive applications
- Consider upgrading system RAM

**Scheduling doesn't work**
- Check system time and timezone settings
- Ensure the application has permission to run scheduled tasks
- Verify the schedule configuration in settings

### Getting Help

- **Issues**: Report bugs and request features on [GitHub Issues](https://github.com/fileorganizerpro/file-organizer-pro/issues)
- **Documentation**: Full documentation at [docs.fileorganizerpro.com](https://docs.fileorganizerpro.com)
- **Community**: Join discussions on [GitHub Discussions](https://github.com/fileorganizerpro/file-organizer-pro/discussions)

## 🙏 Acknowledgments

- **Tkinter**: Python's standard GUI toolkit
- **SQLite**: Embedded database engine
- **Watchdog**: File system monitoring library
- **Pillow**: Python imaging library
- **Schedule**: Job scheduling library
- **PyInstaller**: Python to executable converter

## 📊 Statistics

- **Lines of Code**: ~3,000+ (excluding comments and blank lines)
- **Modules**: 15+ modular components
- **Features**: 25+ major features
- **Supported Platforms**: 3 (Windows, macOS, Linux)
- **File Formats**: 25+ supported formats across 6 categories

---

**File Organizer Pro** - Bringing order to your digital chaos! 🗂️✨