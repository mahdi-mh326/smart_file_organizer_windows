# Smart File Organizer

A lightweight Windows desktop utility built with Python and Tkinter that organizes files in a selected folder by file type and optionally by modification year and month.

## Overview

Smart File Organizer helps keep cluttered directories—such as your Windows `Downloads` folder—tidy without deleting any files. You can preview planned changes before moving anything, run one-click manual organization, or enable live monitoring to sort newly added files automatically.

> **Status:** Early-stage personal desktop utility. Preview your changes first and keep backups of important files.

---

## Key Features

- **Native Windows GUI:** Built with Python `tkinter` and `ttk` (uses the `vista` theme when available).
- **Preview Mode:** Simulates organization and logs every planned move (`[PREVIEW]`) without touching any files.
- **Manual Organization:** Organizes top-level files in the selected folder on demand after explicit confirmation.
- **Optional Live Monitoring:** Watches the top level of the selected folder using `watchdog` and automatically organizes newly created or renamed/moved files.
- **Date-Based Subfolders:** Optional `Category/YYYY/MM` folder layout based on each file's last-modified timestamp.
- **Safe Collision Handling:** Never overwrites existing files; conflicting filenames are renamed automatically (e.g., `report_1.pdf`, `report_2.pdf`).
- **Non-Destructive & Non-Recursive:** Never deletes files and never recurses into existing subfolders or category folders.

---

## Technology Stack

- **Language:** Python 3.10+
- **GUI:** Tkinter (`tkinter`, `tkinter.ttk`)
- **File System Monitoring:** [Watchdog](https://pypi.org/project/watchdog/)
- **File & Path Operations:** Python Standard Library (`pathlib`, `shutil`, `os`, `queue`, `threading`)

---

## Supported Operating System

- **Windows 11** (primary target; also compatible with Windows 10)

> Note: The **Open folder** button uses `os.startfile()`, which is Windows-specific.

---

## Screenshots

Screenshots will be placed in the `screenshots/` directory:

- `screenshots/main-window.png` — Main application window *(placeholder)*
- `screenshots/preview-mode.png` — Preview mode activity log *(placeholder)*

---

## Project Structure

```text
smart-file-organizer/
│
├── app.py               # Tkinter GUI application entry point
├── organizer.py         # Core file categorization and moving logic
├── watcher.py           # Watchdog-based real-time folder monitoring
├── requirements.txt     # Third-party Python dependencies
├── README.md            # Project documentation
├── LICENSE              # MIT License
├── .gitignore           # Git ignore rules
│
├── assets/              # Application assets (icons, etc.)
│   └── .gitkeep
│
├── screenshots/         # UI screenshots for documentation
│   └── .gitkeep
│
└── tests/               # Automated tests (to be added)
    └── .gitkeep
```

---

## Prerequisites

- **Windows 11** (or Windows 10)
- **Python 3.10 or newer** installed from [python.org](https://www.python.org/downloads/)
  - Ensure **Tcl/Tk and IDLE** (Tkinter) is enabled during Python installation (included by default in standard Windows installers).
  - Ensure `py` or `python` and `pip` are available in your terminal.

---

## Installation

### 1. Clone the Repository

```powershell
git clone https://github.com/<your-username>/smart-file-organizer.git
cd smart-file-organizer
```

### 2. Create and Activate a Virtual Environment

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution, you can either run:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

or activate using Command Prompt (`cmd.exe`):

```cmd
.venv\Scripts\activate.bat
```

### 3. Install Dependencies

```powershell
py -m pip install -r requirements.txt
```

---

## Running the Application

With the virtual environment activated, run:

```powershell
py app.py
```

By default, the target folder is set to your user `Downloads` directory (`%USERPROFILE%\Downloads`). You can select any folder using **Choose folder…**.

---

## Usage Guide

### 1. Preview Mode (Recommended First Step)

1. Keep **Preview only (do not move files)** checked (enabled by default).
2. Confirm the **Target folder** or click **Choose folder…** to select one.
3. Choose whether **Create Year / Month subfolders** should be enabled.
4. Click **Preview organization**.
5. Review the **Activity log** to see every `[PREVIEW] filename -> destination` entry without moving any files.

### 2. Manual Organization

1. Uncheck **Preview only (do not move files)**.
2. Click **Organize now**.
3. Confirm the dialog prompt.
4. Watch the **Activity log** for `[MOVED]` entries and the final summary count.

### 3. Real-Time Monitoring

1. Uncheck **Preview only (do not move files)** (live monitoring always moves files and cannot start while Preview mode is enabled).
2. Click **Start live monitoring** and confirm the prompt.
3. Any new file placed directly in the target folder (or renamed there after a browser download finishes) will be organized automatically.
4. Click **Stop live monitoring** when finished, or close the window to stop the watcher cleanly.

---

## Folder Organization Examples

### With Year / Month Subfolders Enabled (`Category / YYYY / MM`)

```text
Downloads/
├── Photos/
│   └── 2026/
│       └── 12/
│           └── vacation.jpg
├── Documents/
│   └── 2026/
│       └── 12/
│           └── invoice.pdf
├── Archives/
│   └── 2026/
│       └── 12/
│           └── backup.zip
└── Others/
    └── 2026/
        └── 12/
            └── notes.xyz
```

### With Year / Month Subfolders Disabled (`Category`)

```text
Downloads/
├── Photos/
│   └── vacation.jpg
├── Documents/
│   └── invoice.pdf
├── Archives/
│   └── backup.zip
└── Others/
    └── notes.xyz
```

---

## Supported File Categories

Files are categorized by their lowercase file extension:

| Category | Extensions |
| :--- | :--- |
| **Photos** | `.jpg`, `.jpeg`, `.png`, `.gif`, `.webp`, `.bmp`, `.svg`, `.heic`, `.tif`, `.tiff`, `.raw` |
| **Videos** | `.mp4`, `.mkv`, `.avi`, `.mov`, `.wmv`, `.webm`, `.flv`, `.m4v`, `.mpeg`, `.mpg` |
| **Documents** | `.pdf`, `.doc`, `.docx`, `.txt`, `.rtf`, `.odt`, `.md` |
| **Spreadsheets** | `.xls`, `.xlsx`, `.csv`, `.ods` |
| **Presentations** | `.ppt`, `.pptx`, `.odp`, `.key` |
| **Audio** | `.mp3`, `.wav`, `.flac`, `.aac`, `.m4a`, `.ogg`, `.wma`, `.aiff` |
| **Archives** | `.zip`, `.rar`, `.7z`, `.tar`, `.gz`, `.bz2` |
| **Software** | `.exe`, `.msi`, `.apk`, `.iso`, `.dmg`, `.deb` |
| **Code** | `.py`, `.js`, `.jsx`, `.ts`, `.tsx`, `.html`, `.css`, `.json`, `.java`, `.c`, `.cpp`, `.cs`, `.php`, `.sql` |
| **Others** | Any file whose extension does not match the categories above |

---

## Safety Considerations

- **Files are moved, not copied.** Always run **Preview organization** first and maintain backups of important data.
- **No deletion:** The application never deletes files.
- **Collision protection:** If a file with the same name already exists at the destination, it is renamed safely with a numeric suffix (`file_1.ext`, `file_2.ext`, etc.).
- **Top-level only:** Existing subfolders and previously organized category folders are never scanned or modified.
- **Confirmation prompts:** Both manual organization and live monitoring require explicit confirmation before moving files.

---

## Known Limitations

- **Modification time for date sorting:** When **Create Year / Month subfolders** is enabled, the folder date is determined by the file's last-modified timestamp (`st_mtime`), not EXIF photo capture metadata or file creation time.
- **Extension-based classification:** The app classifies files strictly by extension and does not inspect file contents.
- **Live monitoring scope:** Watchdog monitors only the top level of the selected folder (`recursive=False`). Files added inside subfolders are ignored.
- **Live monitoring delay & stability check:** Newly created or renamed files wait at least 2 seconds and undergo a 0.25-second file-size stability check before being moved, to avoid interrupting active browser downloads. Files locked by another process are retried on subsequent polls.
- **No undo button:** File moves cannot be automatically reverted from within the GUI.
- **No automated test suite yet:** The `tests/` directory is currently a placeholder; the application has not yet been covered by automated unit or integration tests.

---

## Troubleshooting

- **`ModuleNotFoundError: No module named 'watchdog'`:** Ensure your virtual environment is activated and run `py -m pip install -r requirements.txt`.
- **`ModuleNotFoundError: No module named 'tkinter'`:** Reinstall Python from [python.org](https://www.python.org/downloads/) and make sure **tcl/tk and IDLE** is selected in the installer options.
- **Files are not moved during live monitoring:**
  - Verify that **Preview only** is unchecked and live monitoring is active.
  - Ensure the file is placed directly in the selected folder (not inside a subfolder).
  - If a file is still open or locked by another program, Smart File Organizer will wait until it is released.
- **Default Downloads folder not found:** If your Windows `Downloads` folder was relocated to another drive, click **Choose folder…** to select it manually.

---

## Contributing

Contributions, bug reports, and suggestions are welcome:

1. Fork the repository.
2. Create a feature branch (`git checkout -b feature/your-feature`).
3. Make your changes and test them safely on a sample folder (never test on live personal data).
4. Commit your changes with a clear message and open a Pull Request.

---

## License

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for details.

---

## Author

**Md. Mahdi Hasan**
