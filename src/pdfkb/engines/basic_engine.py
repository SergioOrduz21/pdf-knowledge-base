"""Basic engine: fast, no AI models, no downloads (pdfplumber, MIT license).

Use it to try the tool in seconds or for plain-text documents. It finds
headings by font size, keeps simple tables, and skips repeated page headers
and footers. It does NOT read equations: those come out as broken text or not
at all, which is why Docling is the default for textbooks.
It does not do OCR either: scanned PDFs need Docling or Marker.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Callable, Optional

from ..blocks import FIGURE, HEADING, LIST_ITEM, TABLE, TEXT, Block

HEADING_SIZE_RATIO = 1.12
LIST_PATTERN = re.compile(r"^\s*([-•▪●◦]|\d{1,2}[.)]|[a-z][.)])\s+")
DIGITS = re.compile(r"\d+")
EDGE_MARGIN = 60  # points from the top/bottom edge where running headers live
MIN_FIGURE_SIZE = 40  # points; smaller pictures are usually logos or bullets
FIGURE_RESOLUTION = 150  # dpi of the saved figure images


def crop_figures(page) -> list[tuple[float, object]]:
    """Return (top, PIL image) for each embedded picture on the page."""
    figures = []
    for picture in page.images:
        x0, top = max(picture["x0"], 0), max(picture["top"], 0)
        x1, bottom = min(picture["x1"], page.width), min(picture["bottom"], page.height)
        if x1 - x0 < MIN_FIGURE_SIZE or bottom - top < MIN_FIGURE_SIZE:
            continue
        try:
            image = page.crop((x0, top, x1, bottom)).to_image(resolution=FIGURE_RESOLUTION).original
        except Exception:
            continue
        figures.append((top, image))
    return figures


def group_lines(words: list[dict]) -> list[dict]:
    """Join words that share a baseline into lines."""
    lines: list[dict] = []
    for word in sorted(words, key=lambda item: (round(item["top"]), item["x0"])):
        if lines and abs(lines[-1]["top"] - word["top"]) < 3:
            line = lines[-1]
            line["words"].append(word)
            line["bottom"] = max(line["bottom"], word["bottom"])
        else:
            lines.append({"top": word["top"], "bottom": word["bottom"], "words": [word]})
    for line in lines:
        line["words"].sort(key=lambda item: item["x0"])
        line["text"] = " ".join(word["text"] for word in line["words"]).strip()
        sizes = [round(word.get("size", 0), 1) for word in line["words"]]
        line["size"] = max(sizes) if sizes else 0
        line["bold"] = all("bold" in (word.get("fontname") or "").lower() for word in line["words"])
    return lines


def inside_any(word: dict, boxes: list[tuple]) -> bool:
    center_x = (word["x0"] + word["x1"]) / 2
    center_y = (word["top"] + word["bottom"]) / 2
    return any(x0 <= center_x <= x1 and top <= center_y <= bottom for x0, top, x1, bottom in boxes)


def edge_signature(text: str) -> str:
    return DIGITS.sub("#", text.strip().lower())


def convert_with_basic(
    pdf_path: Path,
    page_range: Optional[tuple[int, int]] = None,
    on_progress: Optional[Callable[[str], None]] = None,
    **_unused,
) -> list[Block]:
    import pdfplumber

    pages_data = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        first, last = page_range or (1, len(pdf.pages))
        last = min(last, len(pdf.pages))
        for page_number in range(first, last + 1):
            if on_progress and (page_number - first) % 25 == 0:
                on_progress(f"Básico: página {page_number} de {last}")
            page = pdf.pages[page_number - 1]
            tables = page.find_tables()
            table_boxes = [table.bbox for table in tables]
            words = page.extract_words(extra_attrs=["size", "fontname"], keep_blank_chars=False, use_text_flow=True)
            text_words = [word for word in words if not inside_any(word, table_boxes)]
            pages_data.append(
                {
                    "number": page_number,
                    "height": page.height,
                    "lines": group_lines(text_words),
                    "tables": [(table.bbox[1], table.extract()) for table in tables],
                    "figures": crop_figures(page),
                }
            )

    # Body text size = the most common size weighted by characters.
    size_counter: Counter = Counter()
    for page in pages_data:
        for line in page["lines"]:
            size_counter[line["size"]] += len(line["text"])
    body_size = size_counter.most_common(1)[0][0] if size_counter else 10

    # Running headers/footers: same text (ignoring numbers) near the edge on many pages.
    edge_counter: Counter = Counter()
    for page in pages_data:
        for line in page["lines"]:
            if line["top"] < EDGE_MARGIN or line["bottom"] > page["height"] - EDGE_MARGIN:
                edge_counter[edge_signature(line["text"])] += 1
    repeated = {sig for sig, count in edge_counter.items() if len(pages_data) >= 3 and count >= len(pages_data) * 0.4}

    blocks: list[Block] = []
    for page in pages_data:
        items: list[tuple[float, Block]] = []
        paragraph: list[str] = []
        paragraph_top = 0.0
        previous_bottom: Optional[float] = None

        def flush() -> None:
            if paragraph:
                text = " ".join(paragraph)
                kind = LIST_ITEM if LIST_PATTERN.match(text) else TEXT
                if kind == LIST_ITEM:
                    text = LIST_PATTERN.sub("", text, count=1)
                items.append((paragraph_top, Block(kind, text, page["number"])))
                paragraph.clear()

        for line in page["lines"]:
            text = line["text"]
            if not text:
                continue
            at_edge = line["top"] < EDGE_MARGIN or line["bottom"] > page["height"] - EDGE_MARGIN
            if at_edge and (edge_signature(text) in repeated or text.isdigit()):
                continue
            is_heading = len(text) < 140 and (
                line["size"] >= body_size * HEADING_SIZE_RATIO or (line["bold"] and len(text) < 90 and not text.endswith("."))
            )
            if is_heading:
                flush()
                level_hint = 1 if line["size"] >= body_size * 1.4 else 2
                items.append((line["top"], Block(HEADING, text, page["number"], level=level_hint)))
                previous_bottom = line["bottom"]
                continue
            gap = (line["top"] - previous_bottom) if previous_bottom is not None else 0
            if paragraph and (gap > line["size"] * 0.9 or LIST_PATTERN.match(text)):
                flush()
            if not paragraph:
                paragraph_top = line["top"]
            # Join words split by a hyphen at the end of the line.
            if paragraph and paragraph[-1].endswith("-") and text[:1].islower():
                paragraph[-1] = paragraph[-1][:-1] + text
            else:
                paragraph.append(text)
            previous_bottom = line["bottom"]
        flush()

        for top, rows in page["tables"]:
            clean_rows = [[(cell or "").strip() for cell in row] for row in rows if any(cell for cell in row)]
            if clean_rows:
                items.append((top, Block(TABLE, "", page["number"], table_rows=clean_rows)))

        for top, image in page["figures"]:
            items.append((top, Block(FIGURE, "", page["number"], image=image)))

        items.sort(key=lambda item: item[0])
        blocks += [block for _, block in items]
    return blocks
