"""Collect formulas and tables into separate records for human review."""

from __future__ import annotations

from typing import Optional

from .blocks import FIGURE, FORMULA, TABLE, TEXT, Block
from .structure import iterate_with_paths

CONTEXT_CHARS = 300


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


def extract_records(blocks: list[Block], book_id: str, page_offset: int = 0) -> tuple[list[dict], list[dict]]:
    """Return (formulas, tables) as lists of dicts with source references."""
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
            formulas.append(
                {
                    "id": block.extra["formula_id"],
                    "latex": block.latex,
                    "raw_text": block.text,
                    "has_latex": bool(block.latex),
                    "context_before": previous_text[-CONTEXT_CHARS:],
                    "equation_number": block.extra.get("equation_number"),
                    "review_status": "pendiente",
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
                    "review_status": "pendiente",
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
