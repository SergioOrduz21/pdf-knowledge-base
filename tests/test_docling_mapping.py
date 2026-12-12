"""Checks the Docling -> blocks mapping with a document built in code (no models needed)."""

import pytest

docling_core = pytest.importorskip("docling_core")

from docling_core.types.doc import BoundingBox, DocItemLabel, DoclingDocument, ProvenanceItem, Size, TableCell, TableData  # noqa: E402

from pdfkb.blocks import FORMULA, HEADING, TABLE, TEXT  # noqa: E402
from pdfkb.engines.docling_engine import docling_document_to_blocks  # noqa: E402


def prov(page):
    return ProvenanceItem(page_no=page, bbox=BoundingBox(l=0, t=0, r=10, b=10), charspan=(0, 1))


def build_document():
    document = DoclingDocument(name="test")
    for page in (1, 2):
        document.add_page(page_no=page, size=Size(width=600, height=800))
    document.add_text(label=DocItemLabel.PAGE_HEADER, text="Running header", prov=prov(1))
    document.add_heading("Chapter 3 Shallow Foundations", level=1, prov=prov(1))
    document.add_text(label=DocItemLabel.TEXT, text="The ultimate bearing capacity is", prov=prov(1))
    document.add_formula(text=r"q_u = c N_c + q N_q", orig="qu = c Nc + q Nq", prov=prov(1))
    caption = document.add_text(label=DocItemLabel.CAPTION, text="Table 3.1 Bearing capacity factors", prov=prov(2))
    cells = [
        TableCell(text=text, start_row_offset_idx=row, end_row_offset_idx=row + 1, start_col_offset_idx=col, end_col_offset_idx=col + 1)
        for row, line in enumerate([["phi", "Nc"], ["30", "30.14"]])
        for col, text in enumerate(line)
    ]
    document.add_table(data=TableData(num_rows=2, num_cols=2, table_cells=cells), caption=caption, prov=prov(2))
    return document


def test_docling_mapping():
    blocks = docling_document_to_blocks(build_document())
    kinds = [block.kind for block in blocks]
    assert kinds == [HEADING, TEXT, FORMULA, TABLE]  # page header and duplicated caption dropped
    formula = blocks[2]
    assert formula.latex == r"q_u = c N_c + q N_q"
    assert formula.text == "qu = c Nc + q Nq"
    table = blocks[3]
    assert table.page == 2
    assert table.table_rows == [["phi", "Nc"], ["30", "30.14"]]
    assert table.caption == "Table 3.1 Bearing capacity factors"


def test_a_value_left_alone_in_the_row_below_goes_back_up():
    from pdfkb.engines.docling_engine import merge_orphan_rows

    rows = [["Mineral", "Gs"], ["Biotita", "2.8–3.2"], ["Hornblenda", ""], ["", "3.0–3.47"], ["Limonita", "3.6–4.0"]]
    assert merge_orphan_rows(rows) == [["Mineral", "Gs"], ["Biotita", "2.8–3.2"], ["Hornblenda", "3.0–3.47"], ["Limonita", "3.6–4.0"]]
    # a row with no name under a full row is a real row (group labels, units)
    assert merge_orphan_rows([["Grupo", "A-1", "A-2"], ["", "A-1-a", "A-2-4"]]) is None
