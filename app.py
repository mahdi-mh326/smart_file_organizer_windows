import logging
import os
import queue
import threading
import tkinter as tk

from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from logger_config import setup_logging
from organizer import Organizer
from watcher import FolderWatcher


APP_TITLE = "Smart File Organizer"

logger = logging.getLogger(__name__)


class OrganizerApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("920x650")
        self.root.minsize(760, 540)

        self.folder = Path.home() / "Downloads"
        self.organizer = Organizer()
        self.events = queue.Queue()

        self.watcher = None
        self.monitoring = False
        self.monitor_stop_requested = False

        # Prevent manual and live organization from running simultaneously.
        self.operation_running = False
        self.deferred_files = []

        # Delay closing until an active organizer operation has finished.
        self.closing = False

        self.preview_var = tk.BooleanVar(value=True)
        self.date_var = tk.BooleanVar(value=True)
        self.status_var = tk.StringVar(value="Ready")

        self._build_ui()
        self._refresh_folder_label()

        self.root.after(150, self._process_events)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        logger.info("Application initialized.")
        self._log("Application started.")

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _build_ui(self):
        style = ttk.Style()

        try:
            style.theme_use("vista")
        except tk.TclError:
            pass

        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer)
        header.pack(fill="x")

        ttk.Label(
            header,
            text="Smart File Organizer",
            font=("Segoe UI", 21, "bold")
        ).pack(anchor="w")

        ttk.Label(
            header,
            text="Sort files by type and optionally by year/month.",
            font=("Segoe UI", 10)
        ).pack(anchor="w", pady=(3, 14))

        folder_box = ttk.LabelFrame(
            outer,
            text="Target folder",
            padding=12
        )
        folder_box.pack(fill="x", pady=(0, 12))

        self.folder_label = ttk.Label(
            folder_box,
            text="",
            wraplength=690
        )
        self.folder_label.pack(
            side="left",
            fill="x",
            expand=True
        )

        self.choose_folder_button = ttk.Button(
            folder_box,
            text="Choose folder…",
            command=self.choose_folder
        )
        self.choose_folder_button.pack(side="right")

        options = ttk.LabelFrame(
            outer,
            text="Organization options",
            padding=12
        )
        options.pack(fill="x", pady=(0, 12))

        self.preview_checkbutton = ttk.Checkbutton(
            options,
            text="Preview only (do not move files)",
            variable=self.preview_var
        )
        self.preview_checkbutton.grid(
            row=0,
            column=0,
            sticky="w",
            padx=(0, 24)
        )

        self.date_checkbutton = ttk.Checkbutton(
            options,
            text="Create Year / Month subfolders",
            variable=self.date_var
        )
        self.date_checkbutton.grid(
            row=0,
            column=1,
            sticky="w"
        )

        ttk.Label(
            options,
            text="When date folders are enabled: Category / YYYY / MM"
        ).grid(
            row=1,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(8, 0)
        )

        actions = ttk.LabelFrame(
            outer,
            text="Actions",
            padding=12
        )
        actions.pack(fill="x", pady=(0, 12))

        self.preview_button = ttk.Button(
            actions,
            text="Preview organization",
            command=lambda: self.run_organize(True)
        )
        self.preview_button.pack(side="left", padx=(0, 8))

        self.organize_button = ttk.Button(
            actions,
            text="Organize now",
            command=lambda: self.run_organize(False)
        )
        self.organize_button.pack(side="left", padx=(0, 8))

        self.monitor_button = ttk.Button(
            actions,
            text="Start live monitoring",
            command=self.toggle_monitoring
        )
        self.monitor_button.pack(side="left", padx=(0, 8))

        self.open_folder_button = ttk.Button(
            actions,
            text="Open folder",
            command=self.open_folder
        )
        self.open_folder_button.pack(side="left")

        log_frame = ttk.LabelFrame(
            outer,
            text="Activity log",
            padding=10
        )
        log_frame.pack(fill="both", expand=True)

        self.log = tk.Text(
            log_frame,
            height=14,
            wrap="word",
            state="disabled",
            font=("Consolas", 9)
        )

        scrollbar = ttk.Scrollbar(
            log_frame,
            orient="vertical",
            command=self.log.yview
        )

        self.log.configure(yscrollcommand=scrollbar.set)

        self.log.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar.pack(side="right", fill="y")

        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(10, 0))

        ttk.Label(
            footer,
            textvariable=self.status_var
        ).pack(side="left")

        ttk.Label(
            footer,
            text="Files are never deleted. Name conflicts are renamed safely.",
            foreground="#555"
        ).pack(side="right")

    def _refresh_folder_label(self):
        self.folder_label.config(text=str(self.folder))

    def _set_operation_controls(self, enabled):
        state = "normal" if enabled else "disabled"

        self.choose_folder_button.config(state=state)
        self.preview_checkbutton.config(state=state)
        self.date_checkbutton.config(state=state)
        self.preview_button.config(state=state)
        self.organize_button.config(state=state)

        # Keep the monitoring button usable so monitoring can be stopped
        # while a manual organization operation is in progress.
        if self.monitoring or self.watcher is not None:
            self.monitor_button.config(state="normal")
        else:
            self.monitor_button.config(state=state)

        self.open_folder_button.config(
            state="disabled" if self.closing else "normal"
        )

    def _set_operation_started(self, status):
        self.operation_running = True
        self._set_operation_controls(False)
        self.status_var.set(status)

    def _set_operation_finished(self):
        self.operation_running = False
        if not self.closing:
            self._set_operation_controls(True)

    # ------------------------------------------------------------------
    # General helpers
    # ------------------------------------------------------------------

    def _log(self, message):
        stamp = datetime.now().strftime("%H:%M:%S")

        self.log.configure(state="normal")
        self.log.insert("end", f"[{stamp}] {message}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def choose_folder(self):
        if self.operation_running or self.closing:
            return

        selected = filedialog.askdirectory(
            initialdir=str(self.folder),
            title="Choose folder to organize"
        )

        if not selected:
            return

        if self.watcher is not None or self.monitoring:
            self.stop_monitoring()
            messagebox.showwarning(
                "Monitoring is stopping",
                "Wait until monitoring has fully stopped, then choose the folder again."
            )
            return

        self.folder = Path(selected)
        self._refresh_folder_label()

        logger.info("Target folder changed: %s", self.folder)
        self._log(f"Target folder changed to: {self.folder}")

    # ------------------------------------------------------------------
    # Manual organization
    # ------------------------------------------------------------------

    def run_organize(self, force_preview=False):
        if self.operation_running or self.closing:
            return

        target_folder = self.folder
        by_date = self.date_var.get()
        preview = force_preview or self.preview_var.get()

        if not target_folder.exists() or not target_folder.is_dir():
            logger.error("Invalid target folder: %s", target_folder)
            messagebox.showerror(
                "Folder error",
                "The selected folder does not exist."
            )
            return

        if not preview:
            ok = messagebox.askyesno(
                "Confirm file move",
                f"Move files inside:\n{target_folder}\n\n"
                "Files will be moved into category folders. Continue?"
            )

            if not ok:
                logger.info("Organization cancelled by user.")
                return

        self._set_operation_started(
            "Preparing preview…" if preview else "Organizing files…"
        )

        action = "preview" if preview else "organization"

        logger.info(
            "Starting %s. Folder: %s | By date: %s",
            action,
            target_folder,
            by_date
        )

        self._log(
            "Starting preview..." if preview
            else "Starting organization..."
        )

        thread = threading.Thread(
            target=self._organize_worker,
            args=(target_folder, preview, by_date),
            daemon=True
        )

        try:
            thread.start()
        except RuntimeError:
            logger.exception("Could not start organization worker.")
            self._log("[ERROR] Could not start the organization worker.")
            self._set_operation_finished()
            self.status_var.set("Error")
            self._start_next_deferred_file()

    def _organize_worker(self, target_folder, preview, by_date):
        try:
            results = self.organizer.organize(
                target_folder,
                preview=preview,
                by_date=by_date
            )
            self.events.put(("result", results, preview))

        except PermissionError:
            logger.exception("Permission denied during organization.")
            self.events.put((
                "error",
                "Permission denied while accessing the target folder."
            ))

        except FileNotFoundError:
            logger.exception("Target folder not found during organization.")
            self.events.put((
                "error",
                "The target folder could not be found."
            ))

        except OSError:
            logger.exception("OS error during organization.")
            self.events.put((
                "error",
                "Unable to access the target folder due to a system error."
            ))

        except Exception:
            logger.exception("Unexpected organization error.")
            self.events.put((
                "error",
                "An unexpected error occurred while organizing files."
            ))

    # ------------------------------------------------------------------
    # Live monitoring
    # ------------------------------------------------------------------

    def toggle_monitoring(self):
        if self.closing:
            return

        if self.monitoring or self.watcher is not None:
            self.stop_monitoring()
            return

        if self.operation_running:
            return

        if not self.folder.exists() or not self.folder.is_dir():
            logger.error("Cannot monitor invalid folder: %s", self.folder)
            messagebox.showerror(
                "Folder error",
                "Choose an existing folder first."
            )
            return

        if self.preview_var.get():
            messagebox.showinfo(
                "Preview is enabled",
                "Turn off 'Preview only' before starting live monitoring. "
                "Live monitoring moves newly downloaded files automatically."
            )
            return

        if not messagebox.askyesno(
            "Enable live monitoring",
            "New files placed directly in the selected folder will be "
            "moved automatically.\n\nStart monitoring?"
        ):
            logger.info("Live monitoring cancelled by user.")
            return

        monitored_folder = self.folder
        monitored_by_date = self.date_var.get()

        # Capture the selected folder and date option in this callback.
        self.watcher = FolderWatcher(
            monitored_folder,
            lambda path, folder=monitored_folder, date=monitored_by_date:
                self.events.put(("new_file", path, folder, date)),
            by_date=monitored_by_date
        )

        try:
            self.watcher.start()

        except PermissionError:
            logger.exception("Permission denied while starting monitoring.")
            self._cleanup_failed_watcher()
            messagebox.showerror(
                "Monitoring error",
                "Permission denied while accessing the selected folder."
            )
            return

        except FileNotFoundError:
            logger.exception("Folder not found while starting monitoring.")
            self._cleanup_failed_watcher()
            messagebox.showerror(
                "Monitoring error",
                "The selected folder could not be found."
            )
            return

        except OSError:
            logger.exception("OS error while starting monitoring.")
            self._cleanup_failed_watcher()
            messagebox.showerror(
                "Monitoring error",
                "Could not start live monitoring due to a system error."
            )
            return

        except Exception:
            logger.exception("Unexpected error while starting monitoring.")
            self._cleanup_failed_watcher()
            messagebox.showerror(
                "Monitoring error",
                "An unexpected error occurred while starting monitoring."
            )
            return

        self.monitoring = True
        self.monitor_button.config(text="Stop live monitoring")
        self.status_var.set("Live monitoring")

        logger.info("Live monitoring started: %s", monitored_folder)
        self._log(f"Live monitoring started: {monitored_folder}")

    def _cleanup_failed_watcher(self):
        if self.watcher is None:
            self.monitoring = False
            self.monitor_stop_requested = False
            return True

        try:
            self.watcher.request_stop()
        except Exception:
            logger.exception("Failed watcher cleanup request.")
            self.status_var.set("Watcher shutdown error")
            return False

        self.monitor_stop_requested = True
        self.monitoring = True
        self.monitor_button.config(text="Stopping monitoring…")
        self.status_var.set("Cleaning up watcher…")
        return False

    def stop_monitoring(self):
        if self.watcher is None:
            self.monitoring = False
            self.monitor_stop_requested = False
            self.monitor_button.config(text="Start live monitoring")
            return True

        try:
            self.watcher.request_stop()
        except Exception:
            logger.exception("Error while requesting monitoring shutdown.")
            self._log("[ERROR] Could not request watcher shutdown.")
            self.status_var.set("Watcher shutdown error")
            return False

        self.monitor_stop_requested = True
        self.monitoring = True
        self.monitor_button.config(
            text="Stopping monitoring…",
            state="disabled"
        )
        self.status_var.set("Stopping monitoring…")
        logger.info("Live monitoring shutdown requested.")
        self._log("Stopping live monitoring…")
        return not self.watcher.is_alive()

    # Serialized live-file processing
    # ------------------------------------------------------------------

    def _start_next_deferred_file(self):
        if self.operation_running or self.closing:
            return

        while self.deferred_files:
            path, target_folder, by_date = self.deferred_files.pop(0)

            try:
                # It may already have been handled by the bulk operation,
                # or may have been moved/deleted by another process.
                if not path.exists() or not path.is_file():
                    continue
                if path.parent.resolve() != target_folder.resolve():
                    continue
            except OSError:
                continue

            self._set_operation_started("Organizing monitored file…")

            thread = threading.Thread(
                target=self._live_file_worker,
                args=(path, target_folder, by_date),
                daemon=True
            )

            try:
                thread.start()
            except RuntimeError:
                logger.exception("Could not start live-file worker.")
                self._log(
                    f"[ERROR] Could not start processing {path.name}."
                )
                self._set_operation_finished()
                continue

            return

        if not self.closing:
            self.status_var.set(
                "Live monitoring" if self.monitoring else "Ready"
            )

    def _live_file_worker(self, path, target_folder, by_date):
        try:
            result = self.organizer.organize_one(
                path,
                target_folder,
                preview=False,
                by_date=by_date
            )
            self.events.put(("live_result", result, path))

        except PermissionError:
            logger.exception(
                "Permission denied for monitored file: %s",
                path
            )
            self.events.put((
                "live_error",
                f"[ERROR] {path.name}: Permission denied. "
                "Cannot access or move file."
            ))

        except FileNotFoundError:
            logger.exception("Monitored file not found: %s", path)
            self.events.put((
                "live_error",
                f"[ERROR] {path.name}: File not found "
                "(it may have been moved or deleted)."
            ))

        except OSError:
            logger.exception(
                "OS error while organizing monitored file: %s",
                path
            )
            self.events.put((
                "live_error",
                f"[ERROR] {path.name}: Unable to organize file "
                "due to a system error."
            ))

        except Exception:
            logger.exception(
                "Unexpected error for monitored file: %s",
                path
            )
            self.events.put((
                "live_error",
                f"[ERROR] {path.name}: An unexpected error "
                "occurred while organizing file."
            ))

    # ------------------------------------------------------------------
    # Event processing (Tkinter main thread)
    # ------------------------------------------------------------------

    def _process_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                kind = event[0]

                if kind == "result":
                    _, results, preview = event

                    for line in results.get("messages", []):
                        self._log(line)

                    error_count = results.get("errors", 0)
                    file_count = results.get("count", 0)

                    summary = (
                        f"Finished: {file_count} file(s) "
                        f"{'would be organized' if preview else 'processed'}"
                    )

                    if error_count:
                        summary += f", {error_count} failed."
                        self.status_var.set("Completed with errors")
                    else:
                        summary += "."
                        self.status_var.set(
                            "Preview complete" if preview
                            else "Organization complete"
                        )

                    logger.info(
                        "%s completed. Files: %s | Errors: %s",
                        "Preview" if preview else "Organization",
                        file_count,
                        error_count
                    )

                    self._log(summary)
                    self._set_operation_finished()
                    self._start_next_deferred_file()

                elif kind == "new_file":
                    _, path, target_folder, by_date = event
                    path = Path(path)
                    target_folder = Path(target_folder)

                    # Queue it even when idle, so every live-file operation
                    # follows the same serialized execution path.
                    self.deferred_files.append((
                        path,
                        target_folder,
                        by_date
                    ))
                    self._start_next_deferred_file()

                elif kind == "live_result":
                    _, result, path = event

                    if result:
                        logger.info("Live organization result: %s", result)
                        self._log(result)

                    self._set_operation_finished()
                    self._start_next_deferred_file()

                elif kind == "live_error":
                    self._log(event[1])
                    self._set_operation_finished()
                    self._start_next_deferred_file()

                elif kind == "error":
                    logger.error(
                        "Background operation error: %s",
                        event[1]
                    )
                    self._log(f"ERROR: {event[1]}")
                    self.status_var.set("Error")

                    self._set_operation_finished()
                    self._start_next_deferred_file()

        except queue.Empty:
            pass

        if self.watcher is not None and self.monitor_stop_requested:
            if not self.watcher.is_alive():
                self.watcher = None
                self.monitoring = False
                self.monitor_stop_requested = False
                if not self.closing:
                    self.monitor_button.config(
                        text="Start live monitoring",
                        state="normal"
                    )
                    if not self.operation_running:
                        self.status_var.set("Ready")
                logger.info("Live monitoring stopped completely.")
                self._log("Live monitoring stopped.")

        if self.closing:
            watcher_alive = self.watcher is not None and self.watcher.is_alive()
            if not self.operation_running and not watcher_alive:
                self._finish_close()
                return

        self.root.after(150, self._process_events)

    # ------------------------------------------------------------------
    # Other actions and shutdown
    # ------------------------------------------------------------------

    def open_folder(self):
        if self.folder.exists():
            os_path = str(self.folder)

            try:
                os.startfile(os_path)
                logger.info("Opened folder: %s", self.folder)

            except AttributeError:
                messagebox.showinfo("Folder", os_path)

            except OSError:
                logger.exception("Could not open folder: %s", self.folder)
                messagebox.showerror(
                    "Folder error",
                    "Could not open the selected folder."
                )

    def _on_close(self):
        if self.closing:
            return

        if self.operation_running:
            close_anyway = messagebox.askyesno(
                "Operation in progress",
                "A file operation is still running. The application will wait "
                "for it to finish before closing. Continue?"
            )
            if not close_anyway:
                logger.info("Application shutdown cancelled by user.")
                return

        logger.info("Application shutdown requested.")
        self.closing = True
        self._set_operation_controls(False)
        self.monitor_button.config(state="disabled")
        self.status_var.set("Shutting down safely…")

        if self.watcher is not None:
            try:
                self.watcher.request_stop()
                self.monitor_stop_requested = True
            except Exception:
                logger.exception("Could not request watcher shutdown.")

        if self.operation_running:
            logger.info("Shutdown deferred until active operation completes.")


    def _finish_close(self):
        if self.operation_running:
            return
        if self.watcher is not None and self.watcher.is_alive():
            return

        self.closing = True
        logger.info("Application closed.")
        self.root.destroy()


if __name__ == "__main__":
    setup_logging()

    logger.info("Starting %s", APP_TITLE)

    root = tk.Tk()
    app = OrganizerApp(root)
    root.mainloop()
