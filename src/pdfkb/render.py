"""Turn blocks into Markdown text."""

from __future__ import annotations

from typing import Iterable, Optional

from .blocks import CAPTION, FIGURE, FOOTNOTE, FORMULA, HEADING, LIST_ITEM, TABLE, Block


def escape_cell(value: str) -> str:
    return " ".join(str(value).split()).replace("|", "\\|")


def table_to_markdown(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    width = max(len(row) for row in rows)
    padded = [list(row) + [""] * (width - len(row)) for row in rows]
    header, body = padded[0], padded[1:]
    lines = [
        "| " + " | ".join(escape_cell(cell) for cell in header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    lines += ["| " + " | ".join(escape_cell(cell) for cell in row) + " |" for row in body]
    return "\n".join(lines)


PDF_TEXT_LABEL = "LaTeX dudoso. Texto tal cual del PDF (sin signos ni rayas de fracción):"


def formula_to_markdown(block: Block) -> str:
    formula_id = block.extra.get("formula_id", "")
    tag = f"<!-- fórmula {formula_id} -->\n" if formula_id else ""
    if block.latex:
        text = f"{tag}$$\n{block.latex}\n$$"
        if block.extra.get("latex_check") and block.text.strip():
            # The LaTeX may be misread: keep the PDF's own letters and numbers next to it (the PDF
            # loses the signs and fraction bars, the LaTeX keeps them; together they can be understood).
            text += f"\n\n{PDF_TEXT_LABEL}\n\n```texto-pdf\n{block.text.strip()}\n```"
        return text
    # No LaTeX: keep the raw text in a code block so it is clearly "unverified".
    return f"{tag}```formula\n{block.text}\n```"


def block_to_markdown(block: Block) -> str:
    if block.kind == HEADING:
        level = block.level if block.level is not None else 2
        hashes = "#" * min(max(level, 1), 6)
        return f"{hashes} {block.text}"
    if block.kind == LIST_ITEM:
        return f"- {block.text}"
    if block.kind == FORMULA:
        return formula_to_markdown(block)
    if block.kind == TABLE:
        table_id = block.extra.get("table_id", "")
        tag = f"<!-- tabla {table_id} -->\n" if table_id else ""
        caption = f"*{block.caption}*\n\n" if block.caption else ""
        body = table_to_markdown(block.table_rows or []) or block.text
        return f"{tag}{caption}{body}"
    if block.kind == FIGURE:
        caption = block.caption or block.text
        text = f"*{caption} · p. {block.page}*" if caption else f"*Figura sin título · p. {block.page}*"
        image_file = block.extra.get("image_file")
        # Obsidian embed; file names are unique per book so Obsidian finds them anywhere in the vault.
        return f"![[{image_file}]]\n{text}" if image_file else text
    if block.kind == CAPTION:
        return f"*{block.text}*"
    if block.kind == FOOTNOTE:
        return f"<small>{block.text}</small>"
    return block.text


def page_marker(page: int, printed_page: Optional[int] = None) -> str:
    label = f"página {page}"
    if printed_page is not None and printed_page != page:
        label += f" (impresa {printed_page})"
    return f"<!-- {label} -->"


def blocks_to_markdown(
    blocks: Iterable[Block],
    with_page_markers: bool = True,
    page_offset: int = 0,
) -> str:
    parts: list[str] = []
    current_page: Optional[int] = None
    for block in blocks:
        if with_page_markers and block.page != current_page:
            current_page = block.page
            parts.append(page_marker(block.page, block.page - page_offset if page_offset else None))
        rendered = block_to_markdown(block)
        if rendered:
            parts.append(rendered)
    return "\n\n".join(parts).strip() + "\n"
