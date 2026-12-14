"""The engine for scanned documents: putting the OCR text in order, without running the OCR."""

import pytest

from pdfkb.blocks import HEADING, LIST_ITEM, TABLE, TEXT, Block
from pdfkb.engines.ocr_engine import (
    Item,
    PageScan,
    Word,
    build_blocks,
    check_amounts,
    drop_repeated_edges,
    find_tables,
    join_split_tables,
    lay_out_page,
    words_to_number,
)


def word(text, x0, y0, x1=None, y1=None):
    return Word(text, x0, y0, x1 if x1 is not None else x0 + 10 * len(text), y1 if y1 is not None else y0 + 30)


@pytest.mark.parametrize(
    "text,expected",
    [
        (
            "DOS MILLONES CIENTO TREINTA Y TRES MIL TRESCIENTOS TREINTA Y TRES PESOS CON TREINTA Y TRES CENTAVOS",
            2133333.33,
        ),
        ("TRES MILLONES DOSCIENTOS MIL PESOS", 3200000),
        ("el valor total de TREINTA Y SIETE MILLONES NOVECIENTOS NOVENTA Y OCHO MIL PESOS", 37998000),
        ("UN MILLÓN QUINIENTOS MIL PESOS", 1500000),
        ("una suma por definir", None),
    ],
)
def test_words_to_number(text, expected):
    assert words_to_number(text) == pytest.approx(expected) if expected is not None else words_to_number(text) is None


def test_a_dollar_read_as_five_is_fixed_from_the_words_and_in_tables():
    text = Block(TEXT, "será de DOS MILLONES CIENTO TREINTA Y TRES MIL TRESCIENTOS TREINTA Y TRES PESOS CON TREINTA Y TRES CENTAVOS (52.133.333,33) MICTE", 15)
    table = Block(TABLE, "", 3, table_rows=[["Rubro", "Valor"], ["RB. SUPERAVIT", "52.133.333,33"]])
    notes, checked = check_amounts([text, table])
    assert "($2.133.333,33)" in text.text
    assert table.table_rows[1][1] == "$2.133.333,33"
    assert "2.133.333,33" in checked and len(notes) == 2


def test_an_amount_that_does_not_match_its_words_is_only_reported():
    text = Block(TEXT, "la suma de TRES MILLONES DOSCIENTOS MIL PESOS ($3.300.000) mensuales", 15)
    notes, _ = check_amounts([text])
    assert "($3.300.000)" in text.text
    assert notes and "no coincide" in notes[0]


def test_lines_become_paragraphs_headings_and_list_items():
    words = [
        word("2.1 TIPO DE CONTRATO:", 100, 100),
        word("El municipio requiere apoyo para el", 100, 160, x1=900),
        word("programa de víctimas del conflicto.", 100, 195, x1=600),
        word("La modalidad aplicable es la", 100, 280, x1=900),
        word("contratación directa.", 100, 315, x1=500),
        word("a) Primer punto", 100, 400),
    ]
    items = lay_out_page(PageScan(1, 1000, 1400, words, []))
    kinds = [item.block.kind for item in items]
    assert kinds == [HEADING, TEXT, TEXT, LIST_ITEM]
    assert items[1].block.text == "El municipio requiere apoyo para el programa de víctimas del conflicto."


def test_words_on_one_line_keep_left_to_right_order_even_if_read_late():
    words = [word("final.", 700, 102), word("Así mismo, las autoridades", 100, 100, x1=650)]
    items = lay_out_page(PageScan(1, 1000, 1400, words, []))
    assert items[0].block.text == "Así mismo, las autoridades final."


def test_repeated_headers_are_kept_only_on_the_first_page():
    pages = []
    for number in range(1, 5):
        header = Item(10, 100, Block(TEXT, "ALCALDÍA DE AGUAZUL ESTUDIOS PREVIOS CONVENIENCIA", number), frozenset({"alcaldia", "aguazul", "estudios", "previos"}))
        body = Item(500, 600, Block(TEXT, f"texto de la página {number}", number), frozenset({"texto", "pagina", str(number)}))
        pages.append((PageScan(number, 1000, 1400, [], []), [header, body]))
    assert drop_repeated_edges(pages) == 3
    assert [len(items) for _scan, items in pages] == [2, 1, 1, 1]


def test_a_table_cut_by_the_page_is_joined():
    blocks = [
        Block(TABLE, "", 3, table_rows=[["Meta", "Valor"], ["A", "1"]]),
        Block(TABLE, "", 4, table_rows=[["B", "2"]]),
        Block(TEXT, "Sigue el texto", 4),
    ]
    assert join_split_tables(blocks) == 1
    assert blocks[0].table_rows == [["Meta", "Valor"], ["A", "1"], ["B", "2"]]
    assert blocks[0].extra["review_notes"]


def test_ruled_table_is_found_and_words_go_to_their_cells():
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    page = np.full((1400, 1000), 255, dtype=np.uint8)
    for y in (200, 260, 320, 380):
        cv2.line(page, (100, y), (900, y), 0, 3)
    for x in (100, 500, 700, 900):
        cv2.line(page, (x, 200), (x, 380), 0, 3)
    tables, _grid = find_tables(page)
    assert len(tables) == 1 and tables[0].columns == 3 and len(tables[0].rows) == 3
    words = [word("Requisito", 120, 215), word("SI", 560, 215), word("NO", 760, 215), word("X", 590, 275, 610, 305)]
    blocks = build_blocks([PageScan(1, 1000, 1400, words, tables)])
    table = next(block for block in blocks if block.kind == TABLE)
    assert table.table_rows[0] == ["Requisito", "SI", "NO"]
    assert table.table_rows[1] == ["", "X", ""]


def test_a_paragraph_cut_by_the_page_is_joined_across_the_kept_footer():
    from pdfkb.engines.ocr_engine import join_split_paragraphs

    footer = Block(TEXT, "Palacio Municipal calle 11", 1, extra={"running": True})
    blocks = [Block(TEXT, "Este perfil es el que garantizará la satisfacción, asegurando el", 1), footer, Block(TEXT, "cumplimiento de las metas.", 2)]
    assert join_split_paragraphs(blocks) == 1
    assert blocks[0].text.endswith("asegurando el cumplimiento de las metas.")


def test_lone_zero_between_words_is_the_letter_o():
    from pdfkb.engines.ocr_engine import fix_common_misreads

    block = Block(TEXT, "la persona natural 0 jurídica, con 0 sin anexos; plazo de 10 días y 0,00 pesos", 1)
    fix_common_misreads([block])
    assert block.text == "la persona natural o jurídica, con o sin anexos; plazo de 10 días y 0,00 pesos"


def test_words_after_the_amount_mean_it_is_not_the_amount():
    assert words_to_number("TRES MILLONES DE PESOS mensuales durante el plazo") is None
    assert words_to_number("UN MILLÓN DE PESOS M/CTE") == 1000000


def test_a_numbered_list_of_documents_is_not_a_row_of_chapters():
    from pdfkb.engines.ocr_engine import demote_heading_runs

    blocks = [Block(HEADING, "10.2 CRITERIOS HABILITANTES", 19)]
    blocks += [Block(HEADING, f"{n}. DOCUMENTO NUMERO {n}", 19) for n in range(1, 17)]
    blocks += [Block(TEXT, "Palacio Municipal", 19, extra={"running": True}), Block(HEADING, "17. REGISTRO NACIONAL", 20)]
    blocks += [Block(HEADING, "11. CRITERIOS PARA EVALUAR OFERTA", 20), Block(TEXT, "N/A", 20)]
    demote_heading_runs(blocks)
    assert blocks[0].kind == HEADING
    assert all(block.kind == LIST_ITEM for block in blocks[1:17]) and blocks[18].kind == LIST_ITEM
    assert blocks[19].kind == HEADING
