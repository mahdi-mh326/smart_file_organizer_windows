
import os
import queue
import threading
import tkinter as tk
import logging

from logger_config import setup_logging
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime

from organizer import Organizer, CATEGORY_MAP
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

        self.preview_var = tk.BooleanVar(value=True)
        self.date_var = tk.BooleanVar(value=True)
        self.status_var = tk.StringVar(value="Ready")

        self._build_ui()
        self._refresh_folder_label()

        self.root.after(150, self._process_events)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        logger.info("Application initialized.")
        self._log("Application started.")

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

        ttk.Button(
            folder_box,
            text="Choose folder…",
            command=self.choose_folder
        ).pack(side="right")

        options = ttk.LabelFrame(
            outer,
            text="Organization options",
            padding=12
        )
        options.pack(fill="x", pady=(0, 12))

        ttk.Checkbutton(
            options,
            text="Preview only (do not move files)",
            variable=self.preview_var
        ).grid(row=0, column=0, sticky="w", padx=(0, 24))

        ttk.Checkbutton(
            options,
            text="Create Year / Month subfolders",
            variable=self.date_var
        ).grid(row=0, column=1, sticky="w")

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

        ttk.Button(
            actions,
            text="Preview organization",
            command=lambda: self.run_organize(True)
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            actions,
            text="Organize now",
            command=lambda: self.run_organize(False)
        ).pack(side="left", padx=(0, 8))

        self.monitor_button = ttk.Button(
            actions,
            text="Start live monitoring",
            command=self.toggle_monitoring
        )
        self.monitor_button.pack(side="left", padx=(0, 8))

        ttk.Button(
            actions,
            text="Open folder",
            command=self.open_folder
        ).pack(side="left")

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

    def choose_folder(self):
        selected = filedialog.askdirectory(
            initialdir=str(self.folder),
            title="Choose folder to organize"
        )

        if not selected:
            return

        if self.watcher is not None or self.monitoring:
            if not self.stop_monitoring():
                messagebox.showwarning(
                    "Monitoring is still active",
                    "The previous folder monitor has not stopped completely. "
                    "Please try again after it has stopped."
                )
                return

        self.folder = Path(selected)
        self._refresh_folder_label()

        logger.info("Target folder changed: %s", self.folder)
        self._log(f"Target folder changed to: {self.folder}")

    def _log(self, message):
        stamp = datetime.now().strftime("%H:%M:%S")

        self.log.configure(state="normal")
        self.log.insert("end", f"[{stamp}] {message}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def run_organize(self, force_preview=False):
        if not self.folder.exists() or not self.folder.is_dir():
            logger.error("Invalid target folder: %s", self.folder)

            messagebox.showerror(
                "Folder error",
                "The selected folder does not exist."
            )
            return

        preview = force_preview or self.preview_var.get()

        if not preview:
            ok = messagebox.askyesno(
                "Confirm file move",
                f"Move files inside:\n{self.folder}\n\n"
                "Files will be moved into category folders. Continue?"
            )

            if not ok:
                logger.info("Organization cancelled by user.")
                return

        self.status_var.set("Working…")

        action = "preview" if preview else "organization"

        logger.info(
            "Starting %s. Folder: %s | By date: %s",
            action,
            self.folder,
            self.date_var.get()
        )

        self._log(
            "Starting preview..." if preview
            else "Starting organization..."
        )

        thread = threading.Thread(
            target=self._organize_worker,
            args=(preview, self.date_var.get()),
            daemon=True
        )

        thread.start()

    def _organize_worker(self, preview, by_date):
        try:
            results = self.organizer.organize(
                self.folder,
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

    def toggle_monitoring(self):
        if self.monitoring or self.watcher is not None:
            self.stop_monitoring()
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

        self.watcher = FolderWatcher(
            self.folder,
            lambda p: self.events.put(("new_file", p)),
            by_date=self.date_var.get()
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

        self.monitor_button.config(
            text="Stop live monitoring"
        )

        self.status_var.set("Live monitoring")

        logger.info("Live monitoring started: %s", self.folder)
        self._log(f"Live monitoring started: {self.folder}")

    def _cleanup_failed_watcher(self):
        if self.watcher is None:
            return True

        try:
            stopped = self.watcher.stop()

        except Exception:
            logger.exception("Failed watcher cleanup error.")

            self._log(
                "[WARNING] Could not completely stop the failed watcher."
            )

            self.status_var.set("Watcher cleanup pending")
            self.monitoring = True

            self.monitor_button.config(
                text="Stop live monitoring"
            )

            return False

        if stopped:
            self.watcher = None
            self.monitoring = False

            self.monitor_button.config(
                text="Start live monitoring"
            )

            logger.info("Failed watcher cleanup completed.")
            return True

        logger.warning("Watcher is still shutting down.")

        self._log(
            "[WARNING] Watcher is still shutting down. "
            "Its reference has been retained."
        )

        self.monitoring = True

        self.monitor_button.config(
            text="Stop live monitoring"
        )

        self.status_var.set("Watcher cleanup pending")

        return False

    def stop_monitoring(self):
        if self.watcher is not None:
            try:
                stopped = self.watcher.stop()

            except Exception:
                logger.exception("Error while stopping monitoring.")

                self._log(
                    "[ERROR] An error occurred while stopping monitoring."
                )

                self.status_var.set("Watcher shutdown error")
                self.monitoring = True

                self.monitor_button.config(
                    text="Stop live monitoring"
                )

                return False

            if not stopped:
                logger.warning("Watcher is still shutting down.")

                self._log(
                    "[WARNING] Watcher is still shutting down. "
                    "Please try stopping it again shortly."
                )

                self.status_var.set("Stopping monitoring…")
                self.monitoring = True

                self.monitor_button.config(
                    text="Stop live monitoring"
                )

                return False

            self.watcher = None

        self.monitoring = False

        self.monitor_button.config(
            text="Start live monitoring"
        )

        self.status_var.set("Ready")

        logger.info("Live monitoring stopped.")
        self._log("Live monitoring stopped.")

        return True

    def _process_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                kind = event[0]

                if kind == "result":
                    _, results, preview = event

                    for line in results["messages"]:
                        self._log(line)

                    error_count = results.get("errors", 0)

                    summary = (
                        f"Finished: {results['count']} file(s) "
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
                        results["count"],
                        error_count
                    )

                    self._log(summary)

                elif kind == "new_file":
                    path = Path(event[1])

                    try:
                        result = self.organizer.organize_one(
                            path,
                            self.folder,
                            preview=False,
                            by_date=self.date_var.get()
                        )

                        if result:
                            logger.info("Live organization result: %s", result)
                            self._log(result)

                    except PermissionError:
                        logger.exception(
                            "Permission denied for monitored file: %s",
                            path
                        )

                        self._log(
                            f"[ERROR] {path.name}: Permission denied. "
                            "Cannot access or move file."
                        )

                    except FileNotFoundError:
                        logger.exception(
                            "Monitored file not found: %s",
                            path
                        )

                        self._log(
                            f"[ERROR] {path.name}: File not found "
                            "(it may have been moved or deleted)."
                        )

                    except OSError:
                        logger.exception(
                            "OS error while organizing monitored file: %s",
                            path
                        )

                        self._log(
                            f"[ERROR] {path.name}: Unable to organize file "
                            "due to a system error."
                        )

                    except Exception:
                        logger.exception(
                            "Unexpected error for monitored file: %s",
                            path
                        )

                        self._log(
                            f"[ERROR] {path.name}: An unexpected error "
                            "occurred while organizing file."
                        )

                elif kind == "error":
                    logger.error("Background operation error: %s", event[1])

                    self._log(f"ERROR: {event[1]}")
                    self.status_var.set("Error")

        except queue.Empty:
            pass

        self.root.after(150, self._process_events)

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
        logger.info("Application shutdown requested.")

        stopped = self.stop_monitoring()

        if not stopped:
            close_anyway = messagebox.askyesno(
                "Monitoring is still stopping",
                "The folder watcher has not stopped completely.\n\n"
                "Do you still want to close the application?"
            )

            if not close_anyway:
                logger.info("Application shutdown cancelled by user.")
                return

        logger.info("Application closed.")
        self.root.destroy()


if __name__ == "__main__":
    setup_logging()

    logger.info("Starting %s", APP_TITLE)

    root = tk.Tk()
    app = OrganizerApp(root)
    root.mainloop()
