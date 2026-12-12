"""Docling engine (default). Open source by IBM, MIT license, runs on CPU.

The first run downloads Docling's models (a few hundred MB) from Hugging Face
and keeps them in the user's cache, so later runs work offline.
"""

from __future__ import annotations

import contextvars
import logging
import re
import warnings
from collections import Counter
from pathlib import Path
from typing import Callable, Optional

from ..blocks import CAPTION, FIGURE, FOOTNOTE, FORMULA, HEADING, LIST_ITEM, TABLE, TEXT, Block

log = logging.getLogger(__name__)

# Labels that are repeated on every page and add noise to the book.
SKIPPED_LABELS = {"page_header", "page_footer", "document_index"}

# ---------- table warnings with their page ----------
#
# Docling's table model says "1 of 27 pdf cells matched neither a row nor a column
# band of the 5x2 grid and were dropped from the table" without saying where.
# While Docling reads the tables of a page, we remember the page and which table it
# is, rewrite that line in Spanish with the page, and keep it so the table can be
# flagged in tablas_revision.md.

DROPPED_CELLS = re.compile(r"(\d+) of (\d+) pdf cells matched neither a row nor a column band of the (\d+)x(\d+) grid")
_current_table: contextvars.ContextVar = contextvars.ContextVar("pdfkb_docling_table", default=None)
_table_notices: list[dict] = []


class TablePageFilter(logging.Filter):
    """Rewrites Docling's dropped-cells warning with the page and table, and records it."""

    def filter(self, record: logging.LogRecord) -> bool:
        match = DROPPED_CELLS.search(record.getMessage())
        if not match:
            return True
        dropped, total, rows, columns = (int(value) for value in match.groups())
        place = _current_table.get()
        notice = {"dropped": dropped, "total": total, "rows": rows, "columns": columns}
        if place:
            notice.update(page=place["page"], table=place["table"], bbox=place["bbox"])
            where = f"página {place['page']} del PDF, tabla {place['table']} de esa página"
        else:
            where = "página desconocida"
        _table_notices.append(notice)
        record.msg = (
            f"Tabla en {where}: {dropped} de {total} textos no cupieron en la cuadrícula de "
            f"{rows}x{columns} y quedaron fuera o en otra celda. Revísala en el PDF (está en tablas_revision.md)."
        )
        record.args = ()
        return True


def track_table_pages() -> None:
    """Teach Docling's table model to tell us which page and table it is reading. Safe to call twice."""
    try:
        from docling.models.stages.table_structure.table_structure_model import TableStructureModel
    except Exception:  # another Docling version: warnings just keep Docling's wording
        return
    if getattr(TableStructureModel.predict_tables, "_pdfkb_tracks_pages", False):
        return
    original = TableStructureModel.predict_tables

    def predict_tables(self, conv_res, pages):
        predictor = getattr(self, "tf_predictor", None)
        if predictor is not None and not getattr(predictor, "_pdfkb_counts_tables", False):
            predict = predictor.multi_table_predict
            scale = getattr(self, "scale", 1) or 1

            def multi_table_predict(page_input, table_bboxes, *args, **kwargs):
                place = _current_table.get()
                if place is not None:
                    place["table"] += 1
                    place["bbox"] = [value / scale for value in table_bboxes[0]] if table_bboxes else None
                return predict(page_input, table_bboxes, *args, **kwargs)

            predictor.multi_table_predict = multi_table_predict
            predictor._pdfkb_counts_tables = True
        results = []
        for page in list(pages):
            token = _current_table.set({"page": page.page_no, "table": 0, "bbox": None})
            try:
                results += list(original(self, conv_res, [page]))
            finally:
                _current_table.reset(token)
        return results

    predict_tables._pdfkb_tracks_pages = True
    TableStructureModel.predict_tables = predict_tables
    table_filter = TablePageFilter()
    for name in ("MatchingPostProcessor", "docling_ibm_models"):
        logging.getLogger(name).addFilter(table_filter)


def item_box(item, document) -> Optional[list[float]]:
    """[left, top, right, bottom] in PDF points from the page's top-left corner, or None."""
    try:
        prov = item.prov[0]
        box = prov.bbox.to_top_left_origin(document.pages[prov.page_no].size.height)
        return [round(box.l, 2), round(box.t, 2), round(box.r, 2), round(box.b, 2)]
    except (AttributeError, IndexError, KeyError, TypeError):
        return None


def table_notice_for(item, document, notices: list[dict]) -> Optional[dict]:
    """The dropped-cells notice that belongs to this table item, matched by page and position."""
    page = item_page(item)
    same_page = [notice for notice in notices if notice.get("page") == page]
    if not same_page:
        return None
    try:
        box = item.prov[0].bbox.to_top_left_origin(document.pages[page].size.height)
        best, best_overlap = None, 0.0
        for notice in same_page:
            if not notice.get("bbox"):
                continue
            left, top, right, bottom = notice["bbox"]
            width = min(box.r, right) - max(box.l, left)
            height = min(box.b, bottom) - max(box.t, top)
            overlap = max(0.0, width) * max(0.0, height)
            if overlap > best_overlap:
                best, best_overlap = notice, overlap
        if best is not None:
            return best
    except Exception:
        pass
    return same_page[0] if len(same_page) == 1 else None


# ---------- quieter first run ----------

QUIET_MESSAGES = ("HF_TOKEN", "hf_xet", "Xet Storage", "unauthenticated requests", "huggingface_hub[hf_xet]")


class QuietDownloadFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        return not any(text in message for text in QUIET_MESSAGES)


def quiet_model_downloads() -> None:
    """Hide Hugging Face's English warnings about tokens and hf_xet; pdfkb already says models download once."""
    for text in QUIET_MESSAGES:
        warnings.filterwarnings("ignore", message=f".*{re.escape(text)}.*")
    quiet = QuietDownloadFilter()
    for name in ("huggingface_hub", "huggingface_hub.utils._http", "huggingface_hub.file_download", "huggingface_hub.utils._auth"):
        logging.getLogger(name).addFilter(quiet)
    for handler in logging.getLogger().handlers:
        handler.addFilter(quiet)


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


def docling_document_to_blocks(document, table_notices: Optional[list[dict]] = None) -> list[Block]:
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
            formula = Block(FORMULA, original or text, page, latex=latex)
            box = item_box(item, document)
            if box:
                formula.extra["bbox"] = box  # where it is on the page, to read it with pix2tex
            blocks.append(formula)
        elif label == "table":
            rows = table_rows(item)
            table = Block(TABLE, "", page, table_rows=rows, caption=caption_of(item, document))
            notice = table_notice_for(item, document, table_notices or [])
            if notice:
                table.extra["review_notes"] = [
                    f"Docling no pudo ubicar {notice['dropped']} de {notice['total']} textos de esta tabla en su "
                    f"cuadrícula de {notice['rows']}x{notice['columns']}: puede faltar un valor o estar en otra celda."
                ]
            blocks.append(table)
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
    quiet_model_downloads()
    track_table_pages()
    converter = build_converter(use_ocr, force_full_page_ocr, with_latex, languages or ["es", "en"], threads)

    blocks: list[Block] = []
    found: Counter = Counter()
    start = first
    while start <= last:
        end = min(start + batch_size - 1, last)
        if on_progress:
            on_progress(f"Docling: páginas {start}-{end} de {last}")
        _table_notices.clear()
        result = converter.convert(str(pdf_path), page_range=(start, end), raises_on_error=False)
        if result.document is None:
            log.warning("Docling no pudo convertir las páginas %s-%s", start, end)
        else:
            found.update(str(getattr(item.label, "value", item.label)) for item, _depth in result.document.iterate_items())
            blocks += docling_document_to_blocks(result.document, list(_table_notices))
        for error in getattr(result, "errors", []) or []:
            log.warning("Docling: %s", getattr(error, "error_message", error))
        start = end + 1
    if on_progress:
        names = {"text": "párrafos", "section_header": "títulos", "formula": "fórmulas", "table": "tablas", "picture": "figuras"}
        detail = ", ".join(f"{found.get(label, 0)} {name}" for label, name in names.items())
        on_progress(f"Docling encontró: {detail}.")
    log.info("Docling, etiquetas encontradas: %s", dict(found))
    return blocks
