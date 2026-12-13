"""Collect formulas and tables into separate records for human review."""

from __future__ import annotations

import re
from typing import Optional

from .blocks import FIGURE, FORMULA, TABLE, TEXT, Block
from .structure import iterate_with_paths

CONTEXT_CHARS = 300

MATH_SIGNS = re.compile(r"[=<>≤≥±×÷√∑∫∂∆Δ^/+*]|\b(log|ln|sen|sin|cos|tan|exp)\b")
WORD = re.compile(r"[^\W\d_]{3,}")
# "D60 0.41 mm" or "Cu = 4.56": a symbol with a number, i.e. a result, not an equation.
RESULT = re.compile(r"^\s*[^\W\d_][\w]{0,4}\s*=?\s*[-+]?\d+(?:[.,]\d+)?\s*[^\W\d_%]{0,4}\.?\s*%?\s*$")



def has_greek(text: str) -> bool:
    """True once the Greek letters are already in the text, so no legend is needed."""
    return any("\u0370" <= char <= "\u03ff" for char in text or "")


def formula_priority(text: str, latex: Optional[str], equation_number: Optional[str] = None) -> tuple[str, Optional[str]]:
    """("baja", reason) for "formulas" that are prose, a single result or an unnumbered step, else ("normal", None).

    Numbered equations like (3.4) are the ones a later chapter or a calculation
    refers to, so they are reviewed first.
    """
    raw = (text or "").strip()
    if not latex:
        if RESULT.match(raw):
            return "baja", "parece un resultado numérico, no una ecuación"
        tokens = raw.split()
        words = WORD.findall(raw)
        if tokens and not MATH_SIGNS.search(raw) and len(words) >= max(2, 0.6 * len(tokens)):
            return "baja", "parece texto, no una ecuación"
    if equation_number is None and raw:
        return "baja", "no tiene número de ecuación; suele ser un paso de un ejemplo"
    return "normal", None


def printed_page(page: int, page_offset: int) -> Optional[int]:
    """PDF page 25 with offset 12 is printed page 13 (front matter not counted)."""
    if not page_offset:
        return None
    value = page - page_offset
    return value if value > 0 else None


def label_ids(blocks: list[Block]) -> None:
    """Give each formula and table a stable id (f0001, t0001) in reading order."""
    formula_count = 0
    table_count = 0
    figure_count = 0
    for block in blocks:
        if block.kind == FORMULA:
            formula_count += 1
            block.extra["formula_id"] = f"f{formula_count:04d}"
        elif block.kind == TABLE:
            table_count += 1
            block.extra["table_id"] = f"t{table_count:04d}"
        elif block.kind == FIGURE:
            figure_count += 1
            block.extra["figure_id"] = f"fig{figure_count:04d}"


def extract_records(
    blocks: list[Block],
    book_id: str,
    page_offset: int = 0,
    greek_pages: Optional[dict] = None,
) -> tuple[list[dict], list[dict]]:
    """Return (formulas, tables) as lists of dicts with source references.

    ``greek_pages`` maps a PDF page to the Greek letters that page stores as Latin
    ({"r": "ρ"}), from :func:`pdfkb.inspect_pdf.inspect_pdf`.
    """
    greek_pages = {int(page): letters for page, letters in (greek_pages or {}).items()}
    formulas: list[dict] = []
    tables: list[dict] = []
    previous_text = ""
    for block, path in iterate_with_paths(blocks):
        source = {
            "book_id": book_id,
            "page": block.page,
            "printed_page": printed_page(block.page, page_offset),
            "chapter": path.chapter,
            "section": path.section,
        }
        if block.kind == FORMULA:
            priority, reason = formula_priority(block.text, block.latex, block.extra.get("equation_number"))
            formulas.append(
                {
                    "id": block.extra["formula_id"],
                    "latex": block.latex,
                    "raw_text": block.text,
                    "has_latex": bool(block.latex),
                    "context_before": previous_text[-CONTEXT_CHARS:],
                    "equation_number": block.extra.get("equation_number"),
                    "review_status": "revisar" if block.extra.get("latex_check") else "pendiente",
                    "latex_reader": block.extra.get("latex_reader") or ("docling" if block.latex else None),
                    "latex_check": block.extra.get("latex_check"),
                    "priority": priority,
                    "priority_reason": reason,
                    "greek_letters": {} if block.latex or has_greek(block.text) else greek_pages.get(block.page, {}),
                    **source,
                }
            )
        elif block.kind == TABLE:
            rows = block.table_rows or []
            tables.append(
                {
                    "id": block.extra["table_id"],
                    "caption": block.caption,
                    "rows": len(rows),
                    "columns": max((len(row) for row in rows), default=0),
                    "csv_file": f"tables/{block.extra['table_id']}_p{block.page:04d}.csv",
                    "context_before": previous_text[-CONTEXT_CHARS:],
                    "review_notes": list(block.extra.get("review_notes", [])),
                    "fixed_notes": list(block.extra.get("fixed_notes", [])),
                    "review_status": "revisar" if block.extra.get("review_notes") else "pendiente",
                    **source,
                }
            )
        elif block.kind == TEXT:
            previous_text = block.text
    return formulas, tables


def extract_figure_records(blocks: list[Block], book_id: str, page_offset: int = 0) -> list[dict]:
    figures = []
    for block, path in iterate_with_paths(blocks):
        if block.kind == FIGURE:
            figures.append(
                {
                    "id": block.extra["figure_id"],
                    "caption": block.caption,
                    "image_file": block.extra.get("image_file"),
                    "book_id": book_id,
                    "page": block.page,
                    "printed_page": printed_page(block.page, page_offset),
                    "chapter": path.chapter,
                    "section": path.section,
                }
            )
    return figures
