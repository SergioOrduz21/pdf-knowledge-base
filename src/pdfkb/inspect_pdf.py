"""Look at a PDF before converting it.

* Does it have selectable text, or is it a scan that needs OCR? A page with no text
  only counts as scanned when a picture covers most of it; blank separator pages
  and short dedication pages don't switch OCR on.
* Which printed page number does each PDF page carry? Read from the page header or
  footer ("16 Capítulo 2: ..." or "... del suelo 17"), so notes can say "p. 37 del
  PDF (impresa 16)" without the user counting front pages.
* Which pages draw Greek letters with a font that stores them as Latin letters
  ("r" that is really ρ)? Those formulas need checking against the PDF.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# A page with fewer real characters than this is treated as "no text layer".
MIN_CHARS_PER_PAGE = 40
# If fewer than this share of pages have text, the whole PDF is treated as scanned.
MIN_TEXT_PAGE_RATIO = 0.6
# A page without text is a scan only if pictures cover at least this share of it.
MIN_SCAN_IMAGE_RATIO = 0.5

# Printed page numbers in a header or footer line: "16 Capítulo 2: ..." / "... del suelo 17".
LEADING_NUMBER = re.compile(r"^\s*(\d{1,4})\s+[^\d\s.]")
TRAILING_NUMBER = re.compile(r"[^\d\s.,]\s+(\d{1,4})\s*$")
ALONE_NUMBER = re.compile(r"^\s*(\d{1,4})\s*$")
# The offset is trusted when at least this many pages agree on it.
MIN_OFFSET_VOTES = 3
MIN_OFFSET_SHARE = 0.4

# Fonts that draw Greek letters but store them as Latin letters (Symbol encoding).
GREEK_FONT_HINTS = ("grk", "greek", "symbol", "mathematicalpi", "universalgreek")
SYMBOL_TO_GREEK = dict(
    zip(
        "abgdezhqiklmnxoprstufcywjvDFGLPSWQYXU",
        "αβγδεζηθικλμνξοπρστυφχψωϕϖΔΦΓΛΠΣΩΘΨΞΥ",
    )
)


@dataclass
class PageInfo:
    chars: int = 0
    image_ratio: float = 0.0
    edge_lines: list[str] = field(default_factory=list)  # first and last lines
    greek_letters: dict[str, str] = field(default_factory=dict)  # "r" -> "ρ"


@dataclass
class PdfReport:
    path: str
    page_count: int
    pages_with_text: int
    empty_pages: list[int]  # 1-based page numbers without a text layer
    scanned_pages: list[int] = field(default_factory=list)  # empty pages that are pictures
    page_offset: Optional[int] = None  # PDF pages before printed page 1, when detected
    greek_pages: dict[int, dict[str, str]] = field(default_factory=dict)  # page -> {"r": "ρ"}

    @property
    def text_ratio(self) -> float:
        return self.pages_with_text / self.page_count if self.page_count else 0.0

    @property
    def needs_ocr(self) -> bool:
        return self.text_ratio < MIN_TEXT_PAGE_RATIO

    @property
    def is_mixed(self) -> bool:
        """Some pages have text and others are scanned pictures (e.g. scanned annexes)."""
        return not self.needs_ocr and len(self.scanned_pages) > 0

    def summary(self) -> str:
        kind = "escaneado (necesita OCR)" if self.needs_ocr else "con texto seleccionable"
        lines = [
            f"Archivo: {self.path}",
            f"Páginas: {self.page_count}",
            f"Páginas con texto: {self.pages_with_text} ({self.text_ratio:.0%})",
            f"Tipo: {kind}",
        ]
        if self.is_mixed:
            preview = ", ".join(str(page) for page in self.scanned_pages[:20])
            more = " ..." if len(self.scanned_pages) > 20 else ""
            lines.append(f"Páginas escaneadas dentro del PDF (irán por OCR): {preview}{more}")
        if self.page_offset is not None:
            lines.append(
                f"Numeración impresa: la página 1 del libro es la página {self.page_offset + 1} del PDF."
            )
        return "\n".join(lines)


def _text_object_font(raw, pdfium_c) -> str:
    import ctypes

    font = pdfium_c.FPDFTextObj_GetFont(raw)
    if not font:
        return ""
    size = pdfium_c.FPDFFont_GetBaseFontName(font, None, 0)
    if size <= 0:
        return ""
    buffer = ctypes.create_string_buffer(size)
    pdfium_c.FPDFFont_GetBaseFontName(font, buffer, size)
    return buffer.value.decode("latin-1", errors="replace")


def _text_object_text(raw, text_page_raw, pdfium_c) -> str:
    import ctypes

    length = pdfium_c.FPDFTextObj_GetText(raw, text_page_raw, None, 0)
    if length <= 0:
        return ""
    buffer = ctypes.create_string_buffer(length * 2)
    pdfium_c.FPDFTextObj_GetText(raw, text_page_raw, ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ushort)), length * 2)
    return buffer.raw.decode("utf-16-le", errors="replace").split("\x00", 1)[0]


def _page_details(page, text_page, info: PageInfo) -> None:
    """Picture coverage and Greek letters stored as Latin. Never fails the inspection."""
    try:
        import pypdfium2.raw as pdfium_c

        width, height = page.get_size()
        image_area = 0.0
        for obj in page.get_objects(max_depth=3):
            if obj.type == pdfium_c.FPDF_PAGEOBJ_IMAGE:
                left, bottom, right, top = obj.get_bounds()
                image_area += max(0.0, right - left) * max(0.0, top - bottom)
            elif obj.type == pdfium_c.FPDF_PAGEOBJ_TEXT:
                font = _text_object_font(obj.raw, pdfium_c).lower()
                if any(hint in font for hint in GREEK_FONT_HINTS):
                    for char in _text_object_text(obj.raw, text_page.raw, pdfium_c):
                        if char in SYMBOL_TO_GREEK:
                            info.greek_letters[char] = SYMBOL_TO_GREEK[char]
        info.image_ratio = min(1.0, image_area / (width * height)) if width and height else 0.0
    except Exception:  # details are a bonus; a strange PDF must still convert
        pass


def read_pages(pdf_path: Path, details: bool = True) -> list[PageInfo]:
    """Characters per page, and (with ``details``) pictures, header lines and Greek fonts."""
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(str(pdf_path))
    pages: list[PageInfo] = []
    try:
        for page_index in range(len(document)):
            page = document[page_index]
            text_page = page.get_textpage()
            text = text_page.get_text_range()
            info = PageInfo(chars=sum(1 for char in text if not char.isspace()))
            if details:
                lines = [line.strip() for line in text.replace("\r", "\n").split("\n") if line.strip()]
                info.edge_lines = lines[:2] + lines[-2:] if lines else []
                _page_details(page, text_page, info)
            pages.append(info)
            text_page.close()
            page.close()
    finally:
        document.close()
    return pages


def count_page_chars(pdf_path: Path) -> list[int]:
    """Return the number of non-space characters of the text layer, per page."""
    return [page.chars for page in read_pages(pdf_path, details=False)]


def detect_page_offset(pages: list[PageInfo]) -> Optional[int]:
    """Find how many PDF pages come before printed page 1, from headers and footers."""
    votes: Counter = Counter()
    pages_with_number = 0
    for index, info in enumerate(pages, start=1):
        offsets = set()
        for line in info.edge_lines:
            for pattern in (LEADING_NUMBER, TRAILING_NUMBER, ALONE_NUMBER):
                match = pattern.search(line)
                if match:
                    printed = int(match.group(1))
                    if 0 < printed <= index:
                        offsets.add(index - printed)
        if offsets:
            pages_with_number += 1
            votes.update(offsets)
    if not votes:
        return None
    offset, count = votes.most_common(1)[0]
    if count < MIN_OFFSET_VOTES or count < MIN_OFFSET_SHARE * pages_with_number:
        return None
    return offset


def inspect_pdf(pdf_path: Path) -> PdfReport:
    pages = read_pages(pdf_path)
    empty_pages = [index for index, info in enumerate(pages, start=1) if info.chars < MIN_CHARS_PER_PAGE]
    scanned_pages = [page for page in empty_pages if pages[page - 1].image_ratio >= MIN_SCAN_IMAGE_RATIO]
    return PdfReport(
        path=str(pdf_path),
        page_count=len(pages),
        pages_with_text=len(pages) - len(empty_pages),
        empty_pages=empty_pages,
        scanned_pages=scanned_pages,
        page_offset=detect_page_offset(pages),
        greek_pages={index: info.greek_letters for index, info in enumerate(pages, start=1) if info.greek_letters},
    )
