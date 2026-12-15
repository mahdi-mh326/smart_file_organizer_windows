import time
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class NewFileHandler(FileSystemEventHandler):
    def __init__(self, root, callback):
        self.root = Path(root).resolve()
        self.callback = callback
        self.pending = {}

    def on_created(self, event):
        if event.is_directory:
            return
        path = Path(event.src_path)
        if path.parent.resolve() == self.root:
            # Wait until the download/copy has finished writing.
            self.pending[str(path)] = time.time()

    def on_moved(self, event):
        if event.is_directory:
            return
        path = Path(event.dest_path)
        if path.parent.resolve() == self.root:
            self.pending[str(path)] = time.time()

    def flush_ready(self):
        now = time.time()
        for key, created_at in list(self.pending.items()):
            path = Path(key)
            if now - created_at < 2.0:
                continue
            try:
                if not path.exists() or not path.is_file():
                    self.pending.pop(key, None)
                    continue
                # Ensure size is stable before moving a partially downloaded file.
                size1 = path.stat().st_size
                time.sleep(0.25)
                if not path.exists() or path.stat().st_size != size1:
                    self.pending[key] = time.time()
                    continue
                self.pending.pop(key, None)
                self.callback(path)
            except (PermissionError, OSError):
                self.pending[key] = time.time()

class FolderWatcher:
    def __init__(self, folder, callback, by_date=True):
        self.folder = Path(folder)
        self.handler = NewFileHandler(self.folder, callback)
        self.observer = Observer()
        self.by_date = by_date
        self._running = False
        self._thread = None

    def start(self):
        self.observer.schedule(self.handler, str(self.folder), recursive=False)
        self.observer.start()
        self._running = True
        import threading
        self._thread = threading.Thread(target=self._poll, daemon=True)
        self._thread.start()

    def _poll(self):
        while self._running:
            self.handler.flush_ready()
            time.sleep(0.5)

    def stop(self):
        self._running = False
        if self.observer.is_alive():
            self.observer.stop()
            self.observer.join(timeout=3)
