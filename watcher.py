
import logging
import threading
import time
from pathlib import Path

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


logger = logging.getLogger(__name__)


class NewFileHandler(FileSystemEventHandler):
    INITIAL_WAIT = 2.0
    STABLE_DURATION = 2.0

    def __init__(self, root, callback):
        self.root = Path(root).resolve()
        self.callback = callback

        self.pending = {}
        self.observed_sizes = {}

        self._lock = threading.Lock()

    def _add_pending(self, path):
        key = str(path)

        with self._lock:
            self.pending[key] = time.monotonic()
            self.observed_sizes.pop(key, None)

    def on_created(self, event):
        if event.is_directory:
            return

        try:
            path = Path(event.src_path)

            if path.parent.resolve() == self.root:
                self._add_pending(path)

        except OSError:
            logger.exception(
                "Error while handling file creation event"
            )

    def on_moved(self, event):
        if event.is_directory:
            return

        try:
            path = Path(event.dest_path)

            if path.parent.resolve() == self.root:
                self._add_pending(path)

        except OSError:
            logger.exception(
                "Error while handling file move event"
            )

    def _remove_pending(self, key, created_at):
        with self._lock:
            if self.pending.get(key) == created_at:
                self.pending.pop(key, None)
                self.observed_sizes.pop(key, None)

    def flush_ready(self):
        now = time.monotonic()

        with self._lock:
            candidates = list(self.pending.items())

        for key, created_at in candidates:

            if now - created_at < self.INITIAL_WAIT:
                continue

            path = Path(key)

            try:
                if not path.exists() or not path.is_file():
                    self._remove_pending(key, created_at)
                    continue

                current_size = path.stat().st_size
                current_time = time.monotonic()

                should_notify = False

                with self._lock:
                    if self.pending.get(key) != created_at:
                        continue

                    previous = self.observed_sizes.get(key)

                    if previous is None:
                        self.observed_sizes[key] = (
                            current_size,
                            current_time
                        )

                    else:
                        previous_size, stable_since = previous

                        if current_size != previous_size:
                            self.observed_sizes[key] = (
                                current_size,
                                current_time
                            )

                        elif (
                            current_time - stable_since
                            >= self.STABLE_DURATION
                        ):
                            self.pending.pop(key, None)
                            self.observed_sizes.pop(key, None)
                            should_notify = True

                if should_notify:
                    self.callback(path)

            except (PermissionError, OSError):
                logger.exception(
                    "Error while checking file readiness: %s",
                    path
                )

                with self._lock:
                    if self.pending.get(key) == created_at:
                        self.observed_sizes.pop(key, None)


class FolderWatcher:
    def __init__(self, folder, callback, by_date=True):
        self.folder = Path(folder)

        self.handler = NewFileHandler(
            self.folder,
            callback
        )

        self.observer = Observer()
        self.by_date = by_date

        self._running = False
        self._thread = None

    def is_alive(self):
        observer_alive = (
            self.observer is not None
            and self.observer.is_alive()
        )

        thread_alive = (
            self._thread is not None
            and self._thread.is_alive()
        )

        return observer_alive or thread_alive

    def start(self):
        if self._running or self.is_alive():
            return

        if self.observer is None:
            self.observer = Observer()

        try:
            self.observer.schedule(
                self.handler,
                str(self.folder),
                recursive=False
            )

            self.observer.start()
            self._running = True

            self._thread = threading.Thread(
                target=self._poll,
                daemon=True
            )

            self._thread.start()

        except Exception:
            self._running = False

            try:
                if (
                    self.observer is not None
                    and self.observer.is_alive()
                ):
                    self.observer.stop()
                    self.observer.join(timeout=3)

                if (
                    self.observer is not None
                    and not self.observer.is_alive()
                ):
                    self.observer = None

            except Exception:
                logger.exception(
                    "Error while cleaning up observer "
                    "after startup failure"
                )

            thread = self._thread

            try:
                if (
                    thread is not None
                    and thread.is_alive()
                    and thread is not threading.current_thread()
                ):
                    thread.join(timeout=3)

            except Exception:
                logger.exception(
                    "Error while cleaning up polling thread "
                    "after startup failure"
                )

            if thread is None or not thread.is_alive():
                self._thread = None

            raise

    def _poll(self):
        while self._running:
            try:
                self.handler.flush_ready()

            except Exception:
                logger.exception(
                    "Unexpected error during folder monitoring poll"
                )

            time.sleep(0.5)

    def request_stop(self):
        """Request shutdown without blocking the caller."""
        self._running = False
        if self.observer is not None:
            try:
                if self.observer.is_alive():
                    self.observer.stop()
            except Exception:
                logger.exception("Error while requesting observer shutdown")
        return not self.is_alive()

    def stop(self, timeout=3):
        """Synchronous stop helper for non-GUI callers."""
        self.request_stop()
        if self.observer is not None:
            try:
                if self.observer.is_alive():
                    self.observer.join(timeout=timeout)
                if not self.observer.is_alive():
                    self.observer = None
            except Exception:
                logger.exception("Error while joining folder observer")

        thread = self._thread
        if thread is not None:
            try:
                if thread.is_alive() and thread is not threading.current_thread():
                    thread.join(timeout=timeout)
                if not thread.is_alive():
                    self._thread = None
            except Exception:
                logger.exception("Error while joining polling thread")
        return not self.is_alive()
