"""Engine for scanned documents: EasyOCR reads each page and pdfkb puts the text in order itself.

Why it exists: on a scanned SECOP estudio previo (December 2026) EasyOCR read the
words well, but Docling lost or moved whole phrases and the X marks of the check
lists while putting paragraphs and tables together. Here the text that the OCR
returns, with its position, is used directly:

* lines and paragraphs are rebuilt from the positions of the words;
* tables are found from their ruled lines, and each word goes to the cell it sits in.
  Cells that stay empty but have ink (an X, a lone "1") are read again on their own;
* headers and footers repeated on many pages are kept once, on the first page;
* a table cut by a page break is joined with its continuation;
* amounts written in figures and in words ("DOS MILLONES ... ($2.133.333,33)") are
  compared, which catches the "$" read as a 5 or an 8.

No figures: the pictures of a scanned pliego are logos, seals and signatures. For a
scanned book with drawings, Docling is still the better choice.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from ..blocks import HEADING, LIST_ITEM, TABLE, TEXT, Block

log = logging.getLogger(__name__)

RENDER_SCALE = 3.0  # 216 dpi, the same detail Docling's OCR uses
HEADER_BAND = 0.16  # top part of the page where running headers live
FOOTER_BAND = 0.88  # bottom part, from this fraction of the height down
MIN_REPEAT_PAGES = 3

LIST_PATTERN = re.compile(r"^\s*([-•▪●◦]|\d{1,2}[.)]|[a-zA-Z][.)])\s+")
NUMBERED_HEADING = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,3}){0,3})(?:\.?\s+\S|\.[A-ZÁÉÍÓÚÑ]{2})")
NAMED_HEADING = re.compile(r"^\s*(secci[oó]n|cap[ií]tulo|anexo|t[ií]tulo)\s+\S", re.IGNORECASE)
PAGE_NUMBER = re.compile(r"^\s*(p[aá]gina|p[aá]g\.?)?\s*\d{1,3}\s*(de|/)\s*\d{1,3}\s*$", re.IGNORECASE)


# ---------- what the OCR returns for one page ----------


@dataclass
class Word:
    """One piece of text the OCR found: a word or a few words on one line."""

    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    confidence: float = 1.0

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def height(self) -> float:
        return self.y1 - self.y0


@dataclass
class Cell:
    x0: float
    y0: float
    x1: float
    y1: float
    column: int  # first grid column the cell covers
    span: int = 1  # how many grid columns it covers
    words: list[Word] = field(default_factory=list)
    text: str = ""


@dataclass
class Table:
    x0: float
    y0: float
    x1: float
    y1: float
    columns: int
    rows: list[list[Cell]] = field(default_factory=list)

    def contains(self, word: Word) -> bool:
        return self.x0 <= word.cx <= self.x1 and self.y0 <= word.cy <= self.y1


@dataclass
class PageScan:
    number: int  # 1-based page number in the PDF
    width: float
    height: float
    words: list[Word]
    tables: list[Table]


# ---------- tables from their ruled lines ----------


def _positions(profile, threshold: float, offset: int) -> list[int]:
    """Centres of the runs of a 1-D profile that pass the threshold (one per drawn line)."""
    found: list[int] = []
    start = None
    for index, value in enumerate(list(profile) + [0]):
        if value >= threshold and start is None:
            start = index
        elif value < threshold and start is not None:
            found.append(offset + (start + index - 1) // 2)
            start = None
    return found


def _merge_close(values: list[int], gap: int) -> list[int]:
    merged: list[int] = []
    for value in sorted(values):
        if merged and value - merged[-1] <= gap:
            merged[-1] = (merged[-1] + value) // 2
        else:
            merged.append(value)
    return merged


def find_tables(gray) -> tuple[list[Table], object]:
    """Find boxed tables on a page picture. Returns the tables and the mask of their lines."""
    import cv2

    height, width = gray.shape
    ink = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 25, 15)
    horizontal = cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(40, width // 25), 1)))
    vertical = cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(30, height // 80))))
    # Close small breaks in scanned lines.
    horizontal = cv2.dilate(horizontal, cv2.getStructuringElement(cv2.MORPH_RECT, (9, 3)))
    vertical = cv2.dilate(vertical, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 9)))
    grid = cv2.bitwise_or(horizontal, vertical)

    count, _labels, stats, _centroids = cv2.connectedComponentsWithStats(grid, connectivity=8)
    tables: list[Table] = []
    for label in range(1, count):
        x, y, w, h, _area = stats[label]
        if w < width * 0.15 or h < 40:
            continue
        hband = horizontal[y : y + h, x : x + w]
        vband = vertical[y : y + h, x : x + w]
        rows_y = _merge_close(_positions((hband > 0).sum(axis=1), w * 0.12, y), 12)
        cols_x = _merge_close(_positions((vband > 0).sum(axis=0), min(h * 0.5, 35), x), 12)
        if len(rows_y) < 2 or len(cols_x) < 2:
            continue
        table = Table(float(x), float(y), float(x + w), float(y + h), columns=len(cols_x) - 1)
        for top, bottom in zip(rows_y, rows_y[1:]):
            if bottom - top < 18:
                continue
            row: list[Cell] = []
            column = 0
            while column < len(cols_x) - 1:
                # Walk right until a vertical line closes the cell in this row.
                end = column + 1
                while end < len(cols_x) - 1:
                    x_line = cols_x[end]
                    strip = vertical[top + 6 : bottom - 5, max(0, x_line - 4) : x_line + 5]
                    if strip.size and (strip.max(axis=1) > 0).mean() > 0.6:
                        break
                    end += 1
                row.append(
                    Cell(float(cols_x[column]), float(top), float(cols_x[end]), float(bottom), column=column, span=end - column)
                )
                column = end
            table.rows.append(row)
        for piece in split_stacked(table):
            if piece.rows and (piece.columns > 1 or len(piece.rows) > 1):
                tables.append(piece)
    tables.sort(key=lambda table: table.y0)
    return tables, grid


def _inner_edges(row: list[Cell]) -> set[int]:
    return {cell.column for cell in row[1:]}


def split_stacked(table: Table) -> list[Table]:
    """Two tables drawn touching each other (a page header box over a data table) share
    no column lines: cut them apart there."""
    pieces: list[list[list[Cell]]] = [[]]
    last_edges: set[int] = set()
    for row in table.rows:
        now = _inner_edges(row)
        if now and last_edges and not (now & last_edges):
            # Rows of one wide box just above belong with the new table (its title bar).
            moved: list[list[Cell]] = []
            while pieces[-1] and not _inner_edges(pieces[-1][-1]):
                moved.insert(0, pieces[-1].pop())
            pieces.append(moved)
        if now:
            last_edges = now
        pieces[-1].append(row)
    pieces = [rows for rows in pieces if rows]
    if len(pieces) == 1:
        return [table]
    result: list[Table] = []
    for rows in pieces:
        result.append(
            Table(table.x0, rows[0][0].y0, table.x1, rows[-1][0].y1, columns=table.columns, rows=rows)
        )
    return result


# ---------- reading a page ----------


def _box_to_word(box, text: str, confidence: float, dx: float = 0, dy: float = 0, factor: float = 1) -> Word:
    xs = [point[0] for point in box]
    ys = [point[1] for point in box]
    return Word(
        str(text).strip(),
        dx + min(xs) / factor,
        dy + min(ys) / factor,
        dx + max(xs) / factor,
        dy + max(ys) / factor,
        float(confidence),
    )


def _in_cell(word: Word, cell: Cell) -> bool:
    return cell.x0 <= word.cx <= cell.x1 and cell.y0 <= word.cy <= cell.y1


def _ink_box(ink, cell: Cell, margin: int = 7) -> Optional[tuple[int, int, int, int]]:
    """Box around the main ink inside a cell (lines and specks removed), or None when the cell is blank."""
    import cv2

    x0, y0, x1, y1 = int(cell.x0) + margin, int(cell.y0) + margin, int(cell.x1) - margin, int(cell.y1) - margin
    if x1 - x0 < 10 or y1 - y0 < 10:
        return None
    region = ink[y0:y1, x0:x1]
    count, _labels, stats, _centroids = cv2.connectedComponentsWithStats(region, connectivity=8)
    parts = [stats[label] for label in range(1, count) if stats[label][4] >= 25]
    if sum(part[4] for part in parts) < 60:
        return None
    parts.sort(key=lambda part: -part[4])
    left, top, width, height, _area = parts[0]
    right, bottom = left + width, top + height
    # Grow from the biggest stroke to the strokes close to it (letters of the same text).
    grown = True
    while grown:
        grown = False
        for part in parts:
            px, py, pw, ph, _ = part
            if px - 40 <= right and px + pw + 40 >= left and py - 25 <= bottom and py + ph + 25 >= top:
                if px < left or py < top or px + pw > right or py + ph > bottom:
                    left, top = min(left, px), min(top, py)
                    right, bottom = max(right, px + pw), max(bottom, py + ph)
                    grown = True
    return x0 + int(left), y0 + int(top), x0 + int(right), y0 + int(bottom)


def reread_cell(reader, picture, gray, ink, cell: Cell) -> list[Word]:
    """Read one cell on its own: a mark (X, a lone digit) by recognition only, longer text by OCR of the crop."""
    import cv2

    box = _ink_box(ink, cell)
    if box is None:
        return []
    x0, y0, x1, y1 = box
    words: list[Word] = []
    if x1 - x0 < 90 and y1 - y0 < 70:
        area = [[max(0, x0 - 6), x1 + 6, max(0, y0 - 6), y1 + 6]]
        for found_box, text, conf in reader.recognize(gray, horizontal_list=area, free_list=[]):
            if str(text).strip() and conf >= 0.3:
                words.append(_box_to_word(found_box, text, conf))
        return words
    left, top = int(cell.x0) + 5, int(cell.y0) + 5
    crop = picture[top : int(cell.y1) - 5, left : int(cell.x1) - 5]
    crop = cv2.copyMakeBorder(crop, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=(255, 255, 255))
    crop = cv2.resize(crop, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    for found_box, text, conf in reader.readtext(crop):
        if str(text).strip():
            words.append(_box_to_word(found_box, text, conf, dx=left - 20, dy=top - 20, factor=2))
    return words


def read_page(reader, picture, number: int) -> PageScan:
    """OCR one page picture (RGB array) and find its tables."""
    import cv2

    gray = cv2.cvtColor(picture, cv2.COLOR_RGB2GRAY)
    tables, grid = find_tables(gray)
    found = reader.readtext(picture)
    words = [_box_to_word(box, text, conf) for box, text, conf in found if str(text).strip()]
    ink = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 25, 15)
    ink = cv2.bitwise_and(ink, cv2.bitwise_not(cv2.dilate(grid, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)))))

    for table in tables:
        cells = [cell for row in table.rows for cell in row]
        lines = sorted({cell.y0 for cell in cells} | {cell.y1 for cell in cells})[1:-1]
        reread: set[int] = set()
        kept: list[Word] = []
        for word in words:
            if not table.contains(word):
                kept.append(word)
                continue
            # The OCR sometimes joins text of two rows into one box: read those cells again.
            margin = 0.25 * word.height
            if any(word.y0 + margin < line < word.y1 - margin for line in lines):
                for index, cell in enumerate(cells):
                    if word.x0 < cell.x1 and word.x1 > cell.x0 and word.y0 < cell.y1 and word.y1 > cell.y0:
                        reread.add(index)
                continue
            kept.append(word)
        words = kept
        for index, cell in enumerate(cells):
            inside = [word for word in words if _in_cell(word, cell)]
            unsure_mark = len(inside) == 1 and len(inside[0].text) <= 2 and inside[0].confidence < 0.8
            if index in reread or not inside or unsure_mark:
                fresh = reread_cell(reader, picture, gray, ink, cell)
                if unsure_mark and (not fresh or max(w.confidence for w in fresh) <= inside[0].confidence):
                    continue
                if fresh or index in reread:
                    words = [word for word in words if not _in_cell(word, cell)] + fresh
    height, width = gray.shape
    return PageScan(number, float(width), float(height), words, tables)


# ---------- putting the text in order ----------


def group_lines(words: list[Word]) -> list[list[Word]]:
    """Words that share a line, top to bottom, each line left to right."""
    lines: list[list[Word]] = []
    for word in sorted(words, key=lambda w: (w.cy, w.x0)):
        placed = False
        for line in reversed(lines[-3:]):
            top = min(w.y0 for w in line)
            bottom = max(w.y1 for w in line)
            overlap = min(bottom, word.y1) - max(top, word.y0)
            if overlap > 0.5 * min(word.height, bottom - top):
                line.append(word)
                placed = True
                break
        if not placed:
            lines.append([word])
    for line in lines:
        line.sort(key=lambda w: w.x0)
    lines.sort(key=lambda line: min(w.y0 for w in line))
    return lines


def line_text(line: list[Word]) -> str:
    return re.sub(r"\s+", " ", " ".join(w.text for w in line)).strip()


def _join(parts: list[str]) -> str:
    text = ""
    for part in parts:
        if text.endswith("-") and part[:1].islower():
            text = text[:-1] + part
        else:
            text = f"{text} {part}" if text else part
    return text


def _mostly_upper(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(1 for c in letters if c.isupper()) / len(letters) > 0.7


def _is_heading(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    if not letters or len(text) > 160:
        return False
    upper = sum(1 for c in letters if c.isupper()) / len(letters)
    head = text.split(":")[0]
    return upper > 0.7 and (bool(NUMBERED_HEADING.match(text)) or bool(NAMED_HEADING.match(text))) and len(head) < 90


@dataclass
class Item:
    """A paragraph, heading or table placed on its page, before the final block list."""

    top: float
    bottom: float
    block: Block
    signature: frozenset = frozenset()


def _signature(text: str) -> frozenset:
    plain = unicodedata.normalize("NFKD", text.lower())
    return frozenset(word for word in re.findall(r"[a-z]{3,}", plain))


def paragraphs(lines: list[list[Word]], page: int, left: float, right: float) -> list[Item]:
    """Join lines into paragraphs, headings and list items."""
    items: list[Item] = []
    heights = sorted(max(w.y1 for w in line) - min(w.y0 for w in line) for line in lines) or [30.0]
    line_height = heights[len(heights) // 2]
    current: list[list[Word]] = []

    def flush() -> None:
        if not current:
            return
        text = _join([line_text(line) for line in current])
        top = min(w.y0 for w in current[0])
        bottom = max(w.y1 for w in current[-1])
        if PAGE_NUMBER.match(text):
            current.clear()
            return
        if len(current) <= 3 and _is_heading(line_text(current[0])) and all(_mostly_upper(line_text(l)) for l in current):
            block = Block(HEADING, text, page, level=2)
        elif LIST_PATTERN.match(text):
            block = Block(LIST_ITEM, LIST_PATTERN.sub("", text, count=1), page)
        else:
            block = Block(TEXT, text, page)
        items.append(Item(top, bottom, block, _signature(text)))
        current.clear()

    previous: Optional[list[Word]] = None
    for line in lines:
        text = line_text(line)
        if not text:
            continue
        if previous is not None:
            gap = min(w.y0 for w in line) - max(w.y1 for w in previous)
            previous_text = line_text(previous)
            previous_right = max(w.x1 for w in previous)
            short_previous = previous_right < right - (right - left) * 0.15
            starts_new = (
                gap > line_height * 0.75
                or LIST_PATTERN.match(text)
                or _is_heading(text)
                or (_is_heading(previous_text) and not (_mostly_upper(text) and not previous_text.endswith(":")))
                or (short_previous and previous_text.endswith((".", ":", ";")))
            )
            if starts_new:
                flush()
        current.append(line)
        previous = line
    flush()
    return items


def _table_block(rows: list[list[str]], top: float, bottom: float, page: int, spans: list[tuple[float, float]]) -> Optional[Item]:
    # Drop grid columns that are empty in every row (lines drawn only for a few cells).
    columns = max((len(row) for row in rows), default=0)
    keep = [index for index in range(columns) if any(row[index] for row in rows)]
    rows = [[row[index] for index in keep] for row in rows]
    rows = [row for row in rows if any(row)]
    if not rows:
        return None
    block = Block(TABLE, "", page, table_rows=rows)
    if spans:
        # Where each column sits on the page, to join a table with its continuation on the next page.
        block.extra["column_spans"] = [spans[index] for index in keep]
    text = " ".join(" ".join(row) for row in rows)
    return Item(top, bottom, block, _signature(text))


def _column_spans(table: Table) -> list[tuple[float, float]]:
    """Left and right edge of each grid column (a cell that covers several columns shares its width)."""
    spans: list[Optional[tuple[float, float]]] = [None] * table.columns
    for row in table.rows:
        for cell in row:
            if cell.span == 1 or spans[cell.column] is None:
                width = (cell.x1 - cell.x0) / cell.span
                for offset in range(cell.span):
                    if cell.span == 1 or spans[cell.column + offset] is None:
                        spans[cell.column + offset] = (cell.x0 + offset * width, cell.x0 + (offset + 1) * width)
    return [span or (0.0, 0.0) for span in spans]


def table_items(table: Table, page: int) -> list[Item]:
    """The table as one or more TABLE items. A row that is one wide box of running text
    (a boxed heading or paragraph, common in pliegos) comes out as text, not as a table row."""
    items: list[Item] = []
    rows: list[list[str]] = []
    top = table.y0
    width = table.x1 - table.x0

    spans = _column_spans(table)

    def flush(bottom: float) -> None:
        item = _table_block(rows, top, bottom, page, spans)
        if item:
            items.append(item)
        rows.clear()

    for row in table.rows:
        filled = [cell for cell in row if cell.text]
        wide = len(filled) == 1 and (filled[0].x1 - filled[0].x0) >= 0.8 * width
        if wide and (len(filled[0].text) > 120 or _is_heading(filled[0].text)):
            cell = filled[0]
            flush(cell.y0)
            items += paragraphs(group_lines(cell.words), page, cell.x0, cell.x1)
            top = cell.y1
            continue
        cells = [""] * table.columns
        for cell in row:
            cells[cell.column] = cell.text
        rows.append(cells)
    flush(table.y1)
    return items


def lay_out_page(scan: PageScan) -> list[Item]:
    """Paragraphs and tables of one page, top to bottom."""
    loose: list[Word] = []
    for word in scan.words:
        for table in scan.tables:
            if table.contains(word):
                for row in table.rows:
                    for cell in row:
                        if cell.x0 <= word.cx <= cell.x1 and cell.y0 <= word.cy <= cell.y1:
                            cell.words.append(word)
                            break
                    else:
                        continue
                    break
                break
        else:
            loose.append(word)
    for table in scan.tables:
        for row in table.rows:
            for cell in row:
                cell.text = " ".join(line_text(line) for line in group_lines(cell.words))
    items = [item for table in scan.tables for item in table_items(table, scan.number)]
    lines = group_lines(loose)
    if lines:
        left = min(w.x0 for w in loose)
        right = max(w.x1 for w in loose)
        # A table splits the text around it: paragraphs never run across a table.
        cuts = sorted([table.y0 for table in scan.tables] + [scan.height * HEADER_BAND, scan.height * FOOTER_BAND])
        chunk: list[list[Word]] = []
        for line in lines:
            top = min(w.y0 for w in line)
            if chunk and any(max(w.y1 for w in chunk[-1]) <= cut <= top for cut in cuts):
                items += paragraphs(chunk, scan.number, left, right)
                chunk = []
            chunk.append(line)
        items += paragraphs(chunk, scan.number, left, right)
    items.sort(key=lambda item: item.top)
    return items


def _similar(a: frozenset, b: frozenset) -> bool:
    if not a or not b:
        return False
    return len(a & b) / len(a | b) >= 0.5


def drop_repeated_edges(pages: list[tuple[PageScan, list[Item]]]) -> int:
    """Keep running headers and footers only the first time they appear. Returns how many were dropped."""
    if len(pages) < MIN_REPEAT_PAGES:
        return 0
    edge: list[tuple[int, Item]] = []
    for index, (scan, items) in enumerate(pages):
        for item in items:
            if item.bottom <= scan.height * HEADER_BAND or item.top >= scan.height * FOOTER_BAND:
                edge.append((index, item))
    needed = max(MIN_REPEAT_PAGES, int(len(pages) * 0.4))
    repeated: set[int] = set()
    for position, (index, item) in enumerate(edge):
        pages_with_it = {other_index for other_index, other in edge if _similar(item.signature, other.signature)}
        if len(pages_with_it) >= needed:
            repeated.add(position)
    seen: list[frozenset] = []
    dropped = 0
    drop_ids: set[int] = set()
    for position, (index, item) in enumerate(edge):
        if position not in repeated:
            continue
        if any(_similar(item.signature, signature) for signature in seen):
            drop_ids.add(id(item))
            dropped += 1
        else:
            seen.append(item.signature)
            item.block.extra["running"] = True  # kept once; a paragraph may run across it
    for _scan, items in pages:
        items[:] = [item for item in items if id(item) not in drop_ids]
    return dropped


def _number(text: str) -> Optional[tuple[int, ...]]:
    match = NUMBERED_HEADING.match(text)
    return tuple(int(part) for part in match.group(1).split(".")) if match else None


def demote_heading_runs(blocks: list[Block]) -> int:
    """Numbered "headings" one after the other (1., 2., 3. ...) with nothing between them are a
    numbered list, like the documents a contractor must bring, not sections. The list may go
    on after a page break."""
    demoted = 0
    index = 0
    while index < len(blocks):
        run = [index]
        while True:
            last = run[-1]
            following = last + 1
            while following < len(blocks) and blocks[following].extra.get("running"):
                following += 1
            if following >= len(blocks):
                break
            a, b = _number(blocks[last].text), _number(blocks[following].text)
            if (
                blocks[last].kind in (HEADING, LIST_ITEM)
                and blocks[following].kind in (HEADING, LIST_ITEM)
                and a and b and len(a) == len(b) == 1 and b[0] == a[0] + 1
            ):
                run.append(following)
            else:
                break
        if len(run) >= 3:
            for position in run:
                if blocks[position].kind == HEADING:
                    blocks[position].kind = LIST_ITEM
                    blocks[position].level = None
                    demoted += 1
        index = run[-1] + 1
    return demoted


def join_split_paragraphs(blocks: list[Block]) -> int:
    """A paragraph that ends a page without a period and goes on in lowercase on the next page is one paragraph."""
    joined = 0
    result: list[Block] = []
    for block in blocks:
        previous = next((b for b in reversed(result) if not b.extra.get("running")), None)
        if (
            block.kind == TEXT
            and previous is not None
            and previous.kind in (TEXT, LIST_ITEM)
            and previous.page == block.page - 1
            and not previous.text.rstrip().endswith((".", ":", ";", "?", "!"))
            and block.text[:1].islower()
        ):
            previous.text = _join([previous.text, block.text])
            joined += 1
            continue
        result.append(block)
    blocks[:] = result
    return joined


def _match_columns(previous: Block, block: Block) -> Optional[list[int]]:
    """For each column of ``block``, the column of ``previous`` it continues, or None if they don't line up."""
    if len(block.table_rows[0]) == len(previous.table_rows[0]):
        return list(range(len(block.table_rows[0])))
    before = previous.extra.get("column_spans")
    after = block.extra.get("column_spans")
    if not before or not after:
        return None
    mapping: list[int] = []
    for left, right in after:
        overlaps = [max(0.0, min(right, b_right) - max(left, b_left)) for b_left, b_right in before]
        best = max(range(len(before)), key=lambda index: overlaps[index])
        if overlaps[best] < 0.5 * (right - left):
            return None
        mapping.append(best)
    return mapping if len(set(mapping)) == len(mapping) else None


def join_split_tables(blocks: list[Block]) -> int:
    """A table that ends a page and one that starts the next with the same columns are one table."""
    joined = 0
    result: list[Block] = []
    for block in blocks:
        previous = next((b for b in reversed(result) if not b.extra.get("running")), None)
        mapping = None
        if (
            block.kind == TABLE
            and previous is not None
            and previous.kind == TABLE
            and previous.extra.get("last_page", previous.page) == block.page - 1
            and block.table_rows
            and previous.table_rows
        ):
            mapping = _match_columns(previous, block)
        if mapping is not None:
            width = len(previous.table_rows[0])
            rows = []
            for row in block.table_rows:
                placed = [""] * width
                for index, cell in enumerate(row):
                    placed[mapping[index]] = cell
                rows.append(placed)
            if rows and [c.lower() for c in rows[0]] == [c.lower() for c in previous.table_rows[0]]:
                rows = rows[1:]  # the header was printed again
            previous.table_rows.extend(rows)
            previous.extra["last_page"] = block.page
            previous.extra.setdefault("review_notes", []).append(
                f"Unida con su continuación de la página {block.page}; revisa el corte."
            )
            joined += 1
            continue
        result.append(block)
    blocks[:] = result
    return joined


# ---------- amounts in figures and in words ----------

UNITS = {
    "cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
    "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14,
    "quince": 15, "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20,
    "veintiun": 21, "veintiuno": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24,
    "veinticinco": 25, "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29,
    "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80,
    "noventa": 90, "cien": 100, "ciento": 100, "doscientos": 200, "trescientos": 300,
    "cuatrocientos": 400, "quinientos": 500, "seiscientos": 600, "setecientos": 700,
    "ochocientos": 800, "novecientos": 900,
}  # fmt: skip
NUMBER_WORDS = set(UNITS) | {"y", "mil", "millon", "millones", "de"}
AMOUNT = re.compile(r"\(\s*([$Ss]?)\s?(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?)\s*\)")


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def _words_value(words: list[str]) -> Optional[int]:
    total = 0
    group = 0
    seen = False
    for word in words:
        if word in ("y", "de"):
            continue
        if word in UNITS:
            group += UNITS[word]
            seen = True
        elif word == "mil":
            total += (group or 1) * 1000
            group = 0
            seen = True
        elif word in ("millon", "millones"):
            total = (total + (group or 1)) * 1_000_000
            group = 0
            seen = True
        else:
            return None
    return total + group if seen else None


def words_to_number(text: str) -> Optional[float]:
    """'DOS MILLONES CIENTO TREINTA Y TRES MIL ... PESOS CON TREINTA Y TRES CENTAVOS' -> 2133333.33.

    Reads the amount that ends right before the text ends: the words before the last
    "pesos", and the cents between "con" and "centavos" after it.
    """
    words = re.findall(r"[a-z]+", _plain(text))
    pesos_at = max((i for i, w in enumerate(words) if w.startswith("peso")), default=None)
    if pesos_at is None:
        return None
    tail: list[str] = []
    for word in reversed(words[:pesos_at]):
        if word not in NUMBER_WORDS:
            break
        tail.insert(0, word)
    while tail and tail[0] in ("y", "de"):
        tail.pop(0)
    if tail and tail[-1] == "de":  # "UN MILLÓN DE PESOS"
        tail.pop()
    pesos = _words_value(tail)
    if pesos is None:
        return None
    after = words[pesos_at + 1 :]
    cents = 0
    if after[:1] == ["con"] and "centavos" in after:
        cents = _words_value(after[1 : after.index("centavos")]) or 0
    elif any(w not in ("mcte", "m", "cte", "moneda", "corriente", "legal") for w in after):
        return None  # more text after the amount: these words describe something else
    return pesos + cents / 100


def figure_value(digits: str) -> float:
    whole, _, cents = digits.partition(",")
    return int(whole.replace(".", "")) + (int(cents) / (10 ** len(cents)) if cents else 0)


def check_amounts(blocks: list[Block]) -> tuple[list[str], set[str]]:
    """Compare each '... PESOS ($1.234,00)' with its words. Fix a '$' read as 5 or 8. Returns notes and checked amounts."""
    notes: list[str] = []
    checked: set[str] = set()
    for block in blocks:
        if block.kind not in (TEXT, LIST_ITEM):
            continue

        def fix(match: re.Match) -> str:
            sign, digits = match.group(1), match.group(2)
            before = block.text[max(0, match.start() - 400) : match.start()]
            before = re.split(r"[()]", before)[-1]
            spoken = words_to_number(before)
            if spoken is None:
                return match.group(0)
            if abs(figure_value(digits) - spoken) < 0.005:
                checked.add(digits)
                return f"(${digits})" if sign in ("S", "s") else match.group(0)
            # "$2.133.333,33" read as "52.133.333,33": the first digit is the "$".
            if not sign and digits[0] in "58":
                rest = digits[1:].lstrip(".")
                if rest and abs(figure_value(rest) - spoken) < 0.005:
                    checked.add(rest)
                    notes.append(f"Página {block.page}: {digits} corregido a ${rest} (el OCR leyó el $ como {digits[0]}).")
                    return f"(${rest})"
            notes.append(f"Página {block.page}: la cifra {digits} no coincide con el valor en letras; revísala en el PDF.")
            return match.group(0)

        block.text = AMOUNT.sub(fix, block.text)
    # The same amounts in tables, where there are no words to compare with.
    for block in blocks:
        if block.kind != TABLE or not block.table_rows:
            continue
        for row in block.table_rows:
            for index, cell in enumerate(row):
                match = re.fullmatch(r"\s*([58])(\d{1,3}(?:\.\d{3})+,\d{1,2})\s*", cell)
                if match and match.group(2) in checked and match.group(1) + match.group(2) not in checked:
                    row[index] = f"${match.group(2)}"
                    notes.append(f"Página {block.page}: tabla, {cell.strip()} corregido a ${match.group(2)}.")
    return list(dict.fromkeys(notes)), checked


OCR_WORD_FIXES = [
    (re.compile(r"^(\d{1,2}(?:\.\d{1,3}){0,3}\.)(?=[A-ZÁÉÍÓÚÑ]{2})"), r"\1 "),
    (re.compile(r"(?<![\w/])N[I1l]A(?![\w/])"), "N/A"),
    # "natural 0 jurídica": a lone 0 between two words is the conjunction "o".
    (re.compile(r"(?<=[A-Za-zÁÉÍÓÚÑáéíóúñ,] )0(?= [A-Za-zÁÉÍÓÚÑáéíóúñ])"), "o"),
]


def fix_common_misreads(blocks: list[Block]) -> None:
    for block in blocks:
        if block.kind == TABLE and block.table_rows:
            for row in block.table_rows:
                for index, cell in enumerate(row):
                    for pattern, replacement in OCR_WORD_FIXES:
                        cell = pattern.sub(replacement, cell)
                    row[index] = cell
        else:
            for pattern, replacement in OCR_WORD_FIXES:
                block.text = pattern.sub(replacement, block.text)


# ---------- the engine ----------


def build_blocks(scans: list[PageScan], say: Callable[[str], None] = lambda _m: None) -> list[Block]:
    """Turn the OCR of every page into pdfkb blocks."""
    pages = [(scan, lay_out_page(scan)) for scan in scans]
    dropped = drop_repeated_edges(pages)
    blocks = [item.block for _scan, items in pages for item in items]
    joined = join_split_tables(blocks)
    join_split_paragraphs(blocks)
    fix_common_misreads(blocks)
    demote_heading_runs(blocks)
    notes, _checked = check_amounts(blocks)
    for block in blocks:
        block.extra.pop("last_page", None)
        block.extra.pop("running", None)
        block.extra.pop("column_spans", None)
    if dropped:
        say(f"Encabezados y pies repetidos: quité {dropped} (quedan una vez, en su primera página).")
    if joined:
        say(f"Tablas partidas entre páginas: uní {joined}.")
    for note in notes:
        say(f"Cifras: {note}")
    return blocks


_READERS: dict[tuple, object] = {}


def get_reader(languages: list[str]):
    import easyocr

    key = tuple(languages)
    if key not in _READERS:
        _READERS[key] = easyocr.Reader(list(languages), gpu=False, verbose=False)
    return _READERS[key]


def render_pages(pdf_path: Path, first: int, last: int, scale: float = RENDER_SCALE):
    import numpy as np
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(str(pdf_path))
    try:
        for number in range(first, last + 1):
            page = document[number - 1]
            picture = page.render(scale=scale).to_pil().convert("RGB")
            yield number, np.array(picture)
            page.close()
    finally:
        document.close()


def convert_with_ocr(
    pdf_path: Path,
    *,
    languages: Optional[list[str]] = None,
    page_range: Optional[tuple[int, int]] = None,
    threads: int = 4,
    on_progress: Optional[Callable[[str], None]] = None,
    **_unused,
) -> list[Block]:
    """Read every page with EasyOCR and put paragraphs and tables in order from the positions."""
    import pypdfium2 as pdfium

    say = on_progress or (lambda _message: None)
    try:
        import torch

        torch.set_num_threads(max(1, int(threads)))
    except Exception:  # torch is optional here; EasyOCR brings it
        pass
    total = len(pdfium.PdfDocument(str(pdf_path)))
    first, last = page_range or (1, total)
    last = min(last, total)
    reader = get_reader(languages or ["es", "en"])
    scans: list[PageScan] = []
    for number, picture in render_pages(Path(pdf_path), first, last):
        say(f"OCR: página {number} de {last}")
        scans.append(read_page(reader, picture, number))
    return build_blocks(scans, say)
