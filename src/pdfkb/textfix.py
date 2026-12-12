"""Small repairs of text that PDF converters get wrong, shared by every engine.

* "específi ca", "fl uido": the "fi" and "fl" ligatures come out followed by a space.
* "mi￾nerales": a hyphenation mark (U+FFFE or a soft hyphen) is left where a word
  was split at the end of a line.
* "r e s o j D": text printed sideways in a table comes out reversed, one letter at a
  time. :func:`fix_reversed_cell` turns it back into "Djoser" when it can tell.

Everything here only fixes text; it never decides structure.
"""

from __future__ import annotations

import re
from typing import Optional

# A word that ends in a "fi"/"fl" ligature followed by a space and the rest of the word.
LIGATURE_SPLIT = re.compile(r"(?<![^\W\d_])([^\W\d_]*?(?:fi|fl|Fi|Fl|FI|FL)) (?=[a-záéíóúñü])")
# Line-break hyphenation marks some PDFs keep in the text layer.
BREAK_MARKS = re.compile(r"[￾­]\s*")
# Some fonts store the en dash of a range ("2.65–2.80") as the control code 5.
BROKEN_DASH = re.compile(r"(?<=\d)\s*\x05\s*(?=\d)")
# Three or more single characters separated by single spaces: "r e s o j D", "0 5 8 . 0".
SPACED_LETTERS = re.compile(r"(?<!\S)(\S(?: \S){2,})(?!\S)")
DIGIT_LETTER = re.compile(r"(?<=\d)(?=[^\W\d_])|(?<=[^\W\d_.])(?=\d)")


def clean_text(text: Optional[str]) -> Optional[str]:
    """Join split ligatures and hyphenation marks. Returns ``None`` unchanged."""
    if not text:
        return text
    text = BREAK_MARKS.sub("", text)
    text = BROKEN_DASH.sub("–", text)
    return LIGATURE_SPLIT.sub(r"\1", text)


def _looks_reversed(spaced: str) -> Optional[bool]:
    """True if a letter-spaced run reads right to left, False if left to right, None if unsure."""
    joined = spaced.replace(" ", "")
    if joined[-1].isupper() and not joined[0].isupper():
        return True  # "resojD" -> "Djoser"
    if joined[0].isupper() and not joined[-1].isupper():
        return False
    if joined[0] in ".,;:)]" and joined[-1] not in ".,;:)]":
        return True  # ".xám04" -> "40máx."
    if re.fullmatch(r"\d+\.\d*0", joined) and re.fullmatch(r"0\d.*", joined):
        return True  # "058.0" -> "0.850"
    return None


def fix_reversed_cell(text: str) -> tuple[str, bool]:
    """Turn letter-spaced, right-to-left runs back into normal text.

    Returns the new text and whether anything was reversed. Runs whose direction
    can't be told are left as they are.
    """
    changed = False

    def repair(match: re.Match) -> str:
        nonlocal changed
        spaced = match.group(1)
        if _looks_reversed(spaced) is not True:
            return spaced
        changed = True
        reversed_text = spaced.replace(" ", "")[::-1]
        return DIGIT_LETTER.sub(" ", reversed_text)

    return SPACED_LETTERS.sub(repair, text), changed


def has_letter_spaced_run(text: str) -> bool:
    """A run like "a b c d" is usually sideways text the converter could not read."""
    return bool(SPACED_LETTERS.search(text))


# ---------- whole blocks ----------

NUMBER = re.compile(r"\d+(?:[.,]\d+)?(?:\s*[-–]\s*\d+(?:[.,]\d+)?)?")
# A cell with this many separate numbers usually holds several rows glued together.
MANY_NUMBERS_IN_CELL = 4

NOTE_REVERSED = "Había texto girado que salía al revés; lo di vuelta. Compáralo con el PDF."
NOTE_SPACED = "Hay texto con letras separadas (probablemente girado) que no pude leer bien."
NOTE_NO_HEADER = (
    "La tabla empieza con números y no tiene fila de títulos. En el PDF los títulos pueden estar "
    "dibujados como figura y no como texto; agrégalos a mano si los necesitas."
)
NUMBER_CELL = re.compile(r"[\d.,\s–\-]+")
NOTE_MERGED = "Algunas celdas juntan varias filas o quedaron sueltas en su propia fila. Revisa la tabla en el PDF."


def add_review_note(block, note: str) -> None:
    notes = block.extra.setdefault("review_notes", [])
    if note not in notes:
        notes.append(note)


# "Tabla 4.1" read into the first cell instead of the caption.
TABLE_LABEL = re.compile(r"^\s*(?:Tabla|Table)\s+\d+(?:\.\d+)*[a-z]?\.?(?=\s|$)\s*", re.IGNORECASE)


def move_label_to_caption(block) -> None:
    """Take "Tabla 4.1" out of the first cell and make sure the caption starts with it."""
    rows = block.table_rows or []
    if not rows or not rows[0]:
        return
    first = rows[0][0] or ""
    match = TABLE_LABEL.match(first)
    if not match:
        return
    label = match.group(0).strip()
    rows[0][0] = first[match.end():].strip()
    caption = (block.caption or "").strip()
    if not caption:
        block.caption = label
    elif not TABLE_LABEL.match(caption):
        block.caption = f"{label} {caption}"


def check_table(block) -> None:
    """Fix reversed cells and flag tables that look badly read."""
    move_label_to_caption(block)
    rows = block.table_rows or []
    reversed_any = False
    spaced_any = False
    for row in rows:
        for column, cell in enumerate(row):
            cell = clean_text(cell or "") or ""
            cell, changed = fix_reversed_cell(cell)
            reversed_any |= changed
            spaced_any |= has_letter_spaced_run(cell)
            row[column] = cell
    if reversed_any:
        add_review_note(block, NOTE_REVERSED)
    if spaced_any:
        add_review_note(block, NOTE_SPACED)
    columns = max((len(row) for row in rows), default=0)
    first_row = [cell for cell in (rows[0] if rows else []) if (cell or "").strip()]
    if len(rows) >= 2 and columns >= 2 and first_row and all(NUMBER_CELL.fullmatch(cell) for cell in first_row):
        add_review_note(block, NOTE_NO_HEADER)
    if len(rows) >= 2 and columns >= 2:
        crowded = any(len(NUMBER.findall(cell or "")) >= MANY_NUMBERS_IN_CELL for row in rows[1:] for cell in row)
        lonely = any(
            sum(1 for cell in row if (cell or "").strip()) == 1 and len(set(c for c in row if c)) == 1 and not row[0]
            for row in rows[1:]
        )
        if crowded or lonely:
            add_review_note(block, NOTE_MERGED)


def clean_blocks(blocks: list) -> list:
    """Apply the text repairs to every block, and check every table."""
    from .blocks import TABLE

    for block in blocks:
        block.text = clean_text(block.text) or ""
        block.caption = clean_text(block.caption)
        if block.kind == TABLE:
            check_table(block)
    return blocks
