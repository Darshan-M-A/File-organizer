# 🗂 File Organizer Pro

**File Organizer Pro** is a smart, Tkinter-based desktop application that helps you clean up messy folders in seconds.  
With a single click, it automatically scans files, categorizes them (Documents, Images, Videos, Music, etc.), moves them into structured folders, and even supports **undo** operations — so you’re always in control.  

✨ Say goodbye to chaotic downloads folders, duplicate clutter, and endless scrolling — and hello to productivity.

---

## 🚀 Features

- 🔍 **Smart Categorization**  
  Automatically organizes files based on extension using `config.json` (customizable categories).

- 👀 **Preview Mode**  
  See exactly how files will be organized before committing any changes.

- 📦 **Safe Move with Duplicate Handling**  
  Prevents overwrites by renaming duplicates (e.g., `file_1.txt`, `file_2.txt`).

- 🗑 **Undo Support**  
  One-click restore moves all files back to their original locations and cleans up empty folders.

- 🎨 **Modern GUI**  
  Built with Tkinter — includes dark mode toggle, progress bar, and real-time console output.

- 📜 **Logging**  
  All operations are logged in `organizer.log` for full transparency.

---

## 📂 Categories

Defined in `config.json`:

    {
      "Documents": [".pdf", ".docx", ".txt", ".xls", ".xlsx", ".pptx"],
      "Images": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg"],
      "Videos": [".mp4", ".avi", ".mov", ".mkv"],
      "Music": [".mp3", ".wav", ".aac"],
      "Archives": [".zip", ".rar", ".tar", ".gz"],
      "Scripts": [".py", ".js", ".sh", ".bat"],
      "Others": []
    }

---

## 🛠 Installation

Clone the repo and install requirements (Python 3.8+ recommended):

    git clone https://github.com/yourusername/file-organizer-pro.git
    cd file-organizer-pro
    pip install -r requirements.txt

---

## ▶ Usage

Run the GUI:

    python organize.py

1. Select **Source Folder** (the messy folder).  
2. Select **Target Folder** (where organized files will go).  
3. Choose:
   - Preview Moves — non-destructive preview.  
   - Organize Files — actually move files.  
   - Undo Last Organize — rollback instantly.  

---

## 🖼 Screenshots

![MainMode](./imgs/lightmode.png)

![DarkMode](./imgs/darkmode.png)

---

## 📊 Project Structure

    .
    ├── config.json        # File categories (editable)
    ├── organize.py        # Tkinter GUI
    ├── organizer_core.py  # Core logic (file ops, undo, logging)
    ├── organizer.log      # Operation logs
    └── README.md          # This file

---

## 🔮 Future Improvements
- Drag & drop support for folders  
- Multi-threaded file moves (non-blocking UI)  
- Filter by file size or date  
- System tray mode for background organizing  

---

## 🏆 Why File Organizer Pro?

Most file organizers are either CLI-only (geeky, not user-friendly) or too rigid.  
File Organizer Pro bridges the gap — it’s customizable, undo-safe, and designed for real humans who want clean folders without stress.

---


## 🙌 Contributing

Pull requests are welcome. If you have ideas (new categories, UI improvements, features), open an issue or PR.

## 👥 Contributors

- Sri Chran (Project Lead)
- Darshan (Developer)
- Harshada (UI Designer)