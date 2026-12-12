"""Full conversion: PDF -> blocks -> structure -> chunks/formulas/tables -> knowledge base."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from . import __version__
from .blocks import CAPTION, FIGURE, FORMULA, TABLE, TEXT, Block
from .chunker import DEFAULT_MAX_CHARS, build_chunks
from .engines import get_engine_info
from .extract import extract_records, label_ids
from .formula_latex import DOCLING as DOCLING_READER
from .formula_latex import FORMULA_READERS, PIX2TEX, add_equation_numbers, pix2tex_available, read_formulas_with_pix2tex
from .inspect_pdf import PdfReport, inspect_pdf
from .notes import DEFAULT_MAX_LINES, clamp_max_lines
from .store import file_sha256, save_book, slugify
from .structure import assign_heading_levels, fix_contents_and_chapters
from .textfix import clean_blocks


@dataclass
class ConvertOptions:
    engine: str = "docling"
    ocr: str = "auto"  # auto | on | off
    with_latex: bool = False
    formula_reader: str = "pix2tex"  # pix2tex (fast, ~1 s per formula) | docling (slow, minutes per formula)
    latex_numbered_only: bool = True  # only equations with a printed number like (3.4)
    page_range: Optional[tuple[int, int]] = None
    page_offset: Optional[int] = None  # None = read it from the page headers and footers
    max_chunk_chars: int = DEFAULT_MAX_CHARS
    max_note_lines: int = DEFAULT_MAX_LINES
    batch_size: int = 40
    threads: int = 4
    languages: list[str] = field(default_factory=lambda: ["es", "en"])
    overwrite: bool = True


@dataclass
class BookInfo:
    title: str
    book_id: Optional[str] = None
    author: Optional[str] = None
    year: Optional[str] = None
    edition: Optional[str] = None


def decide_ocr(report: PdfReport, mode: str) -> tuple[bool, bool]:
    """Return (use_ocr, force_full_page_ocr)."""
    if mode == "off":
        return False, False
    if mode == "on":
        return True, True
    if report.needs_ocr:
        return True, True
    # Mixed PDFs: OCR only fills the parts that have no text layer.
    return report.is_mixed, False


FIGURE_CAPTION = re.compile(r"^\s*(fig\.|figura|figure|gr[aá]fica|chart)\s*[0-9ivx]", re.IGNORECASE)
TABLE_CAPTION = re.compile(r"^\s*(tabla|table|cuadro)\s*[0-9ivx]", re.IGNORECASE)


def attach_captions(blocks: list[Block]) -> list[Block]:
    """Move "Figura 3.2 ..." / "Tabla 3.1 ..." text next to a figure or table into its caption."""
    result: list[Block] = []
    for index, block in enumerate(blocks):
        if block.kind in (TEXT, CAPTION):
            previous = result[-1] if result else None
            following = blocks[index + 1] if index + 1 < len(blocks) else None
            matched = False
            for neighbour, pattern, kind in (
                (previous, FIGURE_CAPTION, FIGURE),
                (following, FIGURE_CAPTION, FIGURE),
                (following, TABLE_CAPTION, TABLE),
                (previous, TABLE_CAPTION, TABLE),
            ):
                if (
                    neighbour is not None
                    and neighbour.kind == kind
                    and not neighbour.caption
                    and neighbour.page == block.page
                    and pattern.match(block.text)
                    and len(block.text) < 400
                ):
                    neighbour.caption = block.text
                    matched = True
                    break
            if matched:
                continue
        result.append(block)
    return result


def structure_blocks(blocks: list[Block], book_id: str, title: str) -> list[Block]:
    blocks = clean_blocks(blocks)
    blocks = attach_captions(blocks)
    blocks = assign_heading_levels(blocks, document_title=title)
    blocks = fix_contents_and_chapters(blocks)
    label_ids(blocks)
    return blocks


def choose_formula_reader(options: ConvertOptions, engine, say: Callable[[str], None]) -> Optional[str]:
    """Which tool turns formulas into LaTeX, and tell the user what to expect."""
    if not engine.supports_formulas:
        return None
    if not options.with_latex:
        say("Fórmulas sin LaTeX (rápido): quedan con el texto del PDF y su página en formulas_revision.md.")
        return None
    reader = options.formula_reader
    if reader not in FORMULA_READERS:
        raise ValueError(f"Lector de fórmulas desconocido: {reader}. Usa pix2tex o docling.")
    if reader == PIX2TEX and engine.key != "docling":
        reader = DOCLING_READER  # pix2tex needs Docling to say where each formula is
    if reader == PIX2TEX and not pix2tex_available():
        say('pix2tex no está instalado (pip install -e ".[formulas]"); uso el modelo de Docling, que es mucho más lento.')
        reader = DOCLING_READER
    if reader == PIX2TEX:
        which = "solo las ecuaciones numeradas, como (3.4)" if options.latex_numbered_only else "todas las fórmulas"
        say(f"Fórmulas a LaTeX con pix2tex: {which}, cerca de 1 segundo cada una.")
    else:
        say(
            "Fórmulas a LaTeX con el modelo de Docling: sin tarjeta gráfica tarda de 20 segundos a 4 minutos por fórmula "
            "y pasa todas, numeradas o no. Para un libro entero, úsalo solo en las páginas que lo necesiten."
        )
    return reader


def count_figures(blocks) -> int:
    return sum(1 for block in blocks if block.kind == FIGURE)


def convert_pdf(
    pdf_path: Path,
    kb_dir: Path,
    book: BookInfo,
    options: ConvertOptions,
    on_progress: Optional[Callable[[str], None]] = None,
) -> Path:
    say = on_progress or (lambda message: None)
    pdf_path = Path(pdf_path)
    report = inspect_pdf(pdf_path)
    say(report.summary())
    use_ocr, force_full_page_ocr = decide_ocr(report, options.ocr)
    engine = get_engine_info(options.engine)
    if report.needs_ocr and not engine.supports_ocr:
        raise RuntimeError(
            f"Este PDF es escaneado y el motor '{engine.label}' no hace OCR. Usa Docling (--engine docling)."
        )
    if use_ocr and not engine.supports_ocr:
        say(f"Aviso: {len(report.empty_pages)} páginas no tienen texto y el motor '{engine.label}' no hace OCR; saldrán vacías.")
        use_ocr = force_full_page_ocr = False
    if use_ocr:
        scope = "en todas las páginas" if force_full_page_ocr else "solo en las páginas sin texto"
        say(
            f"OCR activado {scope}, en español e inglés. Es más lento y las fórmulas salen menos exactas: "
            "revísalas contra el PDF."
        )
    else:
        say("OCR: no hace falta, el PDF tiene texto.")

    if options.page_offset is not None:
        page_offset = options.page_offset
    elif report.page_offset:
        page_offset = report.page_offset
        say(
            f"Páginas: la página 1 impresa del libro es la {page_offset + 1} del PDF (leído de los encabezados). "
            "Las notas dirán las dos."
        )
    else:
        page_offset = 0

    book_id = book.book_id or slugify(book.title)
    started = time.time()
    convert = engine.load()
    if engine.first_run_note:
        say(engine.first_run_note)
    reader = choose_formula_reader(options, engine, say)
    blocks = convert(
        pdf_path,
        use_ocr=use_ocr,
        force_full_page_ocr=force_full_page_ocr,
        with_latex=options.with_latex and reader == DOCLING_READER,
        languages=options.languages,
        page_range=options.page_range,
        batch_size=options.batch_size,
        threads=options.threads,
        on_progress=say,
    )
    numbered = add_equation_numbers(pdf_path, blocks)
    formula_count = sum(1 for block in blocks if block.kind == FORMULA)
    if formula_count:
        say(f"Fórmulas: {formula_count}, de ellas {numbered} con número impreso, como (3.4).")
    if options.with_latex and reader == PIX2TEX:
        counts = read_formulas_with_pix2tex(
            pdf_path, blocks, options.latex_numbered_only, options.threads, on_progress=say
        )
        message = f"pix2tex pasó {counts['read']} fórmulas a LaTeX"
        if counts["review"]:
            message += f"; {counts['review']} no coinciden con el texto del PDF y quedan para revisar"
        if counts.get("unreadable"):
            message += f"; {counts['unreadable']} no se pudieron leer y quedaron sin LaTeX, marcadas para revisar"
        if counts["skipped"]:
            message += f". {counts['skipped']} sin número quedaron sin LaTeX (ejemplos y pasos sueltos)"
        say(message + ".")
    blocks = structure_blocks(blocks, book_id, book.title)
    chunks = build_chunks(blocks, book_id, book.title, options.max_chunk_chars, page_offset)
    greek_pages = {str(page): letters for page, letters in report.greek_pages.items()}
    formulas, tables = extract_records(blocks, book_id, page_offset, greek_pages)

    metadata = {
        "book_id": book_id,
        "title": book.title,
        "author": book.author,
        "year": book.year,
        "edition": book.edition,
        "source_file": pdf_path.name,
        "source_sha256": file_sha256(pdf_path),
        "pages": report.page_count,
        "page_range": list(options.page_range) if options.page_range else None,
        "page_offset": page_offset,
        "page_offset_detected": options.page_offset is None and bool(page_offset),
        "greek_pages": greek_pages,
        "max_note_lines": clamp_max_lines(options.max_note_lines),
        "scanned": report.needs_ocr,
        "ocr_used": use_ocr,
        "engine": options.engine,
        "latex_formulas": options.with_latex,
        "formula_reader": reader if options.with_latex else None,
        "latex_numbered_only": options.latex_numbered_only if options.with_latex and reader == PIX2TEX else None,
        "tool_version": __version__,
        "seconds": round(time.time() - started, 1),
        "converted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    book_dir = save_book(
        kb_dir, metadata, blocks, chunks, formulas, tables, page_offset, options.overwrite,
        max_note_lines=metadata["max_note_lines"],
    )
    notes = sum(1 for _ in (book_dir / "chapters").rglob("*.md"))
    flagged = sum(1 for table in tables if table.get("review_notes"))
    say(
        f"Listo en {metadata['seconds']} s: {notes} notas, {len(formulas)} fórmulas, "
        f"{len(tables)} tablas ({flagged} con aviso), {count_figures(blocks)} figuras -> {book_dir}"
    )
    say(f"Además, {len(chunks)} fragmentos para buscar (chunks.jsonl). Las notas son para leer; los fragmentos, para buscar y citar.")
    return book_dir


def rebuild_book(
    book_dir: Path,
    max_chunk_chars: int = DEFAULT_MAX_CHARS,
    page_offset: Optional[int] = None,
    max_note_lines: Optional[int] = None,
) -> Path:
    """Re-create chunks/formulas/tables from blocks.jsonl without converting the PDF again."""
    from .store import load_blocks, read_metadata

    metadata = read_metadata(book_dir)
    if metadata is None:
        raise FileNotFoundError(f"No hay metadata.json en {book_dir}")
    if page_offset is not None:
        metadata["page_offset"] = page_offset
    offset = metadata.get("page_offset") or 0
    if max_note_lines is not None:
        metadata["max_note_lines"] = clamp_max_lines(max_note_lines)
    note_lines = metadata.get("max_note_lines") or DEFAULT_MAX_LINES
    blocks = structure_blocks(load_blocks(book_dir), metadata["book_id"], metadata["title"])
    chunks = build_chunks(blocks, metadata["book_id"], metadata["title"], max_chunk_chars, offset)
    formulas, tables = extract_records(blocks, metadata["book_id"], offset, metadata.get("greek_pages"))
    metadata.pop("counts", None)
    metadata["rebuilt_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return save_book(book_dir.parent.parent, metadata, blocks, chunks, formulas, tables, offset, overwrite=True, keep_images=True,
        max_note_lines=note_lines,
    )
