"""Read text back from where its letters sit on the page.

Some PDFs store the digits of a table cell from right to left: to print "4.750"
they draw "0", then "5", "7", "." and "4", each one at its own place. Docling (and
most text extractors) follow that drawing order, so the cell comes out as
"0 5 7 . 4". The letters are in the right places on the page, only the order in
the file is backwards.

This module reads the letters of a region with pypdfium2, together with their
boxes, and rebuilds the text left to right, line by line, from the positions.
It is only used where the drawing order is backwards, so text that came out
fine is never touched.

Coordinates here are PDF points with the origin at the top-left of the page.
"""

from __future__ import annotations

import re
import statistics
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

# A gap wider than this share of the letter height is a space between words.
SPACE_GAP = 0.15
# Letters whose centres differ less than this share of their height are on one line.
SAME_LINE = 0.5
# Docling sometimes adds a separator when it glues two cells together.
ADDED_SEPARATORS = set(",;|")
# Some fonts store the en dash of "2.65–2.80" as the control code 5.
BROKEN_DASH, EN_DASH = "\x05", "–"


@dataclass(frozen=True)
class Glyph:
    char: str
    left: float
    top: float
    right: float
    bottom: float
    font: str = ""

    @property
    def height(self) -> float:
        return max(self.bottom - self.top, 0.1)

    @property
    def middle_y(self) -> float:
        return (self.top + self.bottom) / 2


Box = tuple[float, float, float, float]  # left, top, right, bottom


def _font_name(textpage, index: int) -> str:
    import ctypes

    import pypdfium2.raw as pdfium_c

    buffer = ctypes.create_string_buffer(128)
    length = pdfium_c.FPDFText_GetFontInfo(textpage.raw, index, buffer, len(buffer), None)
    return buffer.raw[: max(length - 1, 0)].decode("utf-8", errors="replace") if length else ""


def read_page_glyphs(page) -> list[Glyph]:
    """The letters of a pypdfium2 page, in the order the file draws them. Spaces are left out."""
    height = page.get_size()[1]
    import pypdfium2.raw as pdfium_c

    textpage = page.get_textpage()
    try:
        glyphs = []
        # Ask for each letter by its index: the page text from get_text_range() can
        # drop or add characters, and then letters and boxes no longer line up.
        for index in range(textpage.count_chars()):
            if pdfium_c.FPDFText_IsGenerated(textpage.raw, index) == 1:
                continue
            code = pdfium_c.FPDFText_GetUnicode(textpage.raw, index)
            char = chr(code) if 0 < code < 0x110000 else ""
            if not char or char.isspace():
                continue
            # The loose box spans the letter's full advance, so gaps between boxes are real spaces.
            left, bottom, right, top = textpage.get_charbox(index, loose=True)
            char = EN_DASH if char == BROKEN_DASH else char
            glyphs.append(Glyph(char, left, height - top, right, height - bottom, _font_name(textpage, index)))
        return glyphs
    finally:
        textpage.close()


def with_greek(glyphs: list[Glyph]) -> tuple[list[Glyph], bool]:
    """Turn letters drawn with a Greek font but stored as Latin ("r" for ρ) into the Greek letter."""
    from .inspect_pdf import GREEK_FONT_HINTS, SYMBOL_TO_GREEK

    changed = False
    out = []
    for glyph in glyphs:
        font = glyph.font.lower()
        if glyph.char in SYMBOL_TO_GREEK and any(hint in font for hint in GREEK_FONT_HINTS):
            glyph = Glyph(SYMBOL_TO_GREEK[glyph.char], glyph.left, glyph.top, glyph.right, glyph.bottom, glyph.font)
            changed = True
        out.append(glyph)
    return out, changed


def formula_text(glyphs: list[Glyph], box: Box, current: str) -> Optional[str]:
    """A formula's text read from the page, with its Greek letters, or ``None`` to keep ``current``.

    Used when the formula is drawn backwards or has Greek letters stored as Latin.
    The letters must match ``current`` (Greek counted as the Latin letter the file stores).
    """
    inside = glyphs_in(glyphs, box)
    if len(inside) < 2 or any(glyph.right - glyph.left < 0.01 for glyph in inside):
        return None
    plain = text_by_position(inside)
    if not same_letters(plain, current):
        return None
    greek, has_greek = with_greek(inside)
    if not has_greek and not read_backwards(current, plain):
        return None
    text = text_by_position(greek)
    return text if text != current else None


def glyphs_in(glyphs: Iterable[Glyph], box: Box) -> list[Glyph]:
    """The letters whose centre falls inside ``box``, keeping the drawing order."""
    left, top, right, bottom = box
    return [
        glyph for glyph in glyphs
        if left <= (glyph.left + glyph.right) / 2 <= right and top <= glyph.middle_y <= bottom
    ]


def _squeeze(text: str) -> str:
    """The text without spaces or the separators Docling adds, with ligatures split."""
    text = unicodedata.normalize("NFKC", text).translate(DASHES)
    return "".join(c for c in text if not c.isspace() and c not in ADDED_SEPARATORS)


def backwards_letters(current: str, from_page: str) -> tuple[int, int]:
    """How many letters of ``from_page``'s words appear backwards in ``current``, and how many were checked."""
    squeezed = _squeeze(current)
    backwards = checked = 0
    for word in from_page.split():
        word = _squeeze(word)
        if len(word) < 2 or word == word[::-1]:
            continue
        checked += len(word)
        if word[::-1] in squeezed and word not in squeezed:
            backwards += len(word)
    return backwards, checked


def read_backwards(current: str, from_page: str) -> bool:
    """True if ``current`` spells most words of ``from_page`` backwards ("057.4" for "4.750").

    The drawing order in the file is what goes wrong, so this compares Docling's
    text with the text rebuilt from positions instead of trusting any extractor's
    order. Most of the words must be backwards, so one odd glyph box (a bracket,
    a raised letter) never turns a good text around.
    """
    backwards, checked = backwards_letters(current, from_page)
    return checked > 0 and backwards > checked / 2


@dataclass(frozen=True)
class Line:
    text: str
    top: float
    bottom: float

    @property
    def middle_y(self) -> float:
        return (self.top + self.bottom) / 2


def lines_by_position(glyphs: list[Glyph]) -> list[Line]:
    """Group letters into lines (top to bottom) and read each line left to right."""
    return [_line_of(group) for group in _line_groups(glyphs)]


def _line_groups(glyphs: list[Glyph]) -> list[list[Glyph]]:
    """The letters of each line, top to bottom, each line sorted left to right."""
    groups: list[list[Glyph]] = []
    for glyph in sorted(glyphs, key=lambda g: g.middle_y):
        if groups:
            last = groups[-1]
            line_height = statistics.median(g.height for g in last)
            # A brace or bracket that spans several lines is much taller than a letter;
            # its height would pull the next line into this one.
            own_height = glyph.height if glyph.height <= TALL_GLYPH * line_height else line_height
            if abs(glyph.middle_y - statistics.median(g.middle_y for g in last)) < SAME_LINE * max(own_height, line_height):
                last.append(glyph)
                continue
        groups.append([glyph])
    groups = [line for group in groups for line in _unstack(group)]
    for group in groups:
        group.sort(key=lambda g: g.left)
    return groups


# A glyph this many times taller than the letters of its line spans several lines.
TALL_GLYPH = 1.6
# Two letters that share this much of their width sit one above the other.
STACKED_OVERLAP = 0.5
# Inside a stacked group, a jump in height this many letter heights starts a new line.
STACKED_GAP = 0.3


def _stacked(group: list[Glyph]) -> bool:
    """True when some letters of the group sit one above the other, as two lines do."""
    height = statistics.median(g.height for g in group)
    by_left = sorted(group, key=lambda g: g.left)
    for i, glyph in enumerate(by_left):
        for other in by_left[i + 1:]:
            if other.left >= glyph.right:
                break
            shared = min(glyph.right, other.right) - max(glyph.left, other.left)
            narrower = min(glyph.right - glyph.left, other.right - other.left)
            if narrower > 0 and shared >= STACKED_OVERLAP * narrower and abs(glyph.middle_y - other.middle_y) > STACKED_GAP * height:
                return True
    return False


def _unstack(group: list[Glyph]) -> list[list[Glyph]]:
    """Split a group that holds several lines, as when a tall brace or a label centered
    between two lines chains them together, at each jump in height."""
    if len(group) < 2 or not _stacked(group):
        return [group]
    height = statistics.median(g.height for g in group)
    ordered = sorted(group, key=lambda g: g.middle_y)
    lines = [[ordered[0]]]
    for before, after in zip(ordered, ordered[1:]):
        if after.middle_y - before.middle_y > STACKED_GAP * height:
            lines.append([])
        lines[-1].append(after)
    return lines


def _line_of(group: list[Glyph]) -> Line:
    letter_height = statistics.median(g.height for g in group)
    text = group[0].char
    for before, after in zip(group, group[1:]):
        if after.left - before.right > SPACE_GAP * letter_height:
            text += " "
        text += after.char
    return Line(text, min(g.top for g in group), max(g.bottom for g in group))


# A gap this many letter heights wide separates two cells of a table line.
CELL_GAP = 0.6


@dataclass(frozen=True)
class Piece:
    text: str
    left: float
    right: float


def pieces_by_position(glyphs: list[Glyph]) -> list[tuple[Line, list[Piece]]]:
    """Each line (top to bottom) with its pieces of text, split where a wide gap separates two cells."""
    out = []
    for letters in _line_groups(glyphs):
        line = _line_of(letters)
        height = statistics.median(g.height for g in letters)
        pieces: list[list[Glyph]] = [[letters[0]]]
        for before, after in zip(letters, letters[1:]):
            if after.left - before.right > CELL_GAP * height:
                pieces.append([after])
            else:
                pieces[-1].append(after)
        out.append((line, [Piece(_line_of(p).text, p[0].left, max(g.right for g in p)) for p in pieces]))
    return out


def text_by_position(glyphs: list[Glyph]) -> str:
    """Rebuild the text from the letter boxes: lines top to bottom, letters left to right."""
    return " ".join(line.text for line in lines_by_position(glyphs))


# Dashes are written many ways; some fonts even store the en dash as the control code 5.
DASHES = str.maketrans({"\x05": "-", "–": "-", "—": "-", "−": "-", "‐": "-"})


def _letters(text: str) -> Counter:
    return Counter(char for char in unicodedata.normalize("NFKC", text).translate(DASHES) if not char.isspace())


def same_letters(from_page: str, current: str) -> bool:
    """Both texts are made of the same letters, ignoring spaces, ligatures and separators Docling added."""
    page_letters, current_letters = _letters(from_page), _letters(current)
    if page_letters - current_letters:
        return False
    return set((current_letters - page_letters).keys()) <= ADDED_SEPARATORS


def reread(glyphs: list[Glyph], box: Box, current: str) -> Optional[str]:
    """The text of ``box`` in reading order, if ``current`` reads it backwards. ``None`` to keep ``current``.

    The new text must use exactly the letters of ``current``, so a box that does
    not line up with the page never swaps in text from somewhere else.
    """
    inside = glyphs_in(glyphs, box)
    if len(inside) < 2 or any(glyph.right - glyph.left < 0.01 for glyph in inside):
        return None  # a letter without a box can't be placed, so the order can't be trusted
    text = text_by_position(inside)
    if len(text.split()) > len(inside) / 2 and len(inside) > 3:
        return None  # letters stacked one per line: sideways text, not ours to reorder
    if not same_letters(text, current):
        return None
    if not read_backwards(current, text) and not _spaced_palindrome(current, text):
        return None
    return text if text != current else None


def _spaced_palindrome(current: str, from_page: str) -> bool:
    """ "9 . 9" for "9.9": a backwards cell that reads the same both ways, so ``read_backwards``
    can't tell its direction, but Docling still split its letters with spaces."""
    squeezed = _squeeze(current)
    return (
        re.fullmatch(r"\S(?: \S)+", current.strip()) is not None
        and " " not in from_page.strip()
        and squeezed == _squeeze(from_page)
        and squeezed == squeezed[::-1]
    )


def reread_row(glyphs: list[Glyph], boxes: list[Box], currents: list[str]) -> Optional[list[str]]:
    """The texts of a whole table row read by position, when the row reads backwards.

    Docling spreads the letters of a backwards word over the cells it overlaps, so
    no single cell keeps all of its letters and ``reread`` can't fix it. Taken as a
    row, the letters must still be exactly the same; then each cell gets the text
    found inside its own box. ``None`` keeps the row as it is.
    """
    insides = [glyphs_in(glyphs, box) for box in boxes]
    letters = [glyph for inside in insides for glyph in inside]
    if len(letters) < 2 or any(glyph.right - glyph.left < 0.01 for glyph in letters):
        return None
    if len({id(glyph) for glyph in letters}) != len(letters) or len(set(letters)) != len(letters):
        return None  # cells overlap: a letter would end up twice
    texts = [text_by_position(inside) if inside else "" for inside in insides]
    joined_page, joined_current = " ".join(t for t in texts if t), " ".join(c for c in currents if c)
    if not same_letters(joined_page, joined_current) or not same_letters(joined_current, joined_page):
        return None
    if not read_backwards(joined_current, joined_page):
        return None
    return texts if texts != list(currents) else None


class PageGlyphs:
    """Opens the PDF once and reads each page's letters the first time they are asked for."""

    def __init__(self, pdf_path: Path):
        import pypdfium2  # docling already depends on it

        self.pdf = pypdfium2.PdfDocument(str(pdf_path))
        self.pages: dict[int, list[Glyph]] = {}

    def page(self, page_no: int) -> list[Glyph]:
        """Letters of a page, numbered from 1 like Docling does."""
        if page_no not in self.pages:
            if not 1 <= page_no <= len(self.pdf):
                self.pages[page_no] = []
            else:
                page = self.pdf[page_no - 1]
                try:
                    self.pages[page_no] = read_page_glyphs(page)
                finally:
                    page.close()
        return self.pages[page_no]

    def close(self) -> None:
        self.pdf.close()


# ---------- table rows that Docling glued into one ----------

# A row is only split when some cell stacks at least this many lines.
MIN_STACKED_LINES = 3


def stack_rows(cells: list[list[Line]]) -> Optional[list[list[str]]]:
    """Split one table row whose cells each stack several lines into one row per line.

    ``cells`` holds, for each column of the row, the lines found inside that cell.
    Lines of different columns that sit at the same height become one row, so
    "Cuarzo / Caolinita / Ilita" next to "2.65 / 2.6 / 2.8" gives three rows.
    Returns ``None`` when the row doesn't look like several rows glued together.
    """
    counts = [len(lines) for lines in cells]
    if max(counts, default=0) < MIN_STACKED_LINES or sum(1 for count in counts if count >= 2) < 2:
        return None
    placed = sorted(
        ((line, column) for column, lines in enumerate(cells) for line in lines),
        key=lambda pair: pair[0].middle_y,
    )
    groups: list[list[tuple[Line, int]]] = []
    for line, column in placed:
        if groups:
            last = groups[-1]
            middle = statistics.median(other.middle_y for other, _ in last)
            height = max(other.bottom - other.top for other, _ in last)
            if abs(line.middle_y - middle) < 0.6 * max(height, line.bottom - line.top):
                last.append((line, column))
                continue
        groups.append([(line, column)])
    rows = []
    for group in groups:
        row = [""] * len(cells)
        for line, column in sorted(group, key=lambda pair: pair[0].top):
            row[column] = f"{row[column]} {line.text}".strip()
        rows.append(row)
    full_rows = sum(1 for row in rows if sum(1 for cell in row if cell) >= 2)
    if len(rows) < MIN_STACKED_LINES or full_rows * 2 < len(rows):
        return None
    return rows
