"""Docling engine (default). Open source by IBM, MIT license, runs on CPU.

The first run downloads Docling's models (a few hundred MB) from Hugging Face
and keeps them in the user's cache, so later runs work offline.
"""

from __future__ import annotations

import logging
from collections import Counter
from pathlib import Path
from typing import Callable, Optional

from ..blocks import CAPTION, FIGURE, FOOTNOTE, FORMULA, HEADING, LIST_ITEM, TABLE, TEXT, Block

log = logging.getLogger(__name__)

# Labels that are repeated on every page and add noise to the book.
SKIPPED_LABELS = {"page_header", "page_footer", "document_index"}


def build_converter(
    use_ocr: bool,
    force_full_page_ocr: bool,
    with_latex: bool,
    languages: list[str],
    threads: int,
):
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import EasyOcrOptions, PdfPipelineOptions, RapidOcrOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    options = PdfPipelineOptions()
    options.accelerator_options = AcceleratorOptions(num_threads=threads, device=AcceleratorDevice.CPU)
    options.do_table_structure = True
    options.table_structure_options.do_cell_matching = True
    options.do_formula_enrichment = with_latex
    # Keep a picture of every figure/chart so it can be embedded in the notes.
    options.generate_picture_images = True
    options.images_scale = 2.0
    options.do_ocr = use_ocr
    if use_ocr:
        if ocr_backend() == "easyocr":
            # EasyOCR reads Spanish accents and ñ. Its models download once, the first time.
            options.ocr_options = EasyOcrOptions(lang=languages, force_full_page_ocr=force_full_page_ocr)
        else:
            log.warning("EasyOCR no está instalado; uso RapidOCR, que puede perder tildes y eñes.")
            options.ocr_options = RapidOcrOptions(force_full_page_ocr=force_full_page_ocr)
    return DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)})


def ocr_backend() -> str:
    from importlib.util import find_spec

    return "easyocr" if find_spec("easyocr") is not None else "rapidocr"


def item_page(item) -> int:
    provenance = getattr(item, "prov", None) or []
    return provenance[0].page_no if provenance else 0


def table_rows(item) -> list[list[str]]:
    grid = getattr(getattr(item, "data", None), "grid", None) or []
    return [[(cell.text or "").strip() for cell in row] for row in grid]


def caption_of(item, document) -> Optional[str]:
    try:
        caption = item.caption_text(document)
    except Exception:  # captions are optional, never fail the whole book for one
        caption = None
    return caption.strip() if caption else None


def picture_of(item, document):
    try:
        return item.get_image(document)
    except Exception:
        return None


def docling_document_to_blocks(document) -> list[Block]:
    """Map a DoclingDocument to our flat list of blocks, in reading order."""
    blocks: list[Block] = []
    # Captions belong to their table or figure; collect them first so they are not repeated.
    caption_refs: set[str] = set()
    for item, _depth in document.iterate_items():
        for ref in getattr(item, "captions", []) or []:
            caption_refs.add(ref.cref)

    for item, _depth in document.iterate_items():
        label = str(getattr(item.label, "value", item.label))
        if label in SKIPPED_LABELS:
            continue
        page = item_page(item)
        text = getattr(item, "text", "") or ""

        if getattr(item, "self_ref", None) in caption_refs:
            continue  # already attached to its table or figure

        if label == "title":
            blocks.append(Block(HEADING, text, page, level=0, extra={"is_title": True}))
        elif label == "section_header":
            blocks.append(Block(HEADING, text, page, level=getattr(item, "level", None)))
        elif label == "formula":
            original = getattr(item, "orig", None) or ""
            # With formula enrichment, ``text`` holds LaTeX and ``orig`` the raw PDF text.
            latex = text if text and text != original else None
            blocks.append(Block(FORMULA, original or text, page, latex=latex))
        elif label == "table":
            rows = table_rows(item)
            blocks.append(Block(TABLE, "", page, table_rows=rows, caption=caption_of(item, document)))
        elif label in ("picture", "chart"):
            blocks.append(Block(FIGURE, "", page, caption=caption_of(item, document), image=picture_of(item, document)))
        elif label == "list_item":
            if text.strip():
                blocks.append(Block(LIST_ITEM, text, page))
        elif label == "caption":
            if text.strip():
                blocks.append(Block(CAPTION, text, page))
        elif label == "footnote":
            if text.strip():
                blocks.append(Block(FOOTNOTE, text, page))
        elif text.strip():
            blocks.append(Block(TEXT, text, page))
    return blocks


def convert_with_docling(
    pdf_path: Path,
    use_ocr: bool = False,
    force_full_page_ocr: bool = False,
    with_latex: bool = True,
    languages: Optional[list[str]] = None,
    page_range: Optional[tuple[int, int]] = None,
    batch_size: int = 40,
    threads: int = 4,
    on_progress: Optional[Callable[[str], None]] = None,
) -> list[Block]:
    """Convert a PDF in batches of pages so big books don't run out of memory."""
    from ..inspect_pdf import count_page_chars

    total_pages = len(count_page_chars(pdf_path))
    first, last = page_range or (1, total_pages)
    last = min(last, total_pages)
    converter = build_converter(use_ocr, force_full_page_ocr, with_latex, languages or ["es", "en"], threads)

    blocks: list[Block] = []
    found: Counter = Counter()
    start = first
    while start <= last:
        end = min(start + batch_size - 1, last)
        if on_progress:
            on_progress(f"Docling: páginas {start}-{end} de {last}")
        result = converter.convert(str(pdf_path), page_range=(start, end), raises_on_error=False)
        if result.document is None:
            log.warning("Docling no pudo convertir las páginas %s-%s", start, end)
        else:
            found.update(str(getattr(item.label, "value", item.label)) for item, _depth in result.document.iterate_items())
            blocks += docling_document_to_blocks(result.document)
        for error in getattr(result, "errors", []) or []:
            log.warning("Docling: %s", getattr(error, "error_message", error))
        start = end + 1
    if on_progress:
        names = {"text": "párrafos", "section_header": "títulos", "formula": "fórmulas", "table": "tablas", "picture": "figuras"}
        detail = ", ".join(f"{found.get(label, 0)} {name}" for label, name in names.items())
        on_progress(f"Docling encontró: {detail}.")
    log.info("Docling, etiquetas encontradas: %s", dict(found))
    return blocks
