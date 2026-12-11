"""Work out chapter / section levels from heading text.

PDF converters often report every heading with the same level, so the level is
inferred from how the heading is written:

* "Capítulo 3 ...", "Chapter 3 ...", "Appendix A"  -> level 1 (chapter)
* "3 Shallow foundations"                           -> level 1
* "3.2 Bearing capacity"                            -> level 2 (section)
* "3.2.1 General shear failure"                     -> level 3 (subsection)
* anything else keeps the engine's level (default 2)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable, Optional

from .blocks import HEADING, Block

MAX_LEVEL = 4

CHAPTER_PATTERN = re.compile(
    r"^\s*(cap[ií]tulo|chapter|cap\.|ch\.|unidad|unit|parte|part)\s+([0-9]+|[ivxlcdm]+)\b",
    re.IGNORECASE,
)
APPENDIX_PATTERN = re.compile(r"^\s*(ap[eé]ndice|appendix|anexo|annex)\b", re.IGNORECASE)
NUMBERED_PATTERN = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,3}){0,3})\.?\s+[^\d\s]")


def infer_heading_level(text: str, engine_level: Optional[int] = None) -> int:
    """Return 1 for chapters, 2 for sections, 3+ for subsections."""
    if CHAPTER_PATTERN.match(text) or APPENDIX_PATTERN.match(text):
        return 1
    numbered = NUMBERED_PATTERN.match(text)
    if numbered:
        parts = numbered.group(1).split(".")
        return min(len(parts), MAX_LEVEL)
    if engine_level:
        return max(2, min(engine_level, MAX_LEVEL))
    return 2


def chapter_number(title: str) -> Optional[str]:
    """Extract "3" from "Chapter 3 ..." or "3.2 ...", if present."""
    match = CHAPTER_PATTERN.match(title)
    if match:
        return match.group(2).upper() if match.group(2).isalpha() else match.group(2)
    numbered = NUMBERED_PATTERN.match(title)
    if numbered:
        return numbered.group(1).split(".")[0]
    return None


def assign_heading_levels(blocks: Iterable[Block], document_title: Optional[str] = None) -> list[Block]:
    """Set ``level`` on every heading block. The document title becomes level 0."""
    result: list[Block] = []
    for block in blocks:
        if block.kind == HEADING:
            if block.extra.get("is_title") or (
                document_title and block.text.strip().lower() == document_title.strip().lower()
            ):
                block.level = 0
            else:
                block.level = infer_heading_level(block.text, block.level)
        result.append(block)
    return result


@dataclass
class SectionPath:
    """Where in the book a block sits: chapter > section > subsection."""

    titles: list[str] = field(default_factory=list)  # index 0 = chapter

    @property
    def chapter(self) -> Optional[str]:
        return self.titles[0] if self.titles and self.titles[0] else None

    @property
    def section(self) -> Optional[str]:
        deeper = [title for title in self.titles[1:] if title]
        return deeper[-1] if deeper else None

    def as_list(self) -> list[str]:
        return [title for title in self.titles if title]

    def copy(self) -> "SectionPath":
        return SectionPath(list(self.titles))

    def enter(self, title: str, level: int) -> None:
        """Move into a heading of the given level (1-based)."""
        index = max(level, 1) - 1
        while len(self.titles) <= index:
            self.titles.append("")
        self.titles = self.titles[: index + 1]
        self.titles[index] = title


def iterate_with_paths(blocks: Iterable[Block]) -> Iterable[tuple[Block, SectionPath]]:
    """Yield each block together with the section path it belongs to."""
    path = SectionPath()
    for block in blocks:
        if block.kind == HEADING and block.level:
            path.enter(block.text, block.level)
        yield block, path.copy()
