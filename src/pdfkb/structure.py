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

from .blocks import HEADING, LIST_ITEM, TEXT, Block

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


# ---------- table of contents and chapter openings ----------

# "1 Ingeniería geotécnica: desde el principio 1" or "2.13 Gravedad específica 33":
# a heading that ends with the page number is a line of the table of contents.
CONTENTS_LINE = re.compile(r"^\s*(?:\d{1,2}(?:\.\d{1,3}){0,3}\.?\s+)?\D.*?\s(\d{1,4})\s*$")
CONTENTS_CHAPTER = re.compile(r"^\s*(\d{1,2})\.?\s+(\D.*?)\s+\d{1,4}\s*$")
CONTENTS_TITLE = re.compile(r"^\s*(contenido|[ií]ndice( general)?|contents|table of contents|sumario)\s*$", re.IGNORECASE)
# A page with this many contents lines among its headings is a contents page.
MIN_CONTENTS_LINES_PER_PAGE = 3
# A chapter heading that names a page this much further on is a contents line.
FAR_AHEAD_PAGES = 30


def contents_pages(blocks: list[Block]) -> set[int]:
    """Pages that hold the table of contents."""
    lines_per_page: dict[int, int] = {}
    pages: set[int] = set()
    for block in blocks:
        if block.kind == HEADING and CONTENTS_TITLE.match(block.text):
            pages.add(block.page)
        if block.kind in (HEADING, TEXT, LIST_ITEM) and CONTENTS_LINE.match(block.text):
            lines_per_page[block.page] = lines_per_page.get(block.page, 0) + 1
    pages |= {page for page, count in lines_per_page.items() if count >= MIN_CONTENTS_LINES_PER_PAGE}
    if pages:
        # A contents page between two others, or right after the last, can have
        # fewer lines (the rest went into a table or a picture). One line is enough there.
        first, last = min(pages), max(pages)
        pages |= {page for page in lines_per_page if first <= page <= last + 1}
    return pages


def far_ahead_contents_line(block: Block, page_offset: int = 0) -> bool:
    """A "N Title PAGE" heading that points far ahead of where it sits, like "18 Pilotes 533" on page 15.

    A chapter's own opening never ends in a page number much bigger than its page.
    """
    match = CONTENTS_CHAPTER.match(block.text)
    if not match:
        return False
    target = int(re.findall(r"(\d{1,4})\s*$", block.text)[0])
    return target > block.page + page_offset + FAR_AHEAD_PAGES


def fix_contents_and_chapters(blocks: list[Block]) -> list[Block]:
    """Keep the table of contents from becoming chapters, and open chapters where they really start.

    Many books list "1 Title 1", "2 Title 15" ... in the table of contents, and the
    converter reports those lines as headings. They became one empty chapter each
    and the whole book ended up in the last one. Here they turn into plain text.

    Then, when a numbered section like "2.1 Introducción" appears and chapter 2 has
    not been opened, a chapter heading is added right before it, named from the
    table of contents ("Capítulo 2: Origen de los depósitos ...") when known.
    A later "CAPÍTULO 2" heading for the same chapter is kept as text.
    """
    toc_pages = contents_pages(blocks)
    chapter_titles: dict[str, str] = {}
    result: list[Block] = []
    for block in blocks:
        in_contents = block.page in toc_pages or (block.kind == HEADING and far_ahead_contents_line(block))
        if in_contents and block.kind == HEADING and block.level != 0:
            match = CONTENTS_CHAPTER.match(block.text)
            if match:
                chapter_titles.setdefault(match.group(1), match.group(2).strip())
            block = Block(TEXT, block.text, block.page, extra=dict(block.extra, contents_line=True))
        result.append(block)

    fixed: list[Block] = []
    opened: set[str] = set()
    for block in result:
        if block.kind == HEADING and block.level == 1:
            number = chapter_number(block.text)
            if number and number in opened:
                fixed.append(Block(TEXT, block.text, block.page, extra=dict(block.extra, chapter_label=True)))
                continue
            if number:
                opened.add(number)
                if CHAPTER_PATTERN.match(block.text) and number in chapter_titles and len(block.text) < 20:
                    block.text = f"Capítulo {number}: {chapter_titles[number]}"
        elif block.kind == HEADING and block.level and block.level >= 2 and block.page not in toc_pages:
            numbered = NUMBERED_PATTERN.match(block.text)
            if numbered and "." in numbered.group(1):
                number = numbered.group(1).split(".")[0]
                if number not in opened:
                    opened.add(number)
                    title = chapter_titles.get(number)
                    label = f"Capítulo {number}: {title}" if title else f"Capítulo {number}"
                    fixed.append(Block(HEADING, label, block.page, level=1, extra={"added_from_sections": True}))
        fixed.append(block)
    return fixed
