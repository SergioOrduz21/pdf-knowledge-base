"""Tkinter window for pdfkb (Tkinter comes with Python; no extra install).

This file only draws the window and reads what the user typed. All the work
(checking the PDF, validating values, converting, naming files) is done by
``pdfkb.api``, the only pdfkb module imported here. To use another interface
(PySide, a web page...), write a new module next to this one that calls the same
``pdfkb.api`` functions; nothing else has to change. See docs/INTERFAZ_Y_API.md.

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
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from pdfkb import api

APP_TITLE = f"pdfkb {api.__version__} · PDF a base de conocimiento"

# Window size. The form is taller than many laptop screens (1366x768 with the
# Windows taskbar, or any screen at 125 % or 150 % scaling), so the window opens
# at the size of the content or of the screen, whichever is smaller, and the
# form scrolls when it does not fit.
PREFERRED_WIDTH = 760
MIN_HEIGHT = 360
SCREEN_MARGIN_X = 40
SCREEN_MARGIN_Y = 100  # room for the taskbar and the title bar
LOG_LINES = 6  # the log starts small and grows when the window is taller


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
        self.engines = api.list_engines(only_available=True)
        self.engine_labels = {choice.label: choice.key for choice in self.engines}

        root.title(APP_TITLE)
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
        self.engine_var = tk.StringVar(value=self.engines[0].label)
        self.ocr_var = tk.StringVar(value=api.OCR_MODES["auto"])
        self.page_from = tk.StringVar()
        self.page_to = tk.StringVar()
        self.page_offset = tk.StringVar(value="")
        self.max_lines = tk.StringVar(value=str(api.DEFAULT_MAX_LINES))
        self.latex_var = tk.BooleanVar(value=False)
        self.kb_dir = tk.StringVar(value=str(api.default_kb_dir()))
        self.status = tk.StringVar(value="Listo.")

        self.build()
        self.fit_to_screen()
        self.title_var.trace_add("write", self.suggest_book_id)
        self.engine_var.trace_add("write", self.describe_pdf)
        self.root.after(100, self.poll_messages)

    # ---------- layout ----------
    def build(self) -> None:
        padding = {"padx": 6, "pady": 3}
        # Bottom bar first, so it stays visible however small the window gets.
        ttk.Label(self.root, textvariable=self.status, relief="sunken", anchor="w", padding=(6, 2)).pack(fill="x", side="bottom")
        bottom = ttk.Frame(self.root, padding=(10, 4, 10, 4))
        bottom.pack(fill="x", side="bottom")
        main = self.build_scroll_area()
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
            values=[choice.label for choice in self.engines],
            state="readonly",
            width=42,
        ).grid(row=0, column=1, columnspan=4, sticky="w", **padding)
        ttk.Label(options, text="OCR:").grid(row=1, column=0, sticky="w", **padding)
        ttk.Combobox(options, textvariable=self.ocr_var, values=list(api.OCR_MODES.values()), state="readonly", width=14).grid(
            row=1, column=1, sticky="w", **padding
        )
        ttk.Label(options, text="Páginas del PDF:  desde").grid(row=2, column=0, columnspan=2, sticky="w", **padding)
        ttk.Entry(options, textvariable=self.page_from, width=7).grid(row=2, column=2, sticky="w", **padding)
        ttk.Label(options, text="hasta").grid(row=2, column=3, sticky="w", **padding)
        ttk.Entry(options, textvariable=self.page_to, width=7).grid(row=2, column=4, sticky="w", **padding)
        ttk.Label(options, text="(vacío = todo el libro)", foreground="#666").grid(row=2, column=5, sticky="w", **padding)
        ttk.Label(options, text="Páginas antes de la página 1 impresa:").grid(row=3, column=0, columnspan=2, sticky="w", **padding)
        ttk.Entry(options, textvariable=self.page_offset, width=7).grid(row=3, column=2, sticky="w", **padding)
        ttk.Label(options, text="(vacío = lo detecta solo)", foreground="#666").grid(row=3, column=3, columnspan=3, sticky="w", **padding)
        ttk.Label(options, text="Máximo de líneas por nota .md:").grid(row=4, column=0, columnspan=2, sticky="w", **padding)
        ttk.Entry(options, textvariable=self.max_lines, width=7).grid(row=4, column=2, sticky="w", **padding)
        ttk.Label(options, text="(una sección más larga se parte en partes)", foreground="#666").grid(
            row=4, column=3, columnspan=3, sticky="w", **padding
        )
        ttk.Checkbutton(options, text="Pasar fórmulas a LaTeX (muy lento: úsalo solo en las páginas que lo necesiten)", variable=self.latex_var).grid(
            row=5, column=0, columnspan=6, sticky="w", **padding
        )

        output = ttk.LabelFrame(main, text=" 4. Carpeta de la base ", padding=8)
        output.grid(row=3, column=0, sticky="ew", pady=6)
        output.columnconfigure(0, weight=1)
        ttk.Entry(output, textvariable=self.kb_dir).grid(row=0, column=0, sticky="ew", **padding)
        ttk.Button(output, text="Cambiar...", command=self.pick_kb_dir).grid(row=0, column=1, **padding)

        self.progress = ttk.Progressbar(bottom, mode="indeterminate")
        self.progress.pack(fill="x", pady=(0, 6))
        buttons = ttk.Frame(bottom)
        buttons.pack(fill="x")
        self.convert_button = ttk.Button(buttons, text="Convertir", command=self.start_conversion)
        self.convert_button.pack(side="left", padx=(0, 6))
        self.open_button = ttk.Button(buttons, text="Abrir resultado", command=self.open_result, state="disabled")
        self.open_button.pack(side="left", padx=6)
        ttk.Button(buttons, text="Salir", command=self.root.destroy).pack(side="right")

        log_frame = ttk.LabelFrame(main, text=" Registro ", padding=4)
        log_frame.grid(row=4, column=0, sticky="nsew", pady=(6, 0))
        main.rowconfigure(4, weight=1)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.log = tk.Text(log_frame, height=LOG_LINES, wrap="word", state="disabled", font=("Consolas", 9))
        scroll = ttk.Scrollbar(log_frame, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

    def build_scroll_area(self) -> ttk.Frame:
        """A frame that scrolls up and down when the window is shorter than the form.

        When the window is taller than the form, the frame is stretched to fill it
        and the log takes the extra room.
        """
        holder = ttk.Frame(self.root)
        holder.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(holder, highlightthickness=0, borderwidth=0)
        self.form_scroll = ttk.Scrollbar(holder, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.form_scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        inner = ttk.Frame(self.canvas, padding=(10, 10, 10, 4))
        window = self.canvas.create_window(0, 0, window=inner, anchor="nw")

        def relayout(_event=None) -> None:
            width = self.canvas.winfo_width()
            height = max(self.canvas.winfo_height(), inner.winfo_reqheight())
            self.canvas.itemconfigure(window, width=width, height=height)
            self.canvas.configure(scrollregion=(0, 0, width, height))
            if inner.winfo_reqheight() > self.canvas.winfo_height():
                if not self.form_scroll.winfo_ismapped():
                    self.form_scroll.pack(side="right", fill="y", before=self.canvas)
            elif self.form_scroll.winfo_ismapped():
                self.form_scroll.pack_forget()
                self.canvas.yview_moveto(0)

        self.form = inner
        self.canvas.bind("<Configure>", relayout)
        inner.bind("<Configure>", relayout)
        self.root.bind_all("<MouseWheel>", self.scroll_form, add="+")
        self.root.bind_all("<Button-4>", self.scroll_form, add="+")
        self.root.bind_all("<Button-5>", self.scroll_form, add="+")
        return inner

    def scroll_form(self, event) -> None:
        # The log and the drop-down lists use the wheel themselves.
        if event.widget.winfo_class() in ("Text", "TCombobox", "Listbox"):
            return
        if not self.form_scroll.winfo_ismapped():
            return
        if getattr(event, "num", None) == 4 or getattr(event, "delta", 0) > 0:
            self.canvas.yview_scroll(-3, "units")
        else:
            self.canvas.yview_scroll(3, "units")

    def fit_to_screen(self) -> None:
        """Open at the size of the form, but never bigger than the screen."""
        self.root.update_idletasks()
        screen_w, screen_h = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        # The canvas asks for a fixed size, so count the form inside it instead.
        around_h = self.root.winfo_reqheight() - self.canvas.winfo_reqheight()
        wanted_w = max(PREFERRED_WIDTH, self.form.winfo_reqwidth() + self.form_scroll.winfo_reqwidth())
        wanted_h = self.form.winfo_reqheight() + around_h
        width = min(wanted_w, screen_w - SCREEN_MARGIN_X)
        height = min(wanted_h, screen_h - SCREEN_MARGIN_Y)
        x = max(0, (screen_w - width) // 2)
        y = max(0, min(40, screen_h - SCREEN_MARGIN_Y - height))
        # Narrower than the form would cut labels off, so that is the minimum width
        # (unless the screen itself is narrower). Height can shrink: the form scrolls.
        min_w = min(self.form.winfo_reqwidth() + self.form_scroll.winfo_reqwidth(), width)
        self.root.minsize(min_w, min(MIN_HEIGHT, height))
        self.root.geometry(f"{width}x{height}+{x}+{y}")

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
        if not self.book_id_touched:
            self.book_id_var.set(api.suggest_book_id(self.title_var.get()))

    def pick_pdf(self) -> None:
        path = filedialog.askopenfilename(title="Elige el PDF", filetypes=[("PDF", "*.pdf"), ("Todos", "*.*")])
        if not path:
            return
        self.pdf_path.set(path)
        if not self.title_var.get().strip():
            self.title_var.set(Path(path).stem)
        self.describe_pdf()

    def describe_pdf(self, *_args) -> None:
        path = self.pdf_path.get().strip()
        if not path:
            return
        try:
            summary = api.inspect_pdf_file(path)
        except ValueError as error:
            self.pdf_info.set(str(error))
            return
        warning = summary.warning_for_engine(self.engine_key())
        self.pdf_info.set(summary.message + (f" · {warning}" if warning else ""))

    def pick_kb_dir(self) -> None:
        path = filedialog.askdirectory(title="Carpeta donde se guarda la base", initialdir=self.kb_dir.get())
        if path:
            self.kb_dir.set(path)

    def engine_key(self) -> str:
        return self.engine_labels.get(self.engine_var.get(), self.engines[0].key)

    def collect_request(self) -> "api.ConversionRequest":
        ocr_key = next(key for key, label in api.OCR_MODES.items() if label == self.ocr_var.get())
        return api.ConversionRequest(
            pdf_path=self.pdf_path.get(),
            kb_dir=self.kb_dir.get(),
            title=self.title_var.get(),
            author=self.author_var.get(),
            edition=self.edition_var.get(),
            year=self.year_var.get(),
            book_id=self.book_id_var.get(),
            engine=self.engine_key(),
            ocr=ocr_key,
            page_from=self.page_from.get(),
            page_to=self.page_to.get(),
            page_offset=self.page_offset.get(),
            max_note_lines=self.max_lines.get(),
            with_latex=self.latex_var.get(),
        )

    def start_conversion(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        request = self.collect_request()
        try:
            request.validate()
        except ValueError as error:
            messagebox.showwarning("Revisa los datos", str(error))
            return
        self.convert_button.configure(state="disabled")
        self.open_button.configure(state="disabled")
        self.progress.start(12)
        self.status.set("Convirtiendo... no cierres la ventana.")
        self.write_log(f"--- {Path(request.pdf_path).name} · motor {self.engine_var.get()} ---")
        self.worker = threading.Thread(target=self.run_conversion, args=(request,), daemon=True)
        self.worker.start()

    def run_conversion(self, request: "api.ConversionRequest") -> None:
        handler = QueueLogHandler(self.messages)
        handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
        handler.setLevel(logging.WARNING)
        logging.getLogger().addHandler(handler)
        try:
            result = api.convert(request, on_progress=lambda text: self.messages.put(("log", text)))
            self.messages.put(("done", result))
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
                    self.last_book_dir = payload.book_dir
                    self.open_button.configure(state="normal")
                    self.status.set(f"Terminado: {payload.book_dir}")
                    counts = payload.counts
                    summary = (
                        f"{payload.notes} notas, {counts.get('formulas', 0)} fórmulas, "
                        f"{counts.get('tables', 0)} tablas, {counts.get('figures', 0)} figuras"
                    )
                    messagebox.showinfo("Listo", f"Conversión terminada: {summary}.\n\nResultado en:\n{payload.book_dir}")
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
    api.prepare_frozen_process()
    api.fix_missing_console()
    logging.basicConfig(level=logging.WARNING)
    root = tk.Tk()
    App(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
