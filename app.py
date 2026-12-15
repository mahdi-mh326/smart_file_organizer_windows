import os
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime
from organizer import Organizer, CATEGORY_MAP
from watcher import FolderWatcher

APP_TITLE = "Smart File Organizer"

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
        ttk.Label(header, text="Smart File Organizer", font=("Segoe UI", 21, "bold")).pack(anchor="w")
        ttk.Label(header, text="Sort files by type and optionally by year/month.",
                  font=("Segoe UI", 10)).pack(anchor="w", pady=(3, 14))

        folder_box = ttk.LabelFrame(outer, text="Target folder", padding=12)
        folder_box.pack(fill="x", pady=(0, 12))
        self.folder_label = ttk.Label(folder_box, text="", wraplength=690)
        self.folder_label.pack(side="left", fill="x", expand=True)
        ttk.Button(folder_box, text="Choose folder…", command=self.choose_folder).pack(side="right")

        options = ttk.LabelFrame(outer, text="Organization options", padding=12)
        options.pack(fill="x", pady=(0, 12))
        ttk.Checkbutton(options, text="Preview only (do not move files)", variable=self.preview_var).grid(row=0, column=0, sticky="w", padx=(0, 24))
        ttk.Checkbutton(options, text="Create Year / Month subfolders", variable=self.date_var).grid(row=0, column=1, sticky="w")
        ttk.Label(options, text="When date folders are enabled: Category / YYYY / MM").grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))

        actions = ttk.LabelFrame(outer, text="Actions", padding=12)
        actions.pack(fill="x", pady=(0, 12))
        ttk.Button(actions, text="Preview organization", command=lambda: self.run_organize(True)).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Organize now", command=lambda: self.run_organize(False)).pack(side="left", padx=(0, 8))
        self.monitor_button = ttk.Button(actions, text="Start live monitoring", command=self.toggle_monitoring)
        self.monitor_button.pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Open folder", command=self.open_folder).pack(side="left")

        log_frame = ttk.LabelFrame(outer, text="Activity log", padding=10)
        log_frame.pack(fill="both", expand=True)
        self.log = tk.Text(log_frame, height=14, wrap="word", state="disabled", font=("Consolas", 9))
        scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log.yview)
        self.log.configure(yscrollcommand=scrollbar.set)
        self.log.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(10, 0))
        ttk.Label(footer, textvariable=self.status_var).pack(side="left")
        ttk.Label(footer, text="Files are never deleted. Name conflicts are renamed safely.",
                  foreground="#555").pack(side="right")

    def _refresh_folder_label(self):
        self.folder_label.config(text=str(self.folder))

    def choose_folder(self):
        selected = filedialog.askdirectory(initialdir=str(self.folder), title="Choose folder to organize")
        if selected:
            if self.monitoring:
                self.stop_monitoring()
            self.folder = Path(selected)
            self._refresh_folder_label()
            self._log(f"Target folder changed to: {self.folder}")

    def _log(self, message):
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log.configure(state="normal")
        self.log.insert("end", f"[{stamp}] {message}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def run_organize(self, force_preview=False):
        if not self.folder.exists() or not self.folder.is_dir():
            messagebox.showerror("Folder error", "The selected folder does not exist.")
            return
        preview = force_preview or self.preview_var.get()
        if not preview:
            ok = messagebox.askyesno(
                "Confirm file move",
                f"Move files inside:\n{self.folder}\n\nFiles will be moved into category folders. Continue?"
            )
            if not ok:
                return
        self.status_var.set("Working…")
        self._log("Starting preview…" if preview else "Starting organization…")
        thread = threading.Thread(
            target=self._organize_worker,
            args=(preview, self.date_var.get()),
            daemon=True
        )
        thread.start()

    def _organize_worker(self, preview, by_date):
        try:
            results = self.organizer.organize(self.folder, preview=preview, by_date=by_date)
            self.events.put(("result", results, preview))
        except Exception as exc:
            self.events.put(("error", str(exc)))

    def toggle_monitoring(self):
        if self.monitoring:
            self.stop_monitoring()
        else:
            if not self.folder.exists():
                messagebox.showerror("Folder error", "Choose an existing folder first.")
                return
            # Live mode always moves files. Require explicit confirmation.
            if self.preview_var.get():
                messagebox.showinfo(
                    "Preview is enabled",
                    "Turn off 'Preview only' before starting live monitoring. "
                    "Live monitoring moves newly downloaded files automatically."
                )
                return
            if not messagebox.askyesno(
                "Enable live monitoring",
                "New files placed directly in the selected folder will be moved automatically.\n\nStart monitoring?"
            ):
                return
            self.watcher = FolderWatcher(
                self.folder,
                lambda p: self.events.put(("new_file", p)),
                by_date=self.date_var.get()
            )
            self.watcher.start()
            self.monitoring = True
            self.monitor_button.config(text="Stop live monitoring")
            self.status_var.set("Live monitoring")
            self._log(f"Live monitoring started: {self.folder}")

    def stop_monitoring(self):
        if self.watcher:
            self.watcher.stop()
            self.watcher = None
        self.monitoring = False
        self.monitor_button.config(text="Start live monitoring")
        self.status_var.set("Ready")
        self._log("Live monitoring stopped.")

    def _process_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                kind = event[0]
                if kind == "result":
                    _, results, preview = event
                    for line in results["messages"]:
                        self._log(line)
                    self._log(
                        f"Finished: {results['count']} file(s) "
                        f"{'would be organized' if preview else 'processed'}."
                    )
                    self.status_var.set("Preview complete" if preview else "Organization complete")
                elif kind == "new_file":
                    path = Path(event[1])
                    try:
                        result = self.organizer.organize_one(
                            path, self.folder, preview=False, by_date=self.date_var.get()
                        )
                        if result:
                            self._log(result)
                    except Exception as exc:
                        self._log(f"Could not organize {path.name}: {exc}")
                elif kind == "error":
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
            except AttributeError:
                messagebox.showinfo("Folder", os_path)

    def _on_close(self):
        self.stop_monitoring()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = OrganizerApp(root)
    root.mainloop()
