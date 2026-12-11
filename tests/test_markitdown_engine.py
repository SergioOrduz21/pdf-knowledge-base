from pathlib import Path

import pytest

from pdfkb.blocks import HEADING, TABLE
from pdfkb.engines.markitdown_engine import looks_like_heading

EXAMPLE_PDF = Path(__file__).resolve().parent.parent / "examples" / "apuntes_cimentaciones.pdf"


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Capítulo 2. Estabilidad de taludes", True),
        ("2.1 Método de las dovelas de Fellenius", True),
        ("3 Cimentaciones superficiales", True),
        ("3 m de profundidad bajo la zapata", False),
        ("2.1 El factor de seguridad es la relación entre la resistencia y el esfuerzo actuante.", False),
        ("La capacidad admisible se obtiene así:", False),
        ("FS = 3", False),
    ],
)
def test_looks_like_heading(text, expected):
    assert looks_like_heading(text) is expected


def test_markitdown_keeps_pages_headings_and_tables():
    pytest.importorskip("markitdown")
    from pdfkb.engines import get_engine

    blocks = get_engine("markitdown")(EXAMPLE_PDF)
    headings = [block.text for block in blocks if block.kind == HEADING]
    assert "Capítulo 2. Estabilidad de taludes" in headings
    assert "2.1 Método de las dovelas de Fellenius" in headings
    assert {block.page for block in blocks} == {1, 2, 3}
    assert next(block for block in blocks if block.text.startswith("2.3")).page == 3
    assert sum(1 for block in blocks if block.kind == TABLE) >= 1


def test_equations_read_as_tables_become_text():
    from pdfkb.blocks import TABLE, TEXT, Block
    from pdfkb.engines.markitdown_engine import flatten_equation_tables

    equation = Block(TABLE, "", 1, table_rows=[["𝑞 = 𝑐′𝑁", "+𝑞𝑁"], ["𝑢", "𝑐 𝑞"]])
    real_table = Block(TABLE, "", 1, table_rows=[["φ' (grados)", "Nc"], ["0", "5.14"]])
    result = flatten_equation_tables([equation, real_table])
    assert result[0].kind == TEXT and "revisa el PDF" in result[0].text
    assert result[1].kind == TABLE
