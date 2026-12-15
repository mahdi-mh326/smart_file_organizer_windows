from pathlib import Path
from datetime import datetime
import os

CATEGORY_MAP = {
    "Photos": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".heic", ".tif", ".tiff", ".raw"},
    "Videos": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".flv", ".m4v", ".mpeg", ".mpg"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".md"},
    "Spreadsheets": {".xls", ".xlsx", ".csv", ".ods"},
    "Presentations": {".ppt", ".pptx", ".odp", ".key"},
    "Audio": {".mp3", ".wav", ".flac", ".aac", ".m4a", ".ogg", ".wma", ".aiff"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2"},
    "Software": {".exe", ".msi", ".apk", ".iso", ".dmg", ".deb"},
    "Code": {".py", ".js", ".jsx", ".ts", ".tsx", ".html", ".css", ".json", ".java", ".c", ".cpp", ".cs", ".php", ".sql"},
}

class Organizer:
    def category_for(self, path: Path) -> str:
        extension = path.suffix.lower()
        for category, extensions in CATEGORY_MAP.items():
            if extension in extensions:
                return category
        return "Others"

    def _safe_destination(self, destination: Path) -> Path:
        if not destination.exists():
            return destination
        counter = 1
        while True:
            candidate = destination.with_name(
                f"{destination.stem}_{counter}{destination.suffix}"
            )
            if not candidate.exists():
                return candidate
            counter += 1

    def _format_error(self, file_path: Path, exc: Exception, action: str = "organize") -> str:
        name = file_path.name
        if isinstance(exc, FileNotFoundError):
            return f"[ERROR] {name}: File not found (it may have been moved or deleted)."
        if isinstance(exc, FileExistsError):
            if action == "create_dir":
                return f"[ERROR] {name}: Could not create destination folder because a file with that name already exists."
            return f"[ERROR] {name}: Destination file already exists."
        if isinstance(exc, PermissionError):
            winerror = getattr(exc, "winerror", None)
            msg_lower = str(exc).lower()
            if winerror in (32, 33) or "being used by another process" in msg_lower or "locked" in msg_lower:
                return f"[ERROR] {name}: File is currently in use or locked by another program."
            if action == "create_dir":
                return f"[ERROR] {name}: Permission denied while creating destination folder."
            return f"[ERROR] {name}: Permission denied. Cannot access or move file."
        if isinstance(exc, OSError):
            if action == "create_dir":
                return f"[ERROR] {name}: Failed to create destination folder."
            return f"[ERROR] {name}: Unable to complete file operation due to a system error."
        if isinstance(exc, ValueError):
            return f"[ERROR] {name}: Unable to determine destination path."
        return f"[ERROR] {name}: Unexpected error."

    def _move_without_overwrite(self, source: Path, destination: Path, max_attempts: int = 1000) -> Path:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        for attempt in range(max_attempts):
            if attempt == 0:
                candidate = destination
            else:
                candidate = destination.with_name(
                    f"{destination.stem}_{attempt}{destination.suffix}"
                )

            try:
                os.rename(source, candidate)
                return candidate
            except FileExistsError:
                continue

        raise FileExistsError(f"Destination file already exists: {destination.name}")

    def destination_for(self, file_path: Path, root: Path, by_date: bool) -> Path:
        category = self.category_for(file_path)
        destination_dir = root / category
        if by_date:
            # Use the file's modified date; creation time is unreliable after copying.
            modified = datetime.fromtimestamp(file_path.stat().st_mtime)
            destination_dir = destination_dir / modified.strftime("%Y") / modified.strftime("%m")
        return self._safe_destination(destination_dir / file_path.name)

    def organize_one(self, file_path: Path, root: Path, preview=False, by_date=True):
        file_path = Path(file_path)
        root = Path(root)

        try:
            if not file_path.exists() or not file_path.is_file():
                return None
            # Only organize direct children of the selected folder; do not recurse into category folders.
            if file_path.parent.resolve() != root.resolve():
                return None
            destination = self.destination_for(file_path, root, by_date)
        except (PermissionError, FileNotFoundError, FileExistsError, OSError) as exc:
            return self._format_error(file_path, exc)

        if preview:
            try:
                relative = destination.relative_to(root)
                return f"[PREVIEW] {file_path.name} -> {relative}"
            except (ValueError, OSError) as exc:
                return self._format_error(file_path, exc)

        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
        except (PermissionError, FileExistsError, OSError) as exc:
            return self._format_error(file_path, exc, action="create_dir")

        try:
            destination = self._move_without_overwrite(
                file_path,
                destination
            )
        except (PermissionError, FileNotFoundError, FileExistsError, OSError) as exc:
            return self._format_error(file_path, exc)

        try:
            relative = destination.relative_to(root)
        except (ValueError, OSError):
            # File has already been moved; fall back to full destination path.
            relative = destination
        return f"[MOVED] {destination.name} -> {relative}"

    def organize(self, root: Path, preview=False, by_date=True):
        root = Path(root)
        messages = []
        count = 0
        errors = 0

        try:
            items = list(root.iterdir())
        except PermissionError:
            folder_name = root.name or str(root)
            return {
                "count": 0,
                "errors": 1,
                "messages": [f"[ERROR] {folder_name}: Permission denied while accessing the target folder."],
            }
        except FileNotFoundError:
            folder_name = root.name or str(root)
            return {
                "count": 0,
                "errors": 1,
                "messages": [f"[ERROR] {folder_name}: Target folder not found."],
            }
        except OSError:
            folder_name = root.name or str(root)
            return {
                "count": 0,
                "errors": 1,
                "messages": [f"[ERROR] {folder_name}: Unable to access the target folder."],
            }

        # Snapshot only direct files, excluding folders and their contents.
        for item in items:
            try:
                is_file = item.is_file()
            except (PermissionError, OSError) as exc:
                messages.append(self._format_error(item, exc))
                errors += 1
                continue

            if is_file:
                message = self.organize_one(item, root, preview=preview, by_date=by_date)
                if message:
                    messages.append(message)
                    if message.startswith("[ERROR]"):
                        errors += 1
                    else:
                        count += 1
        return {"count": count, "errors": errors, "messages": messages}
