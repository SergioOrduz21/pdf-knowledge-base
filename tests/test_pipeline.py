import json
from pathlib import Path

import pytest

from pdfkb.blocks import FORMULA, HEADING, TABLE, TEXT, Block
from pdfkb.chunker import build_chunks
from pdfkb.engines.markdown_parser import markdown_to_blocks
from pdfkb.extract import extract_records, label_ids
from pdfkb.search import format_citation, load_chunks, search_chunks
from pdfkb.store import safe_filename, save_book
from pdfkb.structure import assign_heading_levels, infer_heading_level

EXAMPLE_PDF = Path(__file__).resolve().parent.parent / "examples" / "apuntes_cimentaciones.pdf"


def sample_blocks():
    return [
        Block(HEADING, "Chapter 3 Shallow Foundations", 40),
        Block(TEXT, "Intro text about foundations.", 40),
        Block(HEADING, "3.2 Terzaghi's Bearing Capacity Theory", 41),
        Block(TEXT, "For a strip foundation the ultimate bearing capacity is", 41),
        Block(FORMULA, "q u = c N c + q N q", 41, latex=r"q_u = c' N_c + q N_q + \frac{1}{2}\gamma B N_\gamma"),
        Block(TABLE, "", 42, table_rows=[["phi", "Nc"], ["0", "5.14"], ["30", "30.14"]], caption="Table 3.1"),
        Block(HEADING, "3.2.1 Factor of safety", 43),
        Block(TEXT, "Divide by FS between 2.5 and 3.", 43),
        Block(HEADING, "Capítulo 4 Estabilidad de taludes", 60),
        Block(TEXT, "El método de Fellenius usa dovelas.", 61),
    ]


def prepared_blocks():
    blocks = assign_heading_levels(sample_blocks())
    label_ids(blocks)
    return blocks


@pytest.mark.parametrize(
    "text,level",
    [
        ("Chapter 3 Shallow Foundations", 1),
        ("Capítulo 12. Muros", 1),
        ("Appendix A", 1),
        ("3 Shallow Foundations", 1),
        ("3.2 Bearing capacity", 2),
        ("3.2.1 General shear", 3),
        ("Problems", 2),
    ],
)
def test_heading_levels(text, level):
    assert infer_heading_level(text) == level


def test_chunks_keep_book_chapter_section_and_pages():
    chunks = build_chunks(prepared_blocks(), "das", "Das Foundations", page_offset=20)
    terzaghi = next(chunk for chunk in chunks if "t0001" in chunk["table_ids"])
    assert terzaghi["chapter"] == "Chapter 3 Shallow Foundations"
    assert terzaghi["section"] == "3.2 Terzaghi's Bearing Capacity Theory"
    assert (terzaghi["page_start"], terzaghi["page_end"]) == (41, 42)
    assert terzaghi["printed_page_start"] == 21
    assert terzaghi["formula_ids"] == ["f0001"]
    subsection = next(chunk for chunk in chunks if "Divide by FS" in chunk["text"])
    assert subsection["section_path"] == [
        "Chapter 3 Shallow Foundations",
        "3.2 Terzaghi's Bearing Capacity Theory",
        "3.2.1 Factor of safety",
    ]
    fellenius = next(chunk for chunk in chunks if "Fellenius" in chunk["text"])
    assert fellenius["chapter"] == "Capítulo 4 Estabilidad de taludes"


def test_long_text_is_split_but_stays_in_section():
    long_text = " ".join(f"Sentence number {index} about soils." for index in range(300))
    blocks = assign_heading_levels([Block(HEADING, "2.1 Soils", 5), Block(TEXT, long_text, 5)])
    label_ids(blocks)
    chunks = build_chunks(blocks, "b", "B", max_chars=1000)
    assert len(chunks) > 3
    assert all(chunk["section"] == "2.1 Soils" for chunk in chunks)
    assert all(len(chunk["text"]) <= 1100 for chunk in chunks)


def test_formula_and_table_records():
    formulas, tables = extract_records(prepared_blocks(), "das", page_offset=0)
    assert formulas[0]["id"] == "f0001"
    assert formulas[0]["has_latex"] is True
    assert formulas[0]["page"] == 41
    assert "ultimate bearing capacity" in formulas[0]["context_before"]
    assert tables[0]["csv_file"] == "tables/t0001_p0042.csv"
    assert tables[0]["rows"] == 3 and tables[0]["columns"] == 2


def test_markdown_parser_reads_marker_pages_formulas_and_tables():
    markdown = (
        "{0}------------------------------------------------\n\n"
        "# Chapter 1 Soils\n\nSome **bold** text.\n\n"
        "{1}------------------------------------------------\n\n"
        "## 1.1 Stress\n\n$$\n\\sigma = \\frac{P}{A}\n$$\n\n"
        "| a | b |\n|---|---|\n| 1 | 2 |\n\n- item one\n"
    )
    blocks = markdown_to_blocks(markdown)
    kinds = [(block.kind, block.page) for block in blocks]
    assert kinds == [(HEADING, 1), (TEXT, 1), (HEADING, 2), (FORMULA, 2), (TABLE, 2), ("list_item", 2)]
    assert blocks[1].text == "Some bold text."
    assert blocks[3].latex == "\\sigma = \\frac{P}{A}"
    assert blocks[4].table_rows == [["a", "b"], ["1", "2"]]


def test_save_and_search(tmp_path):
    blocks = prepared_blocks()
    chunks = build_chunks(blocks, "das", "Das Foundations")
    formulas, tables = extract_records(blocks, "das")
    metadata = {"book_id": "das", "title": "Das Foundations", "author": "B. M. Das", "source_file": "das.pdf", "pages": 80}
    book_dir = save_book(tmp_path, metadata, blocks, chunks, formulas, tables)

    assert (book_dir / "tables" / "t0001_p0042.csv").read_text(encoding="utf-8-sig").startswith("phi,Nc")
    assert (book_dir / "tablas.xlsx").exists()
    chapter_dir = book_dir / "chapters" / "01 Chapter 3 Shallow Foundations"
    note_files = sorted(path.name for path in chapter_dir.glob("*.md"))
    assert note_files[0] == "01.00 Chapter 3 Shallow Foundations.md"
    assert "01.01 3.2 Terzaghi's Bearing Capacity Theory.md" in note_files
    chapter_text = (chapter_dir / "01.00 Chapter 3 Shallow Foundations.md").read_text(encoding="utf-8")
    assert "[[das/chapters/01 Chapter 3 Shallow Foundations/01.01 3.2 Terzaghi's Bearing Capacity Theory|" in chapter_text
    section_text = (chapter_dir / "01.01 3.2 Terzaghi's Bearing Capacity Theory.md").read_text(encoding="utf-8")
    assert 'section: "3.2 Terzaghi\'s Bearing Capacity Theory"' in section_text
    assert "pdf_page_start: 41" in section_text
    assert chapter_text.startswith("---\ntitle: ")
    assert 'author: "B. M. Das"' in chapter_text
    library = json.loads((tmp_path / "library.json").read_text(encoding="utf-8"))
    assert library["books"][0]["counts"]["formulas"] == 1

    results = search_chunks(load_chunks(tmp_path), "fellenius dovelas")
    assert results and "Fellenius" in results[0][1]["text"]
    assert "pp. 60-61" in format_citation(results[0][1])


def test_safe_filename_for_windows():
    assert safe_filename('Cap. 3: "Muros" / taludes?') == "Cap. 3 Muros taludes"


@pytest.mark.skipif(not EXAMPLE_PDF.exists(), reason="sample PDF missing")
def test_basic_engine_end_to_end(tmp_path):
    from pdfkb.pipeline import BookInfo, ConvertOptions, convert_pdf

    book_dir = convert_pdf(EXAMPLE_PDF, tmp_path, BookInfo(title="Apuntes", book_id="apuntes"), ConvertOptions(engine="basic"))
    chunks = [json.loads(line) for line in (book_dir / "chunks.jsonl").read_text(encoding="utf-8").splitlines()]
    chapters = {chunk["chapter"] for chunk in chunks}
    assert "Capítulo 2. Estabilidad de taludes" in chapters
    fellenius = next(chunk for chunk in chunks if chunk["section"] == "2.1 Método de las dovelas de Fellenius")
    assert fellenius["page_start"] == 2


SCANNED_PDF = EXAMPLE_PDF.parent / "apuntes_escaneado.pdf"


@pytest.mark.skipif(not SCANNED_PDF.exists(), reason="sample PDF missing")
def test_inspect_detects_text_and_scans():
    from pdfkb.inspect_pdf import inspect_pdf

    assert inspect_pdf(EXAMPLE_PDF).needs_ocr is False
    assert inspect_pdf(SCANNED_PDF).needs_ocr is True


def test_captions_attach_to_figures():
    from pdfkb.blocks import FIGURE
    from pdfkb.pipeline import attach_captions

    blocks = attach_captions([Block(FIGURE, "", 3), Block(TEXT, "Figura 2.4 Círculo de falla", 3), Block(TEXT, "Otro texto", 3)])
    assert blocks[0].caption == "Figura 2.4 Círculo de falla"
    assert len(blocks) == 2
