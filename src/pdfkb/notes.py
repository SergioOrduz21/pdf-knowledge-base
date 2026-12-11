"""Split a book into Obsidian notes of a readable size.

Rules:

* One folder per chapter, with a chapter note (its first text plus links to its sections).
* One note per section (level-2 heading, e.g. "3.2 ...").
* A section longer than ``max_lines`` is split into parts ("parte 1 de 3"). Cuts go
  between subsections when possible, otherwise between paragraphs. A formula, a table
  or a figure is one block, so it is never cut in half. A heading always stays with
  the text that follows it.
* Every note keeps book, chapter, section and page range in its properties, and links
  to the previous and next note and to its chapter.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .blocks import HEADING, TEXT, Block
from .render import block_to_markdown, blocks_to_markdown

DEFAULT_MAX_LINES = 500
MIN_MAX_LINES = 50
CHAPTER_FOLDER_LENGTH = 45
NOTE_NAME_LENGTH = 55


@dataclass
class Note:
    name: str  # file name without .md
    folder: str  # chapter folder name, relative to chapters/
    title: str
    chapter: str
    chapter_index: int
    section: Optional[str]
    section_index: int
    blocks: list[Block]
    part: int = 1
    parts: int = 1
    children: list["Note"] = field(default_factory=list)  # sections listed in a chapter note

    @property
    def relative_path(self) -> str:
        return f"chapters/{self.folder}/{self.name}"


def clamp_max_lines(max_lines: Optional[int]) -> int:
    if not max_lines:
        return DEFAULT_MAX_LINES
    return max(int(max_lines), MIN_MAX_LINES)


def block_cost(block: Block) -> int:
    """Lines the block takes in the note: its own lines, a blank line and maybe a page marker."""
    rendered = block_to_markdown(block)
    return len(rendered.splitlines()) + 1 if rendered else 0


def units_cost(blocks: list[Block], previous_page: Optional[int] = None) -> int:
    """Lines these blocks take; a page marker is counted when the page changes."""
    cost = 0
    page = previous_page
    for block in blocks:
        if block.page != page:
            page = block.page
            cost += 2  # <!-- página N --> plus blank line
        cost += block_cost(block)
    return cost


def glue_blocks(blocks: list[Block]) -> list[list[Block]]:
    """Group blocks that must stay together: a heading with what follows,
    and a sentence ending in ':' with the formula, table or figure it introduces."""
    units: list[list[Block]] = []
    pending: list[Block] = []
    for block in blocks:
        pending.append(block)
        if block.kind == HEADING:
            continue
        if block.kind == TEXT and block.text.rstrip().endswith(":"):
            continue
        units.append(pending)
        pending = []
    if pending:
        if units:
            units[-1].extend(pending)
        else:
            units.append(pending)
    return units


def split_at_subsections(blocks: list[Block]) -> list[list[Block]]:
    """Cut a section at its subsection headings (level 3 or deeper)."""
    groups: list[list[Block]] = [[]]
    for block in blocks:
        if block.kind == HEADING and (block.level or 0) >= 3 and groups[-1]:
            groups.append([])
        groups[-1].append(block)
    return [group for group in groups if group]


def split_into_parts(blocks: list[Block], max_lines: int) -> list[list[Block]]:
    """Split one section into balanced parts of at most ``max_lines`` lines when possible."""
    total = units_cost(blocks)
    if total <= max_lines:
        return [blocks]
    units: list[list[Block]] = []
    for subsection in split_at_subsections(blocks):
        if units_cost(subsection) <= max_lines:
            units.append(subsection)
        else:
            units.extend(glue_blocks(subsection))
    count = math.ceil(total / max_lines)
    target = total / count
    parts: list[list[Block]] = [[]]
    current = 0
    for unit in units:
        previous_page = parts[-1][-1].page if parts[-1] else None
        cost = units_cost(unit, previous_page)
        too_big = current + cost > max_lines
        past_target = current + cost / 2 > target and len(parts) < count
        if parts[-1] and (too_big or past_target):
            parts.append([])
            current = 0
            cost = units_cost(unit)
        parts[-1].extend(unit)
        current += cost
    return [part for part in parts if part]


def split_by_heading_level(blocks: list[Block], level: int) -> list[list[Block]]:
    """Cut at headings of exactly ``level``. The first group holds what comes before."""
    groups: list[list[Block]] = [[]]
    for block in blocks:
        if block.kind == HEADING and block.level == level:
            groups.append([])
        groups[-1].append(block)
    return groups


def short_name(value: str, max_length: int) -> str:
    """Safe file name cut at a word boundary, so names stay readable."""
    from .store import safe_filename

    name = safe_filename(value, 1000)
    if len(name) <= max_length:
        return name
    cut = name[:max_length]
    if " " in cut[max_length // 2 :]:
        cut = cut[: cut.rindex(" ")]
    return cut.rstrip(" .,;:-")


def name_with_part(base: str, part: int, parts: int) -> str:
    name = short_name(base, NOTE_NAME_LENGTH)
    return f"{name} (parte {part} de {parts})" if parts > 1 else name


def plan_notes(blocks: list[Block], max_lines: int = DEFAULT_MAX_LINES) -> list[Note]:
    """Return the notes in reading order. Chapter notes carry their sections in ``children``."""
    max_lines = clamp_max_lines(max_lines)
    notes: list[Note] = []
    chapter_number = 0
    for chapter_blocks in split_by_heading_level(blocks, 1):
        if not chapter_blocks:
            continue
        first = chapter_blocks[0]
        if first.kind == HEADING and first.level == 1:
            chapter_number += 1
            index, label = chapter_number, first.text
        else:
            index, label = 0, "Inicio"
        folder = short_name(f"{index:02d} {label}", CHAPTER_FOLDER_LENGTH)
        intro, *sections = split_by_heading_level(chapter_blocks, 2)
        chapter_notes: list[Note] = []
        intro_parts = split_into_parts(intro, max_lines) if intro else [[]]
        for part_number, part in enumerate(intro_parts, start=1):
            chapter_notes.append(
                Note(
                    name=name_with_part(f"{index:02d}.00 {label}", part_number, len(intro_parts)),
                    folder=folder,
                    title=label,
                    chapter=label,
                    chapter_index=index,
                    section=None,
                    section_index=0,
                    blocks=part,
                    part=part_number,
                    parts=len(intro_parts),
                )
            )
        section_notes: list[Note] = []
        for section_number, section_blocks in enumerate(sections, start=1):
            section_title = section_blocks[0].text
            parts = split_into_parts(section_blocks, max_lines)
            for part_number, part in enumerate(parts, start=1):
                section_notes.append(
                    Note(
                        name=name_with_part(f"{index:02d}.{section_number:02d} {section_title}", part_number, len(parts)),
                        folder=folder,
                        title=section_title,
                        chapter=label,
                        chapter_index=index,
                        section=section_title,
                        section_index=section_number,
                        blocks=part,
                        part=part_number,
                        parts=len(parts),
                    )
                )
        chapter_notes[-1].children = section_notes
        notes.extend(chapter_notes)
        notes.extend(section_notes)
    return notes


def link(book_id: str, note: Note, label: Optional[str] = None) -> str:
    text = label or display_title(note)
    return f"[[{book_id}/{note.relative_path}|{text}]]"


def display_title(note: Note) -> str:
    return f"{note.title} (parte {note.part} de {note.parts})" if note.parts > 1 else note.title


def navigation(book_id: str, notes: list[Note], position: int, chapter_note: Note, index_name: str) -> str:
    note = notes[position]
    items = []
    if position > 0:
        items.append("← " + link(book_id, notes[position - 1]))
    if note.section is None:
        items.append(f"↑ [[{book_id}/{index_name}|Índice del libro]]")
    elif position == 0 or notes[position - 1] is not chapter_note:
        items.append("↑ " + link(book_id, chapter_note, f"Capítulo: {chapter_note.title}"))
    if position + 1 < len(notes):
        items.append(link(book_id, notes[position + 1]) + " →")
    return " · ".join(items)


def write_notes(
    book_dir: Path,
    metadata: dict,
    blocks: list[Block],
    page_offset: int = 0,
    max_lines: int = DEFAULT_MAX_LINES,
) -> list[Note]:
    from .store import frontmatter, note_fields, page_span, safe_filename

    notes = plan_notes(blocks, max_lines)
    book_id = metadata["book_id"]
    index_name = safe_filename(metadata["title"])
    chapters_dir = book_dir / "chapters"
    chapter_note_for: dict[int, Note] = {}
    for note in notes:
        if note.section is None and note.part == 1:
            chapter_note_for[note.chapter_index] = note

    for position, note in enumerate(notes):
        chapter_note = chapter_note_for[note.chapter_index]
        fields = note_fields(
            metadata,
            title=display_title(note),
            chapter=note.chapter,
            chapter_index=note.chapter_index,
            section=note.section,
            section_index=note.section_index or None,
            part=note.part if note.parts > 1 else None,
            parts=note.parts if note.parts > 1 else None,
            **page_span(note.blocks, page_offset),
        )
        nav = navigation(book_id, notes, position, chapter_note, index_name)
        body = blocks_to_markdown(note.blocks, page_offset=page_offset) if note.blocks else ""
        if note.part > 1:
            body = f"*{note.title}, continuación (parte {note.part} de {note.parts})*\n\n" + body
        if note.children:
            lines = ["## Secciones de este capítulo", ""]
            for child in note.children:
                pages = page_span(child.blocks, 0)
                where = f" (pp. PDF {pages['pdf_page_start']}-{pages['pdf_page_end']})" if pages else ""
                lines.append(f"- {link(book_id, child)}{where}")
            body = (body.rstrip() + "\n\n" if body.strip() else "") + "\n".join(lines) + "\n"
        folder = chapters_dir / note.folder
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{note.name}.md").write_text(
            frontmatter(fields) + nav + "\n\n" + body.rstrip() + "\n\n---\n" + nav + "\n", encoding="utf-8"
        )
    return notes
