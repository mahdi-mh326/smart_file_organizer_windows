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

    def _move_without_overwrite(self, source: Path, destination: Path) -> Path:
        counter = 0

        while True:
            if counter == 0:
                candidate = destination
            else:
                candidate = destination.with_name(
                    f"{destination.stem}_{counter}{destination.suffix}"
                )

            try:
                os.rename(source, candidate)
                return candidate
            except FileExistsError:
                counter += 1

    def destination_for(self, file_path: Path, root: Path, by_date: bool) -> Path:
        category = self.category_for(file_path)
        destination_dir = root / category
        if by_date:
            # Use the file's modified date; creation time is unreliable after copying.
            modified = datetime.fromtimestamp(file_path.stat().st_mtime)
            destination_dir = destination_dir / modified.strftime("%Y") / modified.strftime("%m")
        return self._safe_destination(destination_dir / file_path.name)

    def organize_one(self, file_path: Path, root: Path, preview=False, by_date=True):
        if not file_path.exists() or not file_path.is_file():
            return None
        # Only organize direct children of the selected folder; do not recurse into category folders.
        if file_path.parent.resolve() != root.resolve():
            return None
        destination = self.destination_for(file_path, root, by_date)

        if preview:
            relative = destination.relative_to(root)
            return f"[PREVIEW] {file_path.name} -> {relative}"

        destination.parent.mkdir(parents=True, exist_ok=True)

        destination = self._move_without_overwrite(
            file_path,
            destination
        )

        relative = destination.relative_to(root)
        return f"[MOVED] {destination.name} -> {relative}"

    def organize(self, root: Path, preview=False, by_date=True):
        root = Path(root)
        messages = []
        count = 0
        # Snapshot only direct files, excluding folders and their contents.
        for item in list(root.iterdir()):
            if item.is_file():
                message = self.organize_one(item, root, preview=preview, by_date=by_date)
                if message:
                    messages.append(message)
                    count += 1
        return {"count": count, "messages": messages}
