"""Parse Markdown (as produced by Marker) back into blocks with page numbers."""

from __future__ import annotations

import re

from ..blocks import FIGURE, FORMULA, HEADING, LIST_ITEM, TABLE, TEXT, Block

# Marker's page separator when paginate_output is on: "{12}-----...". Page ids start at 0.
PAGE_SEPARATOR = re.compile(r"^\s*\{(\d+)\}-{8,}\s*$")
HEADING_LINE = re.compile(r"^(#{1,6})\s+(.*)$")
LIST_LINE = re.compile(r"^\s*([-*+]|\d+[.)])\s+(.*)$")
TABLE_LINE = re.compile(r"^\s*\|.*\|\s*$")
TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
IMAGE_LINE = re.compile(r"^\s*!\[([^\]]*)\]\(([^)]*)\)\s*$")
EMPHASIS = re.compile(r"(\*\*|__)(.*?)\1")
HTML_TAGS = re.compile(r"</?(span|sup|sub|br|b|i)[^>]*>", re.IGNORECASE)


def clean_inline(text: str) -> str:
    text = HTML_TAGS.sub("", text)
    return EMPHASIS.sub(r"\2", text).strip()


def split_table_row(line: str) -> list[str]:
    stripped = line.strip().strip("|")
    return [clean_inline(cell) for cell in re.split(r"(?<!\\)\|", stripped)]


def markdown_to_blocks(markdown: str, first_page: int = 1) -> list[Block]:
    blocks: list[Block] = []
    page = first_page
    lines = markdown.splitlines()
    index = 0
    paragraph: list[str] = []

    def flush() -> None:
        if paragraph:
            blocks.append(Block(TEXT, clean_inline(" ".join(paragraph)), page))
            paragraph.clear()

    while index < len(lines):
        line = lines[index]
        separator = PAGE_SEPARATOR.match(line)
        if separator:
            flush()
            page = int(separator.group(1)) + 1
            index += 1
            continue
        if not line.strip():
            flush()
            index += 1
            continue
        heading = HEADING_LINE.match(line)
        if heading:
            flush()
            blocks.append(Block(HEADING, clean_inline(heading.group(2)), page, level=len(heading.group(1))))
            index += 1
            continue
        if line.strip().startswith("$$"):
            flush()
            body = line.strip()[2:]
            if body.endswith("$$") and len(body) >= 2:
                latex = body[:-2]
                index += 1
            else:
                collected = [body] if body else []
                index += 1
                while index < len(lines) and "$$" not in lines[index]:
                    collected.append(lines[index])
                    index += 1
                if index < len(lines):
                    tail = lines[index].split("$$")[0]
                    if tail.strip():
                        collected.append(tail)
                    index += 1
                latex = "\n".join(collected)
            latex = latex.strip()
            blocks.append(Block(FORMULA, latex, page, latex=latex or None))
            continue
        if TABLE_LINE.match(line):
            flush()
            rows = []
            while index < len(lines) and TABLE_LINE.match(lines[index]):
                if not TABLE_RULE.match(lines[index]):
                    rows.append(split_table_row(lines[index]))
                index += 1
            blocks.append(Block(TABLE, "", page, table_rows=rows))
            continue
        image = IMAGE_LINE.match(line)
        if image:
            flush()
            blocks.append(Block(FIGURE, "", page, caption=image.group(1) or None, extra={"src": image.group(2)}))
            index += 1
            continue
        list_item = LIST_LINE.match(line)
        if list_item:
            flush()
            blocks.append(Block(LIST_ITEM, clean_inline(list_item.group(2)), page))
            index += 1
            continue
        paragraph.append(line.strip())
        index += 1
    flush()
    return blocks
