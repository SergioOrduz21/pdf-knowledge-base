"""Public API of pdfkb: the only module an interface needs.

Every interface (the Tkinter window in ``pdfkb.ui``, the command line in
``pdfkb.cli``, or a future web page or app) calls these functions and never the
modules behind them. That way the window can be replaced without touching the
conversion logic, and the logic can change without touching the window.

Rules for this module:

* Inputs come as plain values (``str``/``int``/``bool``) the way a form gives them.
* Errors the user can fix raise ``ValueError`` with a message in Spanish, ready to show.
* Results are small dataclasses, easy to show in any interface or to turn into JSON.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Optional, Union

from . import __version__
from .chunker import DEFAULT_MAX_CHARS
from .engines import ENGINES, get_engine_info
from .formula_latex import FORMULA_READERS
from .notes import DEFAULT_MAX_LINES, MIN_MAX_LINES
from .runtime import APP_HOME, default_kb_dir, fix_missing_console, prepare_frozen_process

ProgressCallback = Callable[[str], None]
FormValue = Union[str, int, None]

OCR_MODES = {"auto": "Automático", "on": "Siempre", "off": "Nunca"}
DEFAULT_ENGINE = "docling"

__all__ = [
    "APP_HOME",
    "DEFAULT_ENGINE",
    "DEFAULT_MAX_CHARS",
    "DEFAULT_MAX_LINES",
    "MIN_MAX_LINES",
    "OCR_MODES",
    "BookSummary",
    "ConversionRequest",
    "ConversionResult",
    "EngineChoice",
    "PdfSummary",
    "SearchHit",
    "__version__",
    "convert",
    "default_kb_dir",
    "fix_missing_console",
    "prepare_frozen_process",
    "inspect_pdf_file",
    "list_books",
    "list_engines",
    "rebuild",
    "search",
    "suggest_book_id",
]


# ---------- engines ----------


@dataclass(frozen=True)
class EngineChoice:
    key: str
    label: str
    description: str
    available: bool
    install_hint: str
    supports_ocr: bool
    supports_formulas: bool


def list_engines(only_available: bool = False) -> list[EngineChoice]:
    """Engines in the order to show them. ``available`` is False when not installed."""
    choices = [
        EngineChoice(
            key=info.key,
            label=info.label,
            description=info.description,
            available=info.is_available(),
            install_hint=info.install_hint,
            supports_ocr=info.supports_ocr,
            supports_formulas=info.supports_formulas,
        )
        for info in ENGINES.values()
    ]
    return [choice for choice in choices if choice.available] if only_available else choices


# ---------- inspecting a PDF ----------


@dataclass(frozen=True)
class PdfSummary:
    path: str
    pages: int
    pages_with_text: int
    empty_pages: list[int]
    scanned: bool  # most pages have no text: OCR is needed
    mixed: bool  # some pages have no text
    message: str  # one line in Spanish for the interface
    details: str  # longer explanation (the same as `pdfkb inspect`)

    def warning_for_engine(self, engine_key: str) -> Optional[str]:
        """Line to show when the chosen engine cannot read this PDF well, else None."""
        info = get_engine_info(engine_key)
        if self.scanned and not info.supports_ocr:
            return f"el motor {info.label.split(' (')[0]} no sirve para este PDF escaneado"
        if self.mixed and not info.supports_ocr:
            return f"las páginas sin texto saldrán vacías con el motor {info.label.split(' (')[0]}"
        return None


def inspect_pdf_file(path: Union[str, Path]) -> PdfSummary:
    """Pages and whether the PDF is scanned. Raises ValueError if it cannot be read."""
    from .inspect_pdf import inspect_pdf

    pdf = Path(path)
    if not pdf.is_file():
        raise ValueError(f"No encuentro el archivo: {pdf}")
    try:
        report = inspect_pdf(pdf)
    except Exception as error:  # broken or protected PDF
        raise ValueError(f"No pude leer el PDF: {error}") from error
    if report.needs_ocr:
        kind = "ESCANEADO: se leerá con OCR (más lento; revisa las fórmulas)"
    elif report.is_mixed:
        kind = f"con texto, pero {len(report.scanned_pages)} páginas escaneadas irán por OCR"
    else:
        kind = "con texto seleccionable (no necesita OCR)"
    return PdfSummary(
        path=str(pdf),
        pages=report.page_count,
        pages_with_text=report.pages_with_text,
        empty_pages=list(report.empty_pages),
        scanned=report.needs_ocr,
        mixed=report.is_mixed,
        message=f"{report.page_count} páginas · {kind}",
        details=report.summary(),
    )


def suggest_book_id(title: str) -> str:
    """Short folder name for a title: "Principios de Cimentaciones" -> "principios-de-cimentaciones"."""
    from .store import slugify

    return slugify(title) if title and title.strip() else ""


# ---------- converting ----------


def _text(value: FormValue) -> str:
    return "" if value is None else str(value).strip()


def _whole_number(value: FormValue, name: str, required: bool = False) -> Optional[int]:
    text = _text(value)
    if not text:
        if required:
            raise ValueError(f"Falta {name}.")
        return None
    if not text.isdigit():
        raise ValueError(f"{name} debe ser un número entero.")
    return int(text)


@dataclass
class ConversionRequest:
    """Everything a form asks for. Values may be text, as typed by the user."""

    pdf_path: FormValue
    kb_dir: FormValue = None  # None or "" = default folder
    title: FormValue = ""  # "" = PDF file name
    author: FormValue = ""
    edition: FormValue = ""
    year: FormValue = ""
    book_id: FormValue = ""  # "" = made from the title
    engine: str = DEFAULT_ENGINE
    ocr: str = "auto"  # auto | on | off
    page_from: FormValue = ""  # "" = first page
    page_to: FormValue = ""  # "" = last page
    page_offset: FormValue = ""  # PDF pages before printed page 1; "" = read from the page headers
    max_note_lines: FormValue = DEFAULT_MAX_LINES
    max_chunk_chars: FormValue = DEFAULT_MAX_CHARS
    with_latex: bool = False  # off by default
    formula_reader: str = "pix2tex"  # pix2tex (about 1 s per formula) | docling (minutes per formula)
    latex_numbered_only: bool = True  # only equations with a printed number like (3.4)
    batch_size: FormValue = 40
    threads: FormValue = 4

    def validate(self):
        """Check the values. Returns (pdf, kb_dir, BookInfo, ConvertOptions) or raises ValueError."""
        from .pipeline import BookInfo, ConvertOptions

        pdf = Path(_text(self.pdf_path))
        if not _text(self.pdf_path) or not pdf.is_file():
            raise ValueError("Elige un archivo PDF que exista.")
        if self.engine not in ENGINES:
            raise ValueError(f"Motor desconocido: {self.engine}.")
        engine = get_engine_info(self.engine)
        if not engine.is_available():
            raise ValueError(f"El motor {engine.label} no está instalado. Instálalo con: {engine.install_hint}")
        if self.formula_reader not in FORMULA_READERS:
            raise ValueError(f"Lector de fórmulas desconocido: {self.formula_reader}.")
        if self.ocr not in OCR_MODES:
            raise ValueError(f"OCR debe ser uno de: {', '.join(OCR_MODES)}.")
        first = _whole_number(self.page_from, "La página inicial")
        last = _whole_number(self.page_to, "La página final")
        page_range = None
        if first or last:
            first, last = first or 1, last or 10**6
            if first < 1:
                raise ValueError("La página inicial debe ser 1 o más.")
            if last < first:
                raise ValueError("La página final debe ser mayor o igual a la inicial.")
            page_range = (first, last)
        offset = _whole_number(self.page_offset, "El número de páginas antes de la página 1")  # None = detect
        max_lines = _whole_number(self.max_note_lines, "El máximo de líneas por nota", required=True)
        if max_lines < MIN_MAX_LINES:
            raise ValueError(f"El máximo de líneas por nota debe ser al menos {MIN_MAX_LINES}.")
        chunk_chars = _whole_number(self.max_chunk_chars, "El tamaño de los fragmentos", required=True)
        if chunk_chars < 200:
            raise ValueError("El tamaño de los fragmentos debe ser al menos 200 caracteres.")
        batch = _whole_number(self.batch_size, "Las páginas por tanda", required=True) or 1
        threads = _whole_number(self.threads, "Los hilos", required=True) or 1
        title = _text(self.title) or pdf.stem
        book_id = _text(self.book_id)
        book = BookInfo(
            title=title,
            book_id=suggest_book_id(book_id) if book_id else None,
            author=_text(self.author) or None,
            edition=_text(self.edition) or None,
            year=_text(self.year) or None,
        )
        options = ConvertOptions(
            engine=self.engine,
            ocr=self.ocr,
            with_latex=bool(self.with_latex),
            formula_reader=self.formula_reader,
            latex_numbered_only=bool(self.latex_numbered_only),
            page_range=page_range,
            page_offset=offset,
            max_chunk_chars=chunk_chars,
            max_note_lines=max_lines,
            batch_size=batch,
            threads=threads,
            overwrite=True,
        )
        kb_dir = Path(_text(self.kb_dir)) if _text(self.kb_dir) else default_kb_dir()
        return pdf, kb_dir, book, options


@dataclass(frozen=True)
class ConversionResult:
    book_dir: Path
    book_id: str
    title: str
    engine: str
    ocr_used: bool
    seconds: float
    counts: dict = field(default_factory=dict)  # chunks, formulas, tables, figures...
    notes: int = 0  # number of .md notes written in chapters/

    def to_dict(self) -> dict:
        data = asdict(self)
        data["book_dir"] = str(self.book_dir)
        return data


def _result_for(book_dir: Path) -> ConversionResult:
    metadata = json.loads((book_dir / "metadata.json").read_text(encoding="utf-8"))
    return ConversionResult(
        book_dir=book_dir,
        book_id=metadata["book_id"],
        title=metadata["title"],
        engine=metadata.get("engine", ""),
        ocr_used=bool(metadata.get("ocr_used")),
        seconds=float(metadata.get("seconds") or 0),
        counts=metadata.get("counts") or {},
        notes=sum(1 for _ in (book_dir / "chapters").rglob("*.md")),
    )


def convert(request: ConversionRequest, on_progress: Optional[ProgressCallback] = None) -> ConversionResult:
    """Validate and convert. Long-running: call it from a worker thread in a window.
    ``on_progress`` receives short lines in Spanish (may be called from that thread)."""
    from .pipeline import convert_pdf

    pdf, kb_dir, book, options = request.validate()
    book_dir = convert_pdf(pdf, kb_dir, book, options, on_progress=on_progress)
    return _result_for(book_dir)


def rebuild(
    book_id: str,
    kb_dir: FormValue = None,
    max_note_lines: FormValue = None,
    page_offset: FormValue = None,
    max_chunk_chars: FormValue = DEFAULT_MAX_CHARS,
) -> ConversionResult:
    """Redo notes, chunks, formulas and tables from what was already read, without the PDF."""
    from .pipeline import rebuild_book

    base = Path(_text(kb_dir)) if _text(kb_dir) else default_kb_dir()
    book_dir = base / "books" / _text(book_id)
    if not (book_dir / "metadata.json").exists():
        raise ValueError(f"No encuentro el libro {book_id} en {base}.")
    lines = _whole_number(max_note_lines, "El máximo de líneas por nota")
    if lines is not None and lines < MIN_MAX_LINES:
        raise ValueError(f"El máximo de líneas por nota debe ser al menos {MIN_MAX_LINES}.")
    offset = _whole_number(page_offset, "El número de páginas antes de la página 1")
    chars = _whole_number(max_chunk_chars, "El tamaño de los fragmentos", required=True)
    rebuild_book(book_dir, chars, offset, lines)
    return _result_for(book_dir)


# ---------- library and search ----------


@dataclass(frozen=True)
class BookSummary:
    book_id: str
    title: str
    author: Optional[str]
    pages: Optional[int]
    engine: Optional[str]
    counts: dict


def list_books(kb_dir: FormValue = None) -> list[BookSummary]:
    base = Path(_text(kb_dir)) if _text(kb_dir) else default_kb_dir()
    library_path = base / "library.json"
    if not library_path.exists():
        return []
    library = json.loads(library_path.read_text(encoding="utf-8"))
    return [
        BookSummary(
            book_id=book["book_id"],
            title=book.get("title", ""),
            author=book.get("author"),
            pages=book.get("pages"),
            engine=book.get("engine"),
            counts=book.get("counts") or {},
        )
        for book in library.get("books", [])
    ]


@dataclass(frozen=True)
class SearchHit:
    score: float
    citation: str  # "Libro · capítulo · sección · p. 45"
    chunk: dict  # the whole chunk: id, book, chapter, section, pages, text...

    @property
    def text(self) -> str:
        return self.chunk.get("text", "")


def search(query: str, kb_dir: FormValue = None, books: Optional[list[str]] = None, limit: int = 5) -> list[SearchHit]:
    """Keyword search in every book (or the ones given). Accents and capitals are ignored."""
    from .search import format_citation, load_chunks, search_chunks

    base = Path(_text(kb_dir)) if _text(kb_dir) else default_kb_dir()
    chunks = load_chunks(base, books)
    return [
        SearchHit(score=round(score, 3), citation=format_citation(chunk), chunk=chunk)
        for score, chunk in search_chunks(chunks, query, limit)
    ]
