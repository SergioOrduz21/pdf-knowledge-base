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
# Contents pages further apart than this are not the same table of contents.
MAX_CONTENTS_GAP = 2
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
    full = sorted(page for page, count in lines_per_page.items() if count >= MIN_CONTENTS_LINES_PER_PAGE)
    # The contents come as a run of pages close together. A lone page deep in the book
    # with a few lines ending in numbers (a list of results, references) is not one.
    runs: list[list[int]] = []
    for page in full:
        if runs and page - runs[-1][-1] <= MAX_CONTENTS_GAP:
            runs[-1].append(page)
        else:
            runs.append([page])
    for run in runs:
        if len(run) < 2 and not pages:
            continue
        if len(run) < 2 and not any(abs(run[0] - page) <= MAX_CONTENTS_GAP for page in pages):
            continue
        # A contents page between two others, or right after the last, can have
        # fewer lines (the rest went into a table or a picture). One line is enough there.
        first, last = run[0], run[-1]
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
    last_section: dict[str, int] = {}  # chapter -> last "N.M" seen as a heading
    current: Optional[str] = None
    for block in result:
        if block.kind == TEXT and SPACED_CHAPTER.match(block.text):
            continue  # "C A P Í T U L O 2": the chapter is opened from its sections
        if block.kind == HEADING and block.level == 1:
            number = chapter_number(block.text)
            if (
                number and number.isdigit() and current and current.isdigit() and int(number) < int(current)
                and not CHAPTER_PATTERN.match(block.text) and NUMBERED_PATTERN.match(block.text)
            ):
                # "1. Tamaño de grano" inside chapter 4: a numbered point, not chapter 1
                fixed.append(Block(HEADING, block.text, block.page, level=3, extra=dict(block.extra, numbered_point=True)))
                continue
            if number and number in opened:
                fixed.append(Block(TEXT, block.text, block.page, extra=dict(block.extra, chapter_label=True)))
                continue
            if number:
                opened.add(number)
                current = number
                if CHAPTER_PATTERN.match(block.text) and number in chapter_titles and len(block.text) < 20:
                    block.text = f"Capítulo {number}: {chapter_titles[number]}"
        elif block.page not in toc_pages and (
            (block.kind == HEADING and block.level and block.level >= 2) or _missed_section(block, current, last_section)
        ):
            numbered = NUMBERED_PATTERN.match(block.text)
            parts = numbered.group(1).split(".") if numbered else []
            if len(parts) == 2:
                number, section = parts[0], int(parts[1])
                if block.kind == HEADING and number == current and section < last_section.get(number, 0):
                    # "2.1 A continuación se muestran ..." after "2.17 Resumen": a problem, not a section
                    fixed.append(Block(TEXT, block.text, block.page, extra=dict(block.extra, numbered_problem=True)))
                    continue
                if block.kind == TEXT:
                    block = Block(HEADING, block.text, block.page, level=2, extra=dict(block.extra, heading_from_text=True))
                if number not in opened:
                    opened.add(number)
                    title = chapter_titles.get(number) or _opener_title(fixed, block.page)
                    label = f"Capítulo {number}: {title}" if title else f"Capítulo {number}"
                    fixed.append(Block(HEADING, label, block.page, level=1, extra={"added_from_sections": True}))
                current = number
                last_section[number] = max(section, last_section.get(number, 0))
        fixed.append(block)
    return fixed


# "C A P Í T U L O 2": the big label on the first page of a chapter, letters spaced out.
SPACED_CHAPTER = re.compile(r"^\s*C\s+A\s+P\s+[ÍI]\s+T\s+U\s+L\s+O\s+\d{1,2}\s*$", re.IGNORECASE)
# "2.1 Introducción" written as plain text: short, starting with a capital, no page number at the end.
SECTION_LINE = re.compile(r"^\s*(\d{1,2})\.(\d{1,3})\s+[A-ZÁÉÍÓÚÑ][^.:]*$")
MAX_SECTION_LINE = 90


def _missed_section(block: Block, current: Optional[str], last_section: dict[str, int]) -> bool:
    """A section title the converter reported as a paragraph, like "2.1 Introducción" on a chapter's first page.

    Only the next section in order counts: "N.1" of a chapter not opened yet, or the
    section after the last one seen in the current chapter. Running heads like
    "9.2 Principios de consolidación 183" end with a page number and do not count.
    """
    if block.kind != TEXT or len(block.text) > MAX_SECTION_LINE:
        return False
    match = SECTION_LINE.match(block.text)
    if not match or match.group(0).rstrip()[-1].isdigit():
        return False
    number, section = match.group(1), int(match.group(2))
    if number == current:
        return section == last_section.get(number, 0) + 1
    return section == 1 and (current is None or not current.isdigit() or int(number) == int(current) + 1)


def _opener_title(fixed: list[Block], page: int) -> Optional[str]:
    """The chapter's name: the short line just before its first section, on the same page."""
    for index in range(len(fixed) - 1, max(-1, len(fixed) - 4), -1):
        previous = fixed[index]
        if previous.page != page or previous.kind not in (TEXT, HEADING):
            return None
        text = previous.text.strip()
        if text.isdigit() or CHAPTER_PATTERN.match(text):
            continue
        if len(text) <= MAX_SECTION_LINE and not text.endswith(".") and not NUMBERED_PATTERN.match(text):
            del fixed[index]
            return text
        return None
    return None
