"""Split a book into citable chunks.

A chunk never crosses a heading, so it always belongs to one chapter/section,
and it records the pages it spans. That is what lets an app answer
"Das, cap. 3, sección 3.2, p. 45".
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from .blocks import FORMULA, HEADING, TABLE, Block
from .extract import printed_page
from .render import block_to_markdown
from .structure import SectionPath, iterate_with_paths

DEFAULT_MAX_CHARS = 2500
SENTENCE_SPLIT = re.compile(r"(?<=[.!?;:])\s+")


@dataclass
class Chunk:
    book_id: str
    path: SectionPath
    parts: list[str] = field(default_factory=list)
    pages: list[int] = field(default_factory=list)
    formula_ids: list[str] = field(default_factory=list)
    table_ids: list[str] = field(default_factory=list)

    @property
    def size(self) -> int:
        return sum(len(part) for part in self.parts)

    def add(self, text: str, page: int) -> None:
        self.parts.append(text)
        self.pages.append(page)

    def is_empty(self) -> bool:
        return not any(part.strip() for part in self.parts)

    def to_record(self, index: int, book_title: str, page_offset: int) -> dict:
        page_start, page_end = min(self.pages), max(self.pages)
        return {
            "id": f"{self.book_id}-c{index:05d}",
            "book_id": self.book_id,
            "book_title": book_title,
            "chapter": self.path.chapter,
            "section": self.path.section,
            "section_path": self.path.as_list(),
            "page_start": page_start,
            "page_end": page_end,
            "printed_page_start": printed_page(page_start, page_offset),
            "printed_page_end": printed_page(page_end, page_offset),
            "formula_ids": self.formula_ids,
            "table_ids": self.table_ids,
            "text": "\n\n".join(self.parts).strip(),
        }


def split_long_text(text: str, max_chars: int) -> list[str]:
    """Split one very long paragraph at sentence boundaries."""
    if len(text) <= max_chars:
        return [text]
    pieces: list[str] = []
    current = ""
    for sentence in SENTENCE_SPLIT.split(text):
        if current and len(current) + len(sentence) + 1 > max_chars:
            pieces.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        pieces.append(current)
    return pieces


def build_chunks(
    blocks: list[Block],
    book_id: str,
    book_title: str,
    max_chars: int = DEFAULT_MAX_CHARS,
    page_offset: int = 0,
) -> list[dict]:
    chunks: list[Chunk] = []
    current: Optional[Chunk] = None

    def start_chunk(path: SectionPath) -> Chunk:
        chunk = Chunk(book_id=book_id, path=path)
        chunks.append(chunk)
        return chunk

    for block, path in iterate_with_paths(blocks):
        if block.kind == HEADING:
            # A heading always opens a new chunk, and the heading text goes in it
            # so the chunk reads well on its own.
            current = start_chunk(path)
            current.add(block_to_markdown(block), block.page)
            continue
        if current is None:
            current = start_chunk(path)

        rendered = block_to_markdown(block)
        if not rendered:
            continue
        pieces = split_long_text(rendered, max_chars) if block.kind not in (TABLE, FORMULA) else [rendered]
        for piece in pieces:
            if current.size + len(piece) > max_chars and not current.is_empty():
                current = start_chunk(path)
            current.add(piece, block.page)
        if block.kind == FORMULA:
            current.formula_ids.append(block.extra["formula_id"])
        elif block.kind == TABLE:
            current.table_ids.append(block.extra["table_id"])

    records = []
    for chunk in chunks:
        # Drop chunks that only hold a heading with nothing under it.
        if chunk.is_empty() or (len(chunk.parts) == 1 and chunk.parts[0].startswith("#")):
            continue
        records.append(chunk.to_record(len(records) + 1, book_title, page_offset))
    return records
