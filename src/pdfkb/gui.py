"""Simple window for pdfkb (tkinter, comes with Python; no extra install).

Run it with:  pdfkb-gui   or   python -m pdfkb.gui
"""

from __future__ import annotations

import logging
import os
import queue
import subprocess
import sys
import threading
import traceback
from importlib.util import find_spec
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import __version__
from .notes import DEFAULT_MAX_LINES, MIN_MAX_LINES

APP_TITLE = f"pdfkb {__version__} · PDF a base de conocimiento"
APP_HOME = Path.home() / "Documents" / "pdfkb"
ENGINE_LABELS = {
    "docling": "Docling (completo: fórmulas, tablas, OCR)",
    "basic": "Básico (rápido, sin fórmulas ni OCR)",
    "marker": "Marker (alternativo)",
}
OCR_LABELS = {"auto": "Automático", "on": "Siempre", "off": "Nunca"}


def available_engines() -> list[str]:
    engines = []
    if find_spec("docling") is not None:
        engines.append("docling")
    engines.append("basic")
    if find_spec("marker") is not None:
        engines.append("marker")
    return engines


def fix_missing_console() -> Path:
    """A windowed .exe has no console; some libraries crash writing to it. Send it to a log file."""
    APP_HOME.mkdir(parents=True, exist_ok=True)
    log_path = APP_HOME / "registro.txt"
    if sys.stdout is None or sys.stderr is None:
        log_file = open(log_path, "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log_file
        sys.stderr = sys.stderr or log_file
    return log_path


def default_kb_dir() -> Path:
    if getattr(sys, "frozen", False):
        return APP_HOME / "knowledge_base"
    return Path.cwd() / "knowledge_base"


def open_folder(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if sys.platform.startswith("win"):
        os.startfile(str(path))  # noqa: S606 - opens Explorer on the user's own folder
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


class QueueLogHandler(logging.Handler):
    def __init__(self, messages: queue.Queue):
        super().__init__(level=logging.INFO)
        self.messages = messages

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.put(("log", self.format(record)))


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.messages: queue.Queue = queue.Queue()
        self.worker: threading.Thread | None = None
        self.last_book_dir: Path | None = None
        self.book_id_touched = False
        self.engines = available_engines()

        root.title(APP_TITLE)
        root.minsize(700, 800)
        root.geometry("740x880")
        style = ttk.Style(root)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        elif "clam" in style.theme_names():
            style.theme_use("clam")

        self.pdf_path = tk.StringVar()
        self.pdf_info = tk.StringVar(value="Elige un PDF para ver cuántas páginas tiene y si es escaneado.")
        self.title_var = tk.StringVar()
        self.author_var = tk.StringVar()
        self.edition_var = tk.StringVar()
        self.year_var = tk.StringVar()
        self.book_id_var = tk.StringVar()
        self.engine_var = tk.StringVar(value=ENGINE_LABELS[self.engines[0]])
        self.ocr_var = tk.StringVar(value=OCR_LABELS["auto"])
        self.page_from = tk.StringVar()
        self.page_to = tk.StringVar()
        self.page_offset = tk.StringVar(value="0")
        self.max_lines = tk.StringVar(value=str(DEFAULT_MAX_LINES))
        self.latex_var = tk.BooleanVar(value=True)
        self.kb_dir = tk.StringVar(value=str(default_kb_dir()))
        self.status = tk.StringVar(value="Listo.")

        self.build()
        self.title_var.trace_add("write", self.suggest_book_id)
        self.root.after(100, self.poll_messages)

    # ---------- layout ----------
    def build(self) -> None:
        padding = {"padx": 6, "pady": 3}
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)

        source = ttk.LabelFrame(main, text=" 1. Archivo PDF ", padding=8)
        source.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        source.columnconfigure(0, weight=1)
        ttk.Entry(source, textvariable=self.pdf_path).grid(row=0, column=0, sticky="ew", **padding)
        ttk.Button(source, text="Buscar...", command=self.pick_pdf).grid(row=0, column=1, **padding)
        ttk.Label(source, textvariable=self.pdf_info, foreground="#444").grid(row=1, column=0, columnspan=2, sticky="w", **padding)

        book = ttk.LabelFrame(main, text=" 2. Datos del libro ", padding=8)
        book.grid(row=1, column=0, sticky="ew", pady=6)
        book.columnconfigure(1, weight=1)
        book.columnconfigure(3, weight=1)
        self.add_field(book, 0, 0, "Título:", self.title_var, span=3)
        self.add_field(book, 1, 0, "Autor:", self.author_var, span=3)
        self.add_field(book, 2, 0, "Edición:", self.edition_var)
        self.add_field(book, 2, 2, "Año:", self.year_var)
        id_entry = self.add_field(book, 3, 0, "Identificador:", self.book_id_var, span=3)
        # Typing in the identifier stops the automatic suggestion from the title.
        id_entry.bind("<Key>", lambda _event: setattr(self, "book_id_touched", True), add="+")
        ttk.Label(book, text="(nombre corto de la carpeta, sin espacios; se llena solo)", foreground="#666").grid(
            row=4, column=1, columnspan=3, sticky="w", padx=6
        )

        options = ttk.LabelFrame(main, text=" 3. Opciones ", padding=8)
        options.grid(row=2, column=0, sticky="ew", pady=6)
        ttk.Label(options, text="Motor:").grid(row=0, column=0, sticky="w", **padding)
        ttk.Combobox(
            options,
            textvariable=self.engine_var,
            values=[ENGINE_LABELS[name] for name in self.engines],
            state="readonly",
            width=42,
        ).grid(row=0, column=1, columnspan=4, sticky="w", **padding)
        ttk.Label(options, text="OCR:").grid(row=1, column=0, sticky="w", **padding)
        ttk.Combobox(options, textvariable=self.ocr_var, values=list(OCR_LABELS.values()), state="readonly", width=14).grid(
            row=1, column=1, sticky="w", **padding
        )
        ttk.Label(options, text="Páginas del PDF:  desde").grid(row=2, column=0, columnspan=2, sticky="w", **padding)
        ttk.Entry(options, textvariable=self.page_from, width=7).grid(row=2, column=2, sticky="w", **padding)
        ttk.Label(options, text="hasta").grid(row=2, column=3, sticky="w", **padding)
        ttk.Entry(options, textvariable=self.page_to, width=7).grid(row=2, column=4, sticky="w", **padding)
        ttk.Label(options, text="(vacío = todo el libro)", foreground="#666").grid(row=2, column=5, sticky="w", **padding)
        ttk.Label(options, text="Páginas antes de la página 1 impresa:").grid(row=3, column=0, columnspan=2, sticky="w", **padding)
        ttk.Entry(options, textvariable=self.page_offset, width=7).grid(row=3, column=2, sticky="w", **padding)
        ttk.Label(options, text="Máximo de líneas por nota .md:").grid(row=4, column=0, columnspan=2, sticky="w", **padding)
        ttk.Entry(options, textvariable=self.max_lines, width=7).grid(row=4, column=2, sticky="w", **padding)
        ttk.Label(options, text="(una sección más larga se parte en partes)", foreground="#666").grid(
            row=4, column=3, columnspan=3, sticky="w", **padding
        )
        ttk.Checkbutton(options, text="Convertir fórmulas a LaTeX (más lento)", variable=self.latex_var).grid(
            row=5, column=0, columnspan=6, sticky="w", **padding
        )

        output = ttk.LabelFrame(main, text=" 4. Carpeta de la base ", padding=8)
        output.grid(row=3, column=0, sticky="ew", pady=6)
        output.columnconfigure(0, weight=1)
        ttk.Entry(output, textvariable=self.kb_dir).grid(row=0, column=0, sticky="ew", **padding)
        ttk.Button(output, text="Cambiar...", command=self.pick_kb_dir).grid(row=0, column=1, **padding)

        buttons = ttk.Frame(main)
        buttons.grid(row=4, column=0, sticky="ew", pady=6)
        self.convert_button = ttk.Button(buttons, text="Convertir", command=self.start_conversion)
        self.convert_button.pack(side="left", padx=(0, 6))
        self.open_button = ttk.Button(buttons, text="Abrir resultado", command=self.open_result, state="disabled")
        self.open_button.pack(side="left", padx=6)
        ttk.Button(buttons, text="Salir", command=self.root.destroy).pack(side="right")

        self.progress = ttk.Progressbar(main, mode="indeterminate")
        self.progress.grid(row=5, column=0, sticky="ew", pady=(4, 4))

        log_frame = ttk.LabelFrame(main, text=" Registro ", padding=4)
        log_frame.grid(row=6, column=0, sticky="nsew", pady=(4, 0))
        main.rowconfigure(6, weight=1)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.log = tk.Text(log_frame, height=10, wrap="word", state="disabled", font=("Consolas", 9))
        scroll = ttk.Scrollbar(log_frame, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

        ttk.Label(self.root, textvariable=self.status, relief="sunken", anchor="w", padding=(6, 2)).pack(fill="x", side="bottom")

    def add_field(self, parent, row, column, label, variable, span=1) -> ttk.Entry:
        ttk.Label(parent, text=label).grid(row=row, column=column, sticky="w", padx=6, pady=3)
        entry = ttk.Entry(parent, textvariable=variable)
        entry.grid(row=row, column=column + 1, columnspan=span, sticky="ew", padx=6, pady=3)
        return entry

    # ---------- actions ----------
    def write_log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text.rstrip() + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def suggest_book_id(self, *_args) -> None:
        from .store import slugify

        if not self.book_id_touched:
            self.book_id_var.set(slugify(self.title_var.get()) if self.title_var.get().strip() else "")

    def pick_pdf(self) -> None:
        path = filedialog.askopenfilename(title="Elige el PDF", filetypes=[("PDF", "*.pdf"), ("Todos", "*.*")])
        if not path:
            return
        self.pdf_path.set(path)
        if not self.title_var.get().strip():
            self.title_var.set(Path(path).stem)
        try:
            from .inspect_pdf import inspect_pdf

            report = inspect_pdf(Path(path))
            if report.needs_ocr:
                kind = "ESCANEADO: se leerá con OCR (más lento; revisa las fórmulas)"
            elif report.is_mixed:
                kind = f"con texto, pero {len(report.empty_pages)} páginas sin texto irán por OCR"
            else:
                kind = "con texto seleccionable (no necesita OCR)"
            self.pdf_info.set(f"{report.page_count} páginas · {kind}")
            if report.needs_ocr and self.engine_key() == "basic":
                self.pdf_info.set(self.pdf_info.get() + " · el motor Básico no sirve para este PDF")
        except Exception as error:
            self.pdf_info.set(f"No pude leer el PDF: {error}")

    def pick_kb_dir(self) -> None:
        path = filedialog.askdirectory(title="Carpeta donde se guarda la base", initialdir=self.kb_dir.get())
        if path:
            self.kb_dir.set(path)

    def engine_key(self) -> str:
        label = self.engine_var.get()
        return next((key for key, value in ENGINE_LABELS.items() if value == label), "basic")

    def read_int(self, variable: tk.StringVar, name: str, allow_empty: bool = True):
        text = variable.get().strip()
        if not text:
            if allow_empty:
                return None
            raise ValueError(f"Falta {name}.")
        if not text.isdigit():
            raise ValueError(f"{name} debe ser un número entero.")
        return int(text)

    def collect_inputs(self):
        from .pipeline import BookInfo, ConvertOptions
        from .store import slugify

        pdf = Path(self.pdf_path.get().strip())
        if not pdf.is_file():
            raise ValueError("Elige un archivo PDF que exista.")
        title = self.title_var.get().strip() or pdf.stem
        first = self.read_int(self.page_from, "La página inicial")
        last = self.read_int(self.page_to, "La página final")
        page_range = None
        if first or last:
            first, last = first or 1, last or 10**6
            if last < first:
                raise ValueError("La página final debe ser mayor o igual a la inicial.")
            page_range = (first, last)
        offset = self.read_int(self.page_offset, "El número de páginas antes de la página 1") or 0
        max_lines = self.read_int(self.max_lines, "El máximo de líneas por nota", allow_empty=False)
        if max_lines < MIN_MAX_LINES:
            raise ValueError(f"El máximo de líneas por nota debe ser al menos {MIN_MAX_LINES}.")
        ocr_key = next(key for key, value in OCR_LABELS.items() if value == self.ocr_var.get())
        book = BookInfo(
            title=title,
            book_id=slugify(self.book_id_var.get()) if self.book_id_var.get().strip() else None,
            author=self.author_var.get().strip() or None,
            edition=self.edition_var.get().strip() or None,
            year=self.year_var.get().strip() or None,
        )
        options = ConvertOptions(
            engine=self.engine_key(),
            ocr=ocr_key,
            with_latex=self.latex_var.get(),
            page_range=page_range,
            page_offset=offset,
            max_note_lines=max_lines,
        )
        return pdf, Path(self.kb_dir.get().strip()), book, options

    def start_conversion(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        try:
            pdf, kb_dir, book, options = self.collect_inputs()
        except ValueError as error:
            messagebox.showwarning("Revisa los datos", str(error))
            return
        self.convert_button.configure(state="disabled")
        self.open_button.configure(state="disabled")
        self.progress.start(12)
        self.status.set("Convirtiendo... no cierres la ventana.")
        self.write_log(f"--- {pdf.name} · motor {options.engine} ---")
        if options.engine == "docling":
            self.write_log("La primera vez Docling descarga sus modelos de internet. Puede tardar varios minutos.")
        self.worker = threading.Thread(target=self.run_conversion, args=(pdf, kb_dir, book, options), daemon=True)
        self.worker.start()

    def run_conversion(self, pdf, kb_dir, book, options) -> None:
        from .pipeline import convert_pdf

        handler = QueueLogHandler(self.messages)
        handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
        handler.setLevel(logging.WARNING)
        logging.getLogger().addHandler(handler)
        try:
            book_dir = convert_pdf(pdf, kb_dir, book, options, on_progress=lambda text: self.messages.put(("log", text)))
            self.messages.put(("done", book_dir))
        except Exception as error:
            detail = traceback.format_exc()
            self.messages.put(("error", (error, detail)))
        finally:
            logging.getLogger().removeHandler(handler)

    def poll_messages(self) -> None:
        try:
            while True:
                kind, payload = self.messages.get_nowait()
                if kind == "log":
                    self.write_log(payload)
                elif kind == "done":
                    self.finish(True)
                    self.last_book_dir = payload
                    self.open_button.configure(state="normal")
                    self.status.set(f"Terminado: {payload}")
                    messagebox.showinfo("Listo", f"Conversión terminada.\n\nResultado en:\n{payload}")
                elif kind == "error":
                    error, detail = payload
                    self.finish(False)
                    self.write_log(detail)
                    self.status.set("Hubo un error. Revisa el registro.")
                    messagebox.showerror("No se pudo convertir", f"{error}\n\nEl detalle quedó en el registro de abajo.")
        except queue.Empty:
            pass
        self.root.after(100, self.poll_messages)

    def finish(self, _ok: bool) -> None:
        self.progress.stop()
        self.convert_button.configure(state="normal")

    def open_result(self) -> None:
        if self.last_book_dir:
            open_folder(Path(self.last_book_dir))


def main() -> int:
    if getattr(sys, "frozen", False):
        import multiprocessing

        multiprocessing.freeze_support()
    fix_missing_console()
    logging.basicConfig(level=logging.WARNING)
    root = tk.Tk()
    App(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
