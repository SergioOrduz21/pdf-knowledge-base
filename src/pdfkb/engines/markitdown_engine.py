"""MarkItDown engine (Microsoft, MIT). https://github.com/microsoft/markitdown

Good for simple PDFs that are mostly text. It does not read equations, does not
do OCR and does not save figures. MarkItDown returns the whole PDF as one text
without page numbers, so each page is converted on its own to keep the page of
every paragraph (needed for citations). Headings are not marked by MarkItDown,
so numbered lines like "Capítulo 3 ..." or "3.2 ..." are promoted to headings.

Install with:  pip install -e ".[markitdown]"
"""

from __future__ import annotations

import re
import sys
import tempfile
import types
from pathlib import Path
from typing import Callable, Optional

from ..blocks import HEADING, TABLE, TEXT, Block
from ..structure import APPENDIX_PATTERN, CHAPTER_PATTERN, NUMBERED_PATTERN
from .markdown_parser import markdown_to_blocks

MAX_HEADING_CHARS = 90
MAX_HEADING_WORDS = 12


def looks_like_heading(text: str) -> bool:
    """True for short numbered lines such as "Capítulo 2. Taludes" or "2.1 Método de Fellenius"."""
    stripped = text.strip()
    if not stripped or len(stripped) > MAX_HEADING_CHARS or len(stripped.split()) > MAX_HEADING_WORDS:
        return False
    if stripped[-1] in ".,;:" or "=" in stripped:
        return False
    if CHAPTER_PATTERN.match(stripped) or APPENDIX_PATTERN.match(stripped):
        return True
    numbered = NUMBERED_PATTERN.match(stripped)
    if not numbered:
        return False
    after_number = stripped[numbered.end(1) :].lstrip(". ")
    has_dot = "." in numbered.group(1)
    return bool(after_number) and (has_dot or after_number[0].isupper())


def promote_headings(blocks: list[Block]) -> list[Block]:
    for block in blocks:
        if block.kind == TEXT and looks_like_heading(block.text):
            block.kind = HEADING
            block.level = None
    return blocks


def has_math_letters(text: str) -> bool:
    """True if the text uses the Unicode math alphabet (italic 𝑁, 𝜙...), as equations in PDFs do."""
    return any(0x1D400 <= ord(character) <= 0x1D7FF for character in text)


def flatten_equation_tables(blocks: list[Block]) -> list[Block]:
    """MarkItDown reads equations as tables. Keep those as plain text, marked for review."""
    result = []
    for block in blocks:
        rows = block.table_rows or []
        if block.kind == TABLE and any(has_math_letters(cell) for row in rows for cell in row):
            lines = [" ".join(cell for cell in row if cell.strip()) for row in rows]
            text = " / ".join(line for line in lines if line)
            result.append(Block(TEXT, f"[ecuación sin leer; revisa el PDF] {text}", block.page))
        else:
            result.append(block)
    return result


def split_lines_into_paragraphs(markdown: str) -> str:
    """MarkItDown keeps PDF line breaks. A short numbered line gets blank lines around it
    so it becomes its own paragraph (and can be promoted to a heading)."""
    out: list[str] = []
    for line in markdown.splitlines():
        if looks_like_heading(line) and not line.lstrip().startswith(("|", "#", "-", "*")):
            out += ["", line.strip(), ""]
        else:
            out.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out))


def _without_file_type_guesser() -> None:
    """Let ``import markitdown`` work when magika is not bundled.

    MarkItDown imports magika (and with it onnxruntime, ~46 MB) to guess what kind
    of file it gets. pdfkb always hands it a PDF and calls the PDF reader directly,
    so the small program leaves magika out and this stand-in fills its place.
    """
    try:
        import magika  # noqa: F401
    except ImportError:
        stand_in = types.ModuleType("magika")

        class Magika:  # only built by MarkItDown(), which pdfkb never creates
            def __init__(self, *args, **kwargs):
                raise RuntimeError("magika no está incluido; pdfkb usa el lector de PDF de MarkItDown directamente")

        stand_in.Magika = Magika
        sys.modules["magika"] = stand_in


def pdf_reader():
    """MarkItDown's PDF reader and the description it needs for each file."""
    _without_file_type_guesser()
    from markitdown import StreamInfo
    from markitdown.converters import PdfConverter

    return PdfConverter(), StreamInfo(mimetype="application/pdf", extension=".pdf")


def page_markdown(reader, pdf, page_index: int, work_dir: Path) -> str:
    import pypdfium2 as pdfium

    converter, stream_info = reader
    single = pdfium.PdfDocument.new()
    single.import_pages(pdf, [page_index])
    page_path = work_dir / f"pagina_{page_index + 1:05d}.pdf"
    single.save(str(page_path))
    single.close()
    try:
        with page_path.open("rb") as stream:
            return converter.convert(stream, stream_info).markdown or ""
    finally:
        page_path.unlink(missing_ok=True)


def convert_with_markitdown(
    pdf_path: Path,
    page_range: Optional[tuple[int, int]] = None,
    on_progress: Optional[Callable[[str], None]] = None,
    **_unused,
) -> list[Block]:
    try:
        reader = pdf_reader()
    except ImportError as error:
        raise RuntimeError('MarkItDown no está instalado. Instálalo con:  pip install -e ".[markitdown]"') from error
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(str(pdf_path))
    try:
        total = len(pdf)
        first, last = page_range or (1, total)
        last = min(last, total)
        blocks: list[Block] = []
        with tempfile.TemporaryDirectory(prefix="pdfkb-markitdown-") as work:
            for page_number in range(first, last + 1):
                if on_progress and (page_number - first) % 25 == 0:
                    on_progress(f"MarkItDown: página {page_number} de {last}")
                markdown = page_markdown(reader, pdf, page_number - 1, Path(work))
                blocks += markdown_to_blocks(split_lines_into_paragraphs(markdown), first_page=page_number)
    finally:
        pdf.close()
    return promote_headings(flatten_equation_tables(blocks))
