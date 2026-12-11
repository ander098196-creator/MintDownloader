#!/usr/bin/env python3
"""MintDownloader - lightweight graphical front end for yt-dlp."""
import os
import re
import shutil
import subprocess
import threading
import json
import queue
import platform
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from urllib.parse import urlparse

APP_NAME = "MintDownloader"
APP_VERSION = "1.9.1"


def find_ytdlp():
    # Prefer the standalone binary installed in /usr/local/bin on Linux.
    candidates = [
        str(Path.home() / ".local" / "bin" / "yt-dlp"),
        "/usr/local/bin/yt-dlp",
        shutil.which("yt-dlp"),
        shutil.which("yt-dlp.exe"),
        "/usr/bin/yt-dlp",
    ]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


class MintDownloader:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("780x730")
        self.root.minsize(700, 650)
        self.root.configure(bg="#171923")

        self.ytdlp = find_ytdlp()
        self.settings_file = Path.home() / ".config" / "mintdownloader" / "settings.json"
        default_destination = Path.home() / "Videos" / APP_NAME
        self.destination = self._load_destination(default_destination)
        self.compatibility = tk.StringVar(value="Adaptativo")
        # Initialize every Tk variable before restoring saved preferences.
        # In 1.9, restoring "quality" happened before self.quality existed.
        self.quality = tk.StringVar(value="480p")
        try:
            saved_settings = json.loads(self.settings_file.read_text(encoding="utf-8")) if self.settings_file.exists() else {}
            saved_profile = saved_settings.get("compatibility", "Adaptativo") if isinstance(saved_settings, dict) else "Adaptativo"
            if saved_profile in ("Adaptativo", "Compatibilidad", "Original"):
                self.compatibility.set(saved_profile)
            saved_quality = saved_settings.get("quality", "480p") if isinstance(saved_settings, dict) else "480p"
            if saved_quality in ("Mejor disponible", "1080p", "720p", "480p", "360p"):
                self.quality.set(saved_quality)
        except (OSError, json.JSONDecodeError, AttributeError, TypeError, UnicodeError):
            # A damaged or outdated settings file must not prevent startup.
            self.compatibility.set("Adaptativo")
            self.quality.set("480p")
        self.destination.mkdir(parents=True, exist_ok=True)
        self.kind = tk.StringVar(value="video")
        self.download_scope = tk.StringVar(value="single")
        self.hardware_summary = self._detect_hardware()
        self.status = tk.StringVar(value="Listo para descargar")
        self.busy = False
        self.process = None
        self.process_lock = threading.Lock()
        self.output_queue = queue.Queue()
        self.current_url = ""
        self.cancel_requested = False
        self.download_queue = []
        self.queue_active = False
        self.queue_completed = 0
        self.queue_total = 0
        self.history_file = Path.home() / ".local" / "share" / "mintdownloader" / "history.json"
        self.history_file.parent.mkdir(parents=True, exist_ok=True)

        self._style()
        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(100, self._drain_output_queue)

        if not self.ytdlp:
            self.set_status("No encontré yt-dlp. Instalalo o agregalo al PATH.")
            messagebox.showwarning(
                APP_NAME,
                "No encontré yt-dlp en este equipo.\n"
                "En Linux, comprobá que /usr/local/bin/yt-dlp exista."
            )

    def _load_destination(self, default_destination):
        """Restore the last selected folder when it is still available."""
        try:
            if self.settings_file.exists():
                settings = json.loads(self.settings_file.read_text(encoding="utf-8"))
                saved_path = settings.get("destination") if isinstance(settings, dict) else None
                if saved_path:
                    candidate = Path(saved_path).expanduser()
                    # Do not silently create a missing mount point (for example, a
                    # USB drive that is currently disconnected).
                    if candidate.is_dir():
                        return candidate
        except (OSError, json.JSONDecodeError, TypeError, ValueError, UnicodeError):
            pass
        return default_destination

    def _detect_hardware(self):
        """Read basic local hardware information without requiring extra packages."""
        cpu_name = platform.processor() or ""
        if not cpu_name:
            try:
                with open("/proc/cpuinfo", "r", encoding="utf-8") as info:
                    for line in info:
                        if line.lower().startswith("model name"):
                            cpu_name = line.split(":", 1)[1].strip()
                            break
            except OSError:
                pass
        cpu_name = cpu_name or "CPU no identificado"
        logical_cpus = os.cpu_count() or 1
        ram_gb = None
        try:
            with open("/proc/meminfo", "r", encoding="utf-8") as info:
                for line in info:
                    if line.startswith("MemTotal:"):
                        ram_gb = int(line.split()[1]) / 1024 / 1024
                        break
        except (OSError, ValueError, IndexError):
            pass
        if ram_gb is not None:
            return f"Equipo detectado: {cpu_name} · {logical_cpus} hilos · {ram_gb:.1f} GB RAM"
        return f"Equipo detectado: {cpu_name} · {logical_cpus} hilos"

    def _save_settings(self):
        """Persist user preferences safely so the folder survives restarts."""
        try:
            self.settings_file.parent.mkdir(parents=True, exist_ok=True)
            temporary_file = self.settings_file.with_suffix(".tmp")
            temporary_file.write_text(
                json.dumps({
                    "destination": str(self.destination),
                    "compatibility": self.compatibility.get(),
                    "quality": self.quality.get(),
                }, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            temporary_file.replace(self.settings_file)
        except OSError as exc:
            self._append_log(f"\nNo se pudo guardar la carpeta preferida: {exc}\n")

    def _style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Mint.Horizontal.TProgressbar",
            troughcolor="#303443",
            background="#45c486",
            bordercolor="#303443",
            lightcolor="#45c486",
            darkcolor="#45c486",
        )

    def _label(self, parent, text, size=10, color="#cbd2e1", weight="normal"):
        return tk.Label(
            parent, text=text, bg=parent.cget("bg"), fg=color,
            font=("DejaVu Sans", size, weight)
        )

    def _build(self):
        outer = tk.Frame(self.root, bg="#171923", padx=24, pady=20)
        outer.pack(fill="both", expand=True)

        header = tk.Frame(outer, bg="#171923")
        header.pack(fill="x")
        tk.Label(
            header, text="⬇  MintDownloader", bg="#171923", fg="#f4f6fb",
            font=("DejaVu Sans", 22, "bold")
        ).pack(anchor="w")
        self._label(
            header, f"Descargador para sitios compatibles con yt-dlp  ·  v{APP_VERSION}",
            9, "#9aa4b8"
        ).pack(anchor="w", pady=(4, 18))

        self._label(outer, "ENLACE DEL VIDEO", 9, "#9aa4b8", "bold").pack(anchor="w")
        urlrow = tk.Frame(outer, bg="#171923")
        urlrow.pack(fill="x", pady=(7, 18))
        self.url_entry = tk.Entry(
            urlrow, bg="#252a38", fg="#f4f6fb", insertbackground="#ffffff",
            relief="flat", font=("DejaVu Sans", 11)
        )
        self.url_entry.pack(side="left", fill="x", expand=True, ipady=11, padx=(0, 8))
        self._button(urlrow, "Pegar enlace", self.paste_link, "#39445a").pack(side="right")

        scope_row = tk.Frame(outer, bg="#171923")
        scope_row.pack(fill="x", pady=(0, 12))
        self._label(scope_row, "ALCANCE", 9, "#9aa4b8", "bold").pack(side="left", padx=(0, 14))
        for label, value in (("Video individual", "single"), ("Lista completa", "playlist")):
            tk.Radiobutton(
                scope_row, text=label, variable=self.download_scope, value=value,
                bg="#171923", fg="#f4f6fb", selectcolor="#30394b",
                activebackground="#171923", activeforeground="#ffffff",
                font=("DejaVu Sans", 9)
            ).pack(side="left", padx=(0, 18))

        queue_panel = tk.Frame(outer, bg="#202534", padx=12, pady=9)
        queue_panel.pack(fill="x", pady=(0, 12))
        queue_top = tk.Frame(queue_panel, bg="#202534")
        queue_top.pack(fill="x")
        self._label(queue_top, "COLA DE DESCARGAS", 9, "#9aa4b8", "bold").pack(side="left")
        self.queue_count = self._label(queue_top, "0 enlaces", 8, "#9aa4b8")
        self.queue_count.pack(side="right")
        self.queue_list = tk.Listbox(
            queue_panel, height=3, bg="#10131b", fg="#cbd2e1",
            selectbackground="#25875d", relief="flat",
            font=("DejaVu Sans", 8), activestyle="none"
        )
        self.queue_list.pack(fill="x", pady=(6, 7))
        queue_buttons = tk.Frame(queue_panel, bg="#202534")
        queue_buttons.pack(fill="x")
        self._button(queue_buttons, "AÑADIR ENLACE", self.add_to_queue, "#39445a").pack(side="left")
        self._button(queue_buttons, "QUITAR SELECCIÓN", self.remove_from_queue, "#39445a").pack(side="left", padx=6)
        self._button(queue_buttons, "VACIAR", self.clear_queue, "#39445a").pack(side="left")
        self._button(queue_buttons, "INICIAR COLA", self.start_queue, "#25875d").pack(side="right")

        options = tk.Frame(outer, bg="#202534", padx=16, pady=14)
        options.pack(fill="x", pady=(0, 16))
        self._label(options, "TIPO DE DESCARGA", 9, "#9aa4b8", "bold").pack(anchor="w")
        radio_row = tk.Frame(options, bg="#202534")
        radio_row.pack(anchor="w", pady=(8, 12))
        for label, value in (("Video", "video"), ("Solo audio MP3", "audio")):
            tk.Radiobutton(
                radio_row, text=label, variable=self.kind, value=value,
                bg="#202534", fg="#f4f6fb", selectcolor="#30394b",
                activebackground="#202534", activeforeground="#ffffff",
                font=("DejaVu Sans", 10)
            ).pack(side="left", padx=(0, 22))

        quality_row = tk.Frame(options, bg="#202534")
        quality_row.pack(fill="x")
        self._label(quality_row, "Calidad de video", 9, "#cbd2e1").pack(side="left")
        self.quality_box = ttk.Combobox(
            quality_row, textvariable=self.quality, state="readonly",
            values=("Mejor disponible", "1080p", "720p", "480p", "360p"),
            width=22
        )
        self.quality_box.pack(side="right")
        profile_row = tk.Frame(options, bg="#202534")
        profile_row.pack(fill="x", pady=(12, 0))
        self._label(profile_row, "PERFIL DE COMPATIBILIDAD", 9, "#cbd2e1").pack(side="left")
        self.profile_box = ttk.Combobox(
            profile_row, textvariable=self.compatibility, state="readonly",
            values=("Adaptativo", "Compatibilidad", "Original"), width=22
        )
        self.profile_box.pack(side="right")
        self.profile_box.bind("<<ComboboxSelected>>", lambda _event: self._save_settings())
        self.quality_box.bind("<<ComboboxSelected>>", lambda _event: self._save_settings())
        self._label(options, self.hardware_summary, 8, "#9aa4b8").pack(anchor="w", pady=(8, 0))
        self.kind.trace_add("write", self._toggle_quality)

        folderrow = tk.Frame(outer, bg="#171923")
        folderrow.pack(fill="x", pady=(0, 16))
        self._label(folderrow, "GUARDAR EN", 9, "#9aa4b8", "bold").pack(anchor="w")
        self.folder_label = self._label(folderrow, str(self.destination), 9, "#cbd2e1")
        self.folder_label.pack(side="left", pady=(7, 0))
        self._button(folderrow, "Cambiar carpeta", self.choose_folder, "#39445a").pack(side="right", pady=(2, 0))

        actionrow = tk.Frame(outer, bg="#171923")
        actionrow.pack(fill="x", pady=(0, 14))
        self.download_button = self._button(
            actionrow, "⬇  DESCARGAR", self.start_download, "#25875d"
        )
        self.download_button.pack(side="left", fill="x", expand=True, ipady=8)
        self.cancel_button = self._button(actionrow, "CANCELAR", self.cancel_download, "#8b3945")
        self.cancel_button.pack(side="left", padx=(8, 0), ipady=8)
        self.cancel_button.configure(state="disabled")
        self._button(actionrow, "HISTORIAL", self.show_history, "#39445a").pack(side="left", padx=(8, 0), ipady=8)

        self.progress = ttk.Progressbar(
            outer, style="Mint.Horizontal.TProgressbar", mode="determinate", maximum=100
        )
        self.progress.pack(fill="x")
        self.status_label = tk.Label(
            outer, textvariable=self.status, bg="#171923", fg="#aeb8ca",
            font=("DejaVu Sans", 9), anchor="w"
        )
        self.status_label.pack(fill="x", pady=(7, 10))

        self.log = tk.Text(
            outer, height=8, bg="#10131b", fg="#cbd2e1",
            insertbackground="#ffffff", relief="flat", wrap="word",
            font=("DejaVu Sans Mono", 8), state="disabled"
        )
        self.log.pack(fill="both", expand=True)
        self._append_log("Listo. Pegá un enlace para comenzar.\n")

        footer = self._label(
            outer,
            "Usá descargas solo cuando tengas permiso y respetá las reglas del sitio.",
            8, "#788399"
        )
        footer.pack(anchor="w", pady=(10, 0))

    def _button(self, parent, text, command, color):
        return tk.Button(
            parent, text=text, command=command, bg=color, fg="#ffffff",
            activebackground=color, activeforeground="#ffffff",
            relief="flat", bd=0, padx=14, pady=9,
            font=("DejaVu Sans", 9, "bold"), cursor="hand2"
        )

    def _on_close(self):
        if self.busy:
            if not messagebox.askyesno(APP_NAME, "Hay una descarga en curso. ¿Cancelar y salir?"):
                return
            self.cancel_download()
            self.root.after(500, self.root.destroy)
        else:
            self.root.destroy()

    def _toggle_quality(self, *_):
        state = "readonly" if self.kind.get() == "video" else "disabled"
        self.quality_box.configure(state=state)

    def paste_link(self):
        try:
            value = self.root.clipboard_get()
            self.url_entry.delete(0, "end")
            self.url_entry.insert(0, value.strip())
            self.set_status("Enlace pegado.")
        except tk.TclError:
            self.set_status("El portapapeles está vacío.")

    def _valid_url(self, url):
        try:
            parsed = urlparse(url)
            return parsed.scheme.lower() in ("http", "https") and bool(parsed.netloc)
        except ValueError:
            return False

    def _refresh_queue_view(self):
        self.queue_list.delete(0, "end")
        for index, url in enumerate(self.download_queue, start=1):
            self.queue_list.insert("end", f"{index}. {url}")
        count = len(self.download_queue)
        self.queue_count.configure(text=f"{count} enlace" if count == 1 else f"{count} enlaces")

    def add_to_queue(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showinfo(APP_NAME, "Pegá un enlace antes de añadirlo a la cola.")
            return
        if not self._valid_url(url):
            messagebox.showwarning(APP_NAME, "El enlace debe comenzar con http:// o https://.")
            return
        self.download_queue.append(url)
        self._refresh_queue_view()
        self.set_status(f"Enlace añadido a la cola ({len(self.download_queue)} pendientes).")
        self.url_entry.delete(0, "end")

    def remove_from_queue(self):
        selected = self.queue_list.curselection()
        if selected:
            del self.download_queue[selected[0]]
            self._refresh_queue_view()

    def clear_queue(self):
        if self.busy and self.queue_active:
            messagebox.showinfo(APP_NAME, "No se puede vaciar la cola mientras se procesa. Usá CANCELAR.")
            return
        self.download_queue.clear()
        self._refresh_queue_view()
        self.queue_active = False
        self.set_status("Cola vacía.")

    def start_queue(self):
        if self.busy:
            return
        if not self.download_queue:
            messagebox.showinfo(APP_NAME, "La cola está vacía. Añadí uno o más enlaces.")
            return
        if not self.ytdlp:
            messagebox.showerror(APP_NAME, "No se encontró yt-dlp.")
            return
        self.queue_active = True
        self.queue_completed = 0
        self.queue_total = len(self.download_queue)
        self._append_log(f"\nIniciando cola de {self.queue_total} enlaces.\n")
        self._start_next_in_queue()

    def _start_next_in_queue(self):
        if not self.queue_active or self.busy:
            return
        if not self.download_queue:
            self.queue_active = False
            self.set_status(f"Cola terminada: {self.queue_completed}/{self.queue_total} procesados.")
            self._append_log(f"\nCola terminada: {self.queue_completed}/{self.queue_total} procesados.\n")
            return
        url = self.download_queue.pop(0)
        self._refresh_queue_view()
        self.queue_completed += 1
        self.url_entry.delete(0, "end")
        self.url_entry.insert(0, url)
        self.download_scope.set("single")
        self._start_url(url)

    def choose_folder(self):
        selected = filedialog.askdirectory(
            title="Elegir carpeta de descarga",
            initialdir=str(self.destination)
        )
        if selected:
            self.destination = Path(selected)
            self.folder_label.configure(text=str(self.destination))
            self._save_settings()
            self.set_status("Carpeta de descarga guardada.")

    def set_status(self, message):
        self.status.set(message)

    def _append_log(self, message):
        """Append output while keeping the visible log bounded in memory."""
        self.log.configure(state="normal")
        self.log.insert("end", message)
        line_count = int(self.log.index("end-1c").split(".")[0])
        excess = line_count - 500
        if excess > 0:
            self.log.delete("1.0", f"{excess + 1}.0")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _drain_output_queue(self):
        """Process worker-thread messages on Tk's main thread in small batches."""
        processed = 0
        while processed < 150:
            try:
                event, payload = self.output_queue.get_nowait()
            except queue.Empty:
                break

            if event == "line":
                self._handle_line(payload)
            elif event == "finish":
                self._finish(payload)
            elif event == "error":
                self._finish_error(payload)
            processed += 1

        self.root.after(100, self._drain_output_queue)

    def _video_format_selector(self):
        """Prefer a ready-to-play file; keep an AVC preference for older PCs."""
        quality = self.quality.get()
        height_filter = "" if quality == "Mejor disponible" else f"[height<={quality[:-1]}]"
        profile = self.compatibility.get()
        if profile == "Compatibilidad":
            return f"best{height_filter}[vcodec^=avc1]/best{height_filter}/best"
        if profile == "Original":
            return f"best{height_filter}/best"
        # Adaptive: choose one combined file, avoiding separate audio/video
        # streams and a merge step; this is more reliable on a modest PC.
        return f"best{height_filter}/best"

    def start_download(self):
        if self.busy:
            return
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showinfo(APP_NAME, "Primero pegá un enlace.")
            return
        if not self._valid_url(url):
            messagebox.showwarning(APP_NAME, "El enlace debe ser una dirección http:// o https:// válida.")
            return
        self._start_url(url)

    def _start_url(self, url):
        if self.busy:
            return
        if not self.ytdlp:
            messagebox.showerror(APP_NAME, "No se encontró yt-dlp.")
            self.queue_active = False
            return
        if not self._valid_url(url):
            self._append_log(f"Enlace no válido, omitido: {url}\n")
            if self.queue_active:
                self.root.after(100, self._start_next_in_queue)
            return

        self.destination.mkdir(parents=True, exist_ok=True)
        # Explicitly control whether yt-dlp downloads one item or the full playlist.
        playlist_mode = self.download_scope.get() == "playlist"
        scope_flag = "--yes-playlist" if playlist_mode else "--no-playlist"
        command = [self.ytdlp, "--newline", scope_flag, "--progress"]
        # YouTube may require an authenticated browser session. Read Firefox cookies
        # locally; never export, display, or transmit cookie values.
        host = (urlparse(url).hostname or "").lower()
        is_youtube = host == "youtu.be" or host == "youtube.com" or host.endswith(".youtube.com")
        if is_youtube:
            # Use cookies from an installed browser when one is available.
            # Prefer Chrome; do not force Firefox on systems where it is absent.
            browser_candidates = (
                ("chrome", ("google-chrome", "google-chrome-stable", "chrome")),
                ("chromium", ("chromium", "chromium-browser")),
                ("brave", ("brave-browser", "brave")),
                ("firefox", ("firefox",)),
            )
            cookie_browser = None
            for browser_name, executables in browser_candidates:
                if any(shutil.which(executable) for executable in executables):
                    cookie_browser = browser_name
                    break
            if cookie_browser:
                command += ["--cookies-from-browser", cookie_browser]
                self._append_log(f"YouTube: se intentarán usar las cookies locales de {cookie_browser}.\n")
            else:
                self._append_log("YouTube: no se detectó un navegador compatible para cookies; se intentará sin sesión.\n")
            # YouTube may require a JS challenge runtime and EJS challenge scripts.
            command += [
                "--extractor-args", "youtube:player_client=default,web_embedded",
                "--remote-components", "ejs:github",
            ]
            deno = shutil.which("deno") or str(Path.home() / ".deno" / "bin" / "deno")
            if os.path.isfile(deno) and os.access(deno, os.X_OK):
                command += ["--js-runtimes", f"deno:{deno}"]
            else:
                command += ["--js-runtimes", "deno"]
        if self.kind.get() == "audio":
            command += ["-x", "--audio-format", "mp3", "--audio-quality", "0"]
        else:
            fmt = self._video_format_selector()
            command += ["-f", fmt]
        command += [
            "-o", str(self.destination / "%(title)s [%(id)s].%(ext)s"),
            url
        ]

        self.busy = True
        self.current_url = url
        self.cancel_requested = False
        self.progress["value"] = 0
        self.download_button.configure(state="disabled", text="DESCARGANDO…")
        self.cancel_button.configure(state="normal")
        profile_names = {"Adaptativo": "Adaptativo", "Compatibilidad": "Compatibilidad", "Original": "Original"}
        prefix = f"Cola {self.queue_completed}/{self.queue_total} · " if self.queue_active else ""
        self.set_status(prefix + ("Iniciando lista completa" if playlist_mode else "Iniciando video individual") + f" · perfil {profile_names.get(self.compatibility.get(), self.compatibility.get())}…")
        self._append_log("\nPreparando yt-dlp con el perfil " + self.compatibility.get() + "…\n")
        if is_youtube:
            self._append_log("YouTube: Firefox + motor JavaScript Deno + solucionador EJS; cliente web_embedded como respaldo.\n")
        self._append_log("Destino: " + str(self.destination) + "\n")
        self._append_log("Selector: " + (fmt if self.kind.get() == "video" else "audio MP3") + "\n")
        threading.Thread(target=self._run_download, args=(command,), daemon=True).start()

    def _run_download(self, command):
        """Run yt-dlp off the UI thread and send output back through a queue."""
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
            with self.process_lock:
                self.process = process
                cancel_now = self.cancel_requested

            # Covers the small race where Cancel is pressed as yt-dlp starts.
            if cancel_now and process.poll() is None:
                process.terminate()

            if process.stdout is not None:
                for line in process.stdout:
                    self.output_queue.put(("line", line))
            code = process.wait()
            self.output_queue.put(("finish", code))
        except Exception as exc:
            self.output_queue.put(("error", str(exc)))

    def _handle_line(self, line):
        clean = line.rstrip()
        self._append_log(clean + "\n")

        # yt-dlp emits this marker between playlist entries; show list progress.
        item_match = re.search(r"Downloading item (\d+) of (\d+)", clean, re.IGNORECASE)
        if item_match:
            current, total = map(int, item_match.groups())
            self.set_status(f"Lista: video {current} de {total} — preparando descarga…")
            self.progress["value"] = 0
            return

        match = re.search(r"(\d+(?:\.\d+)?)%", clean)
        if match:
            value = float(match.group(1))
            self.progress["value"] = value
            if self.download_scope.get() == "playlist":
                self.set_status(f"Descargando video de la lista… {value:.1f}%")
            else:
                self.set_status(f"Descargando… {value:.1f}%")
        elif clean.startswith("[Merger]"):
            self.set_status("Uniendo video y audio…")

    def cancel_download(self):
        self.cancel_requested = True
        if self.queue_active:
            self.download_queue.clear()
            self._refresh_queue_view()
            self.queue_active = False
        self.set_status("Cancelando descarga…")
        self.cancel_button.configure(state="disabled")
        with self.process_lock:
            process = self.process
        if process and process.poll() is None:
            try:
                process.terminate()
            except OSError:
                pass

    def _save_history(self, result):
        record = {
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "url": self.current_url,
            "result": result,
            "folder": str(self.destination),
        }
        try:
            items = json.loads(self.history_file.read_text(encoding="utf-8")) if self.history_file.exists() else []
            if not isinstance(items, list):
                items = []
            items.insert(0, record)
            temporary_file = self.history_file.with_suffix(".tmp")
            temporary_file.write_text(
                json.dumps(items[:500], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            temporary_file.replace(self.history_file)
        except (OSError, json.JSONDecodeError, UnicodeError):
            self._append_log("\nNo se pudo guardar el historial.\n")

    def show_history(self):
        window = tk.Toplevel(self.root)
        window.title("Historial - MintDownloader")
        window.geometry("650x360")
        window.configure(bg="#171923")
        tk.Label(window, text="Últimas descargas", bg="#171923", fg="#f4f6fb",
                 font=("DejaVu Sans", 14, "bold")).pack(anchor="w", padx=14, pady=12)
        listing = tk.Listbox(window, bg="#10131b", fg="#cbd2e1",
                             selectbackground="#25875d", relief="flat",
                             font=("DejaVu Sans", 9))
        listing.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        try:
            items = json.loads(self.history_file.read_text(encoding="utf-8")) if self.history_file.exists() else []
            if not items:
                listing.insert("end", "Todavía no hay descargas registradas.")
            else:
                for item in items:
                    listing.insert("end", f"{item.get('date', '')} | {item.get('result', '')} | {item.get('url', '')}")
        except (OSError, json.JSONDecodeError, UnicodeError):
            listing.insert("end", "No se pudo leer el historial.")

    def _finish(self, code):
        with self.process_lock:
            self.process = None
        self.busy = False
        self.download_button.configure(state="normal", text="⬇  DESCARGAR")
        self.cancel_button.configure(state="disabled")
        # Cancellation takes precedence even if the child exits with code 0
        # during a termination race.
        if self.cancel_requested:
            self._save_history("Cancelada")
            self.set_status("Descarga cancelada.")
            self._append_log("\nDescarga cancelada por el usuario.\n")
            return
        if code == 0:
            self.progress["value"] = 100
            self.set_status("¡Descarga completada!")
            self._append_log("\n¡Descarga completada!\n")
            self._save_history("Completada")
        else:
            self._save_history("Error")
            self.set_status("yt-dlp terminó con error. Revisá el registro.")
            self._append_log(f"\nyt-dlp terminó con código {code}. La descarga no se completó.\n")

        if self.queue_active:
            self.root.after(700, self._start_next_in_queue)

    def _finish_error(self, error):
        with self.process_lock:
            self.process = None
        self.busy = False
        self.download_button.configure(state="normal", text="⬇  DESCARGAR")
        self.cancel_button.configure(state="disabled")
        if self.cancel_requested:
            self._save_history("Cancelada")
            self.set_status("Descarga cancelada.")
            self._append_log("\nDescarga cancelada.\n")
            return
        self._save_history("Error")
        self.set_status("No se pudo abrir yt-dlp.")
        self._append_log(f"\nError: {error}\n")
        if self.queue_active:
            self.root.after(700, self._start_next_in_queue)
        else:
            messagebox.showerror(APP_NAME, f"No se pudo iniciar yt-dlp.\n\nDetalle: {error}")


def main():
    root = tk.Tk()
    MintDownloader(root)
    root.mainloop()


if __name__ == "__main__":
    main()