"""Check whether a PDF has selectable text or is a scan that needs OCR."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# A page with fewer real characters than this is treated as "no text layer".
MIN_CHARS_PER_PAGE = 40
# If fewer than this share of pages have text, the whole PDF is treated as scanned.
MIN_TEXT_PAGE_RATIO = 0.6


@dataclass
class PdfReport:
    path: str
    page_count: int
    pages_with_text: int
    empty_pages: list[int]  # 1-based page numbers without a text layer

    @property
    def text_ratio(self) -> float:
        return self.pages_with_text / self.page_count if self.page_count else 0.0

    @property
    def needs_ocr(self) -> bool:
        return self.text_ratio < MIN_TEXT_PAGE_RATIO

    @property
    def is_mixed(self) -> bool:
        """Some pages have text and others don't (e.g. scanned annexes)."""
        return not self.needs_ocr and len(self.empty_pages) > 0

    def summary(self) -> str:
        kind = "escaneado (necesita OCR)" if self.needs_ocr else "con texto seleccionable"
        lines = [
            f"Archivo: {self.path}",
            f"Páginas: {self.page_count}",
            f"Páginas con texto: {self.pages_with_text} ({self.text_ratio:.0%})",
            f"Tipo: {kind}",
        ]
        if self.is_mixed:
            preview = ", ".join(str(page) for page in self.empty_pages[:20])
            more = " ..." if len(self.empty_pages) > 20 else ""
            lines.append(f"Páginas sin texto (pueden ser figuras o escaneos): {preview}{more}")
        return "\n".join(lines)


def count_page_chars(pdf_path: Path) -> list[int]:
    """Return the number of non-space characters of the text layer, per page."""
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(str(pdf_path))
    counts: list[int] = []
    try:
        for page_index in range(len(document)):
            page = document[page_index]
            text_page = page.get_textpage()
            text = text_page.get_text_range()
            counts.append(sum(1 for char in text if not char.isspace()))
            text_page.close()
            page.close()
    finally:
        document.close()
    return counts


def inspect_pdf(pdf_path: Path) -> PdfReport:
    counts = count_page_chars(pdf_path)
    empty_pages = [index + 1 for index, count in enumerate(counts) if count < MIN_CHARS_PER_PAGE]
    return PdfReport(
        path=str(pdf_path),
        page_count=len(counts),
        pages_with_text=len(counts) - len(empty_pages),
        empty_pages=empty_pages,
    )
