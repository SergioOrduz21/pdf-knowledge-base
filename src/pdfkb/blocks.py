"""Common block model shared by every conversion engine.

Each engine (Docling, Marker) turns a PDF into a flat list of ``Block`` objects
in reading order. Everything after that (sections, chunks, formulas, tables)
works only with this list, so engines can be swapped freely.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any, Optional

# Allowed block kinds
HEADING = "heading"
TEXT = "text"
LIST_ITEM = "list_item"
FORMULA = "formula"
TABLE = "table"
FIGURE = "figure"
CAPTION = "caption"
FOOTNOTE = "footnote"

BLOCK_KINDS = {HEADING, TEXT, LIST_ITEM, FORMULA, TABLE, FIGURE, CAPTION, FOOTNOTE}


@dataclass
class Block:
    """One piece of content from the PDF, with the page it came from."""

    kind: str
    text: str
    page: int  # 1-based PDF page number
    level: Optional[int] = None  # heading level (1 = chapter) when kind == "heading"
    latex: Optional[str] = None  # formula in LaTeX when kind == "formula"
    table_rows: Optional[list[list[str]]] = None  # first row = header when kind == "table"
    caption: Optional[str] = None
    extra: dict = field(default_factory=dict)
    # Picture of a figure (PIL image) while converting; saved to disk by the store, never to JSON.
    image: Any = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.kind not in BLOCK_KINDS:
            raise ValueError(f"Unknown block kind: {self.kind}")
        self.text = (self.text or "").strip()

    def to_dict(self) -> dict:
        data = {item.name: getattr(self, item.name) for item in fields(self) if item.name != "image"}
        return {key: value for key, value in data.items() if value not in (None, {}, [])}
