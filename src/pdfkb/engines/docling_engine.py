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


# ---------- text the PDF draws from right to left ----------

# Not a warning: the numbers were put back in order from the page. Comparing whole books with
# their PDF showed them right, so it is kept as a fix made, not as a reason to review the table.
NOTE_REORDERED = "Algunas cifras venían al revés en el PDF; las ordené por su posición en la página."
REORDERED_LABELS = {"text", "section_header", "caption", "list_item", "formula", "footnote"}


def _top_left_box(bbox, page_height: float):
    box = bbox.to_top_left_origin(page_height)
    return (box.l, box.t, box.r, box.b)


def reorder_backwards_text(document, page_glyphs) -> set[str]:
    """Fix text that the PDF draws right to left ("0 5 7 . 4" -> "4.750"), reading it by position.

    Changes the Docling items in place and returns the ``self_ref`` of each table
    that had a cell fixed, so the table can say so in its review notes.
    """
    from ..glyphs import formula_text, reread, reread_row

    fixed_tables: set[str] = set()
    for item, _depth in document.iterate_items():
        label = str(getattr(item.label, "value", item.label))
        provenance = getattr(item, "prov", None) or []
        if not provenance:
            continue
        page_no = provenance[0].page_no
        page = document.pages.get(page_no)
        if page is None:
            continue
        glyphs = page_glyphs.page(page_no)
        if not glyphs:
            continue
        height = page.size.height
        if label == "table":
            for cell in getattr(getattr(item, "data", None), "table_cells", None) or []:
                if cell.bbox is None or not (cell.text or "").strip():
                    continue
                text = reread(glyphs, _top_left_box(cell.bbox, height), cell.text)
                if text:
                    cell.text = text
                    fixed_tables.add(item.self_ref)
            if reread_table_rows(item, glyphs, height):
                fixed_tables.add(item.self_ref)
        elif label in REORDERED_LABELS:
            box = _top_left_box(provenance[0].bbox, height)
            original = getattr(item, "orig", None)
            current = original if label == "formula" and original else item.text
            if label == "formula":
                text = formula_text(glyphs, box, current or "")
            else:
                text = reread(glyphs, box, current or "")
            if not text:
                continue
            if original == current:
                item.orig = text
            if item.text == current:
                item.text = text
    return fixed_tables


def reread_table_rows(item, glyphs, height: float) -> bool:
    """Read backwards rows as a whole, for words whose letters Docling split between cells.

    Only rows whose cells each take one row and one column, with their own box.
    Returns True if a row changed.
    """
    from ..glyphs import reread_row

    changed = False
    for row in getattr(getattr(item, "data", None), "grid", None) or []:
        cells = []
        for cell in row:
            if any(cell is seen for seen in cells):
                continue
            cells.append(cell)
        filled = [cell for cell in cells if (cell.text or "").strip()]
        if len(filled) < 2:
            continue
        if any(
            cell.bbox is None
            or cell.end_row_offset_idx - cell.start_row_offset_idx != 1
            or cell.end_col_offset_idx - cell.start_col_offset_idx != 1
            for cell in filled
        ):
            continue
        texts = reread_row(glyphs, [_top_left_box(cell.bbox, height) for cell in filled], [cell.text for cell in filled])
        if texts is None:
            continue
        for cell, text in zip(filled, texts):
            cell.text = text
        changed = True
    return changed


NOTE_REBUILT_ROWS = (
    "Unas filas tenían palabras al revés repartidas entre celdas; las armé de nuevo leyendo la página por posición, "
    "una fila por línea del libro. Compáralas con el PDF."
)
# A row needs rebuilding when at least this many letters of its words came out backwards.
MIN_BACKWARDS_LETTERS = 3
# How many rows to add on each side of a bad stretch when its letters don't add up yet.
MAX_BAND_GROWTH = 2


def _cell_key(cell) -> tuple[int, int]:
    return (cell.start_row_offset_idx, cell.start_col_offset_idx)


def _unique_cells(rows) -> list:
    seen, cells = set(), []
    for row in rows:
        for cell in row:
            if _cell_key(cell) not in seen:
                seen.add(_cell_key(cell))
                cells.append(cell)
    return cells


def rebuild_backwards_rows(grid, glyphs, height: float, page_no: int = 0) -> list[tuple[int, int, list[list[str]]]]:
    """Rows to read again from the page where Docling left words backwards across cells.

    Some tables come out of Docling with rows that don't follow the book's lines (one
    Docling row takes two lines of the book) and with the letters of backwards words
    spread over several cells, like "0 0 2 úm. N" for "Núm. 200". Cell by cell or row by
    row the letters never add up, so the earlier fixes can't touch them.

    Here a stretch of such rows is read from the page as it is printed: one row per
    line, and each piece of a line (text set apart by a wide gap) goes to the column
    whose cells cover it most. It is used only if the stretch has exactly the letters
    Docling put in those rows, so nothing comes from outside the table. Returns
    ``(first_row, last_row, new_rows)`` for each stretch.
    """
    from ..glyphs import _squeeze, backwards_letters, glyphs_in, pieces_by_position, same_letters

    if not grid or not glyphs:
        return []
    columns = len(grid[0])
    tops: dict[int, float] = {}
    bottoms: dict[int, float] = {}
    lefts: dict[int, float] = {}
    rights: dict[int, float] = {}
    boxes = []
    for cell in _unique_cells(grid):
        if cell.bbox is None:
            continue
        left, top, right, bottom = _top_left_box(cell.bbox, height)
        boxes.append((left, top, right, bottom))
        row, end_row = cell.start_row_offset_idx, cell.end_row_offset_idx - 1
        tops[row] = min(tops.get(row, top), top)
        bottoms[end_row] = max(bottoms.get(end_row, bottom), bottom)
        if cell.end_col_offset_idx - cell.start_col_offset_idx == 1:
            column = cell.start_col_offset_idx
            lefts[column] = min(lefts.get(column, left), left)
            rights[column] = max(rights.get(column, right), right)
    if not boxes:
        return []
    table_box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    lines = pieces_by_position(glyphs_in(glyphs, table_box))

    def lines_between(first: int, last: int):
        if first not in tops or last not in bottoms:
            return None
        return [(line, pieces) for line, pieces in lines if tops[first] <= line.middle_y <= bottoms[last]]

    def text_of(first: int, last: int) -> str:
        cells = [c for c in _unique_cells(grid[first:last + 1]) if (c.text or "").strip()]
        return " ".join(c.text for c in cells)

    def spills(first: int, last: int) -> bool:
        return any(
            c.start_row_offset_idx < first or c.end_row_offset_idx - 1 > last
            for c in _unique_cells(grid[first:last + 1])
        )

    bad = []
    for index in range(len(grid)):
        band = lines_between(index, index)
        if not band:
            continue
        page_text = " ".join(line.text for line, _pieces in band)
        backwards, _checked = backwards_letters(text_of(index, index), page_text)
        if backwards >= MIN_BACKWARDS_LETTERS:
            bad.append(index)
    def scrambled(index: int) -> bool:
        """A piece of the printed line that Docling's row doesn't have in one go (split or turned around)."""
        band = lines_between(index, index)
        if not band:
            return False
        row_text = _squeeze(text_of(index, index))
        return any(
            len(_squeeze(piece.text)) >= MIN_BACKWARDS_LETTERS and _squeeze(piece.text) not in row_text
            for _line, pieces in band
            for piece in pieces
        )

    stretches: list[list[int]] = []
    for index in bad:
        if stretches and index <= stretches[-1][1] + 1:
            stretches[-1][1] = max(stretches[-1][1], index)
        else:
            stretches.append([index, index])
    # Rows next to a backwards one that are also jumbled belong to the same stretch.
    for stretch in stretches:
        while stretch[1] + 1 < len(grid) and scrambled(stretch[1] + 1):
            stretch[1] += 1
        while stretch[0] - 1 >= 0 and scrambled(stretch[0] - 1):
            stretch[0] -= 1

    def column_of(piece) -> int:
        best, best_overlap = 0, 0.0
        for column in range(columns):
            if column not in lefts:
                continue
            overlap = min(piece.right, rights[column]) - max(piece.left, lefts[column])
            if overlap > best_overlap:
                best, best_overlap = column, overlap
        if best_overlap > 0:
            return best
        middle = (piece.left + piece.right) / 2
        known = [c for c in range(columns) if c in lefts]
        return min(known, key=lambda c: abs((lefts[c] + rights[c]) / 2 - middle)) if known else 0

    found = []
    taken = -1
    for first, last in stretches:
        if last <= taken:
            continue
        for growth in range(MAX_BAND_GROWTH + 1):
            start, end = max(first - growth, taken + 1), min(last + growth, len(grid) - 1)
            band = lines_between(start, end)
            if not band or spills(start, end):
                continue
            page_text = " ".join(line.text for line, _pieces in band)
            current = text_of(start, end)
            if not (same_letters(page_text, current) and same_letters(current, page_text)):
                continue
            rows = []
            for _line, pieces in band:
                row = [""] * columns
                for piece, column in _spread(pieces, [column_of(piece) for piece in pieces], columns):
                    row[column] = f"{row[column]} {piece.text}".strip()
                rows.append(row)
            found.append((start, end, rows))
            taken = end
            break
        else:
            log.info(
                "Tabla de la página %s: las filas %s a %s siguen con texto al revés, pero sus letras no cuadran con "
                "la página y las dejé como venían.", page_no, first + 1, last + 1,
            )
    return found


def _spread(pieces: list, columns_of: list[int], columns: int) -> list[tuple]:
    """Move a piece that shares its column with the piece next to it into the empty
    column beside it, so that values printed apart stay apart. Docling's columns are
    the widest seen in the whole table, so where the table changes layout halfway down
    (like the AASHTO table) one column can cover two values of the same line."""
    placed = list(columns_of)
    changed = True
    while changed:
        changed = False
        for i in range(len(placed) - 1):
            if placed[i] != placed[i + 1]:
                continue
            right = placed[i + 1] + 1
            left = placed[i] - 1
            if right < columns and right not in placed and (i + 2 == len(placed) or placed[i + 2] > right):
                placed[i + 1] = right
                changed = True
            elif left >= 0 and left not in placed and (i == 0 or placed[i - 1] < left):
                placed[i] = left
                changed = True
    return list(zip(pieces, placed))


NOTE_SPLIT_ROWS = "Una fila juntaba varias filas del libro; la separé según la altura de cada línea. Compárala con el PDF."


def split_stacked_rows(document, page_glyphs, rebuilt: Optional[set] = None) -> dict[str, list[list[str]]]:
    """Rows to use instead of Docling's for tables where one row holds several rows of the book.

    Returns the new rows by table ``self_ref``; tables that need nothing are left out.
    Tables with rows read again from the page (``rebuild_backwards_rows``) also go in
    ``rebuilt``, so they get their own note.
    """
    from ..glyphs import glyphs_in, lines_by_position, same_letters, stack_rows

    fixed: dict[str, list[list[str]]] = {}
    for item, _depth in document.iterate_items():
        if str(getattr(item.label, "value", item.label)) != "table" or not getattr(item, "prov", None):
            continue
        page_no = item.prov[0].page_no
        page = document.pages.get(page_no)
        glyphs = page_glyphs.page(page_no) if page is not None else []
        grid = getattr(getattr(item, "data", None), "grid", None) or []
        if not glyphs or not grid:
            continue
        new_rows: list[list[str]] = []
        changed = False
        replaced = {first: (last, rows) for first, last, rows in rebuild_backwards_rows(grid, glyphs, page.size.height, page_no)}
        if replaced and rebuilt is not None:
            rebuilt.add(item.self_ref)
        skip_to = -1
        for row_index, row in enumerate(grid):
            if row_index <= skip_to:
                continue
            if row_index in replaced:
                skip_to, rows = replaced[row_index]
                new_rows.extend(rows)
                changed = True
                continue
            texts = [(cell.text or "").strip() for cell in row]
            cells_lines = []
            usable = True
            for cell in row:
                if not (cell.text or "").strip():
                    cells_lines.append([])
                    continue
                if cell.bbox is None or cell.start_row_offset_idx != row_index or cell.end_row_offset_idx != row_index + 1:
                    usable = False
                    break
                lines = lines_by_position(glyphs_in(glyphs, _top_left_box(cell.bbox, page.size.height)))
                if not same_letters(" ".join(line.text for line in lines), cell.text):
                    usable = False
                    break
                cells_lines.append(lines)
            stacked = stack_rows(cells_lines) if usable else None
            if stacked:
                new_rows.extend(stacked)
                changed = True
            else:
                new_rows.append(texts)
        if changed:
            fixed[item.self_ref] = new_rows
    return fixed


NOTE_MERGED_ROWS = "Un valor había quedado solo en la fila de abajo; lo subí a la fila de su nombre. Compáralo con el PDF."


def merge_orphan_rows(rows: list[list[str]]) -> Optional[list[list[str]]]:
    """Put back a value that Docling left alone in the row below its name.

    "Hornblenda | (empty)" followed by "(empty) | 3.0-3.47" becomes one row. The
    lone row must have no name and fill exactly the cells left empty above it.
    Returns ``None`` when no row needed it.
    """
    merged: list[list[str]] = []
    changed = False
    for row in rows:
        if merged and row and not row[0].strip():
            above = merged[-1]
            filled = {index for index, text in enumerate(row) if text.strip()}
            empty_above = {index for index, text in enumerate(above) if not text.strip()}
            if (
                filled
                and len(above) == len(row)
                and above[0].strip()
                and filled == empty_above
            ):
                merged[-1] = [row[index] if index in filled else text for index, text in enumerate(above)]
                changed = True
                continue
        merged.append(list(row))
    return merged if changed else None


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


def docling_document_to_blocks(
    document,
    table_notices: Optional[list[dict]] = None,
    reordered_tables: Optional[set[str]] = None,
    split_rows: Optional[dict[str, list[list[str]]]] = None,
    rebuilt_tables: Optional[set[str]] = None,
) -> list[Block]:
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
            rows = (split_rows or {}).get(getattr(item, "self_ref", None)) or table_rows(item)
            orphans_merged = merge_orphan_rows(rows)
            if orphans_merged:
                rows = orphans_merged
            table = Block(TABLE, "", page, table_rows=rows, caption=caption_of(item, document))
            notice = table_notice_for(item, document, table_notices or [])
            if notice:
                table.extra["review_notes"] = [
                    f"Docling no pudo ubicar {notice['dropped']} de {notice['total']} textos de esta tabla en su "
                    f"cuadrícula de {notice['rows']}x{notice['columns']}: puede faltar un valor o estar en otra celda."
                ]
            if getattr(item, "self_ref", None) in (reordered_tables or set()):
                table.extra.setdefault("fixed_notes", []).append(NOTE_REORDERED)
            if getattr(item, "self_ref", None) in (rebuilt_tables or set()):
                table.extra.setdefault("review_notes", []).append(NOTE_REBUILT_ROWS)
            elif getattr(item, "self_ref", None) in (split_rows or {}):
                table.extra.setdefault("review_notes", []).append(NOTE_SPLIT_ROWS)
            if orphans_merged:
                table.extra.setdefault("review_notes", []).append(NOTE_MERGED_ROWS)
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

    from ..glyphs import PageGlyphs

    page_glyphs = PageGlyphs(pdf_path)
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
            reordered: set[str] = set()
            split_rows: dict[str, list[list[str]]] = {}
            rebuilt: set[str] = set()
            try:
                reordered = reorder_backwards_text(result.document, page_glyphs)
                split_rows = split_stacked_rows(result.document, page_glyphs, rebuilt)
            except Exception as error:  # a fix-up must never cost the whole book
                log.warning("No pude revisar las letras por posición en las páginas %s-%s: %s", start, end, error)
            blocks += docling_document_to_blocks(result.document, list(_table_notices), reordered, split_rows, rebuilt)
        for error in getattr(result, "errors", []) or []:
            log.warning("Docling: %s", getattr(error, "error_message", error))
        start = end + 1
    page_glyphs.close()
    if on_progress:
        names = {"text": "párrafos", "section_header": "títulos", "formula": "fórmulas", "table": "tablas", "picture": "figuras"}
        detail = ", ".join(f"{found.get(label, 0)} {name}" for label, name in names.items())
        on_progress(f"Docling encontró: {detail}.")
    log.info("Docling, etiquetas encontradas: %s", dict(found))
    return blocks
