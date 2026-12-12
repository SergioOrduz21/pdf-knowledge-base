"""Fixes found converting a real textbook (first 100 pages of a Spanish geotechnics book)."""

import logging

from pdfkb.blocks import FORMULA, HEADING, TABLE, TEXT, Block
from pdfkb.extract import extract_records, formula_priority, label_ids
from pdfkb.inspect_pdf import PageInfo, detect_page_offset
from pdfkb.pipeline import structure_blocks
from pdfkb.store import write_formula_review, write_table_review
from pdfkb.textfix import clean_text, fix_reversed_cell


def test_split_ligatures_and_hyphenation_marks_are_joined():
    assert clean_text("Gravedad específi ca y coefi ciente") == "Gravedad específica y coeficiente"
    assert clean_text("el fl uido") == "el fluido"
    assert clean_text("mi￾\nnerales") == "minerales"
    assert clean_text("off the staff") == "off the staff"


def test_sideways_table_text_is_turned_back():
    assert fix_reversed_cell("r e s o j D") == ("Djoser", True)
    assert fix_reversed_cell("0 5 8 . 0") == ("0.850", True)
    assert fix_reversed_cell(". x á m 0 4") == ("40 máx.", True)
    assert fix_reversed_cell("Hornblenda 3.0-3.47") == ("Hornblenda 3.0-3.47", False)


def test_tables_that_look_badly_read_are_flagged():
    sideways = Block(TABLE, "", 23, table_rows=[["Nombre", "Fecha"], ["r e s o j D", "2700"]])
    glued = Block(TABLE, "", 54, table_rows=[["Mineral", "Gs"], ["Cuarzo Caolinita Ilita", "2.65 2.6 2.8 2.65-2.80"], ["", "3.0-3.47"]])
    clean = Block(TABLE, "", 58, table_rows=[["T", "K"], ["16", "0.0151"], ["17", "0.0149"]])
    blocks = structure_blocks([sideways, glued, clean], "libro", "Libro")
    assert sideways.table_rows[1][0] == "Djoser"
    _, tables = extract_records(blocks, "libro")
    assert [bool(table["review_notes"]) for table in tables] == [True, True, False]
    assert tables[0]["review_status"] == "revisar"


def test_table_of_contents_does_not_become_chapters():
    blocks = [
        Block(HEADING, "Contenido", 8),
        Block(HEADING, "1 Ingeniería geotécnica: desde el principio 1", 8),
        Block(HEADING, "1.1 Introducción 1", 8),
        Block(HEADING, "2 Origen de los depósitos del suelo, tamaño de grano y forma 16", 8),
        Block(HEADING, "19 Pozos perforados 592", 8),
        Block(HEADING, "Prefacio", 18),
        Block(TEXT, "Este libro...", 18),
        Block(HEADING, "1.1 Introducción", 22),
        Block(TEXT, "Para propósitos de ingeniería, el suelo...", 22),
        Block(HEADING, "CAPÍTULO 1", 22),
        Block(HEADING, "1.2 La ingeniería geotécnica antes del siglo XVIII", 22),
        Block(HEADING, "2.1 Introducción", 37),
        Block(TEXT, "Durante la planificación...", 37),
    ]
    result = structure_blocks(blocks, "libro", "Libro")
    chapters = [block.text for block in result if block.kind == HEADING and block.level == 1]
    assert chapters == [
        "Capítulo 1: Ingeniería geotécnica: desde el principio",
        "Capítulo 2: Origen de los depósitos del suelo, tamaño de grano y forma",
    ]
    first_chapter = next(index for index, block in enumerate(result) if block.level == 1)
    assert result[first_chapter + 1].text == "1.1 Introducción" and result[first_chapter + 1].page == 22


def test_printed_page_is_read_from_headers():
    pages = [PageInfo(chars=100) for _ in range(40)]
    pages[21].edge_lines = ["1.2 La ingeniería geotécnica antes del siglo XVIII 1"]
    pages[22].edge_lines = ["2 Capítulo 1: Ingeniería geotécnica: desde el principio"]
    pages[23].edge_lines = ["1.2 La ingeniería geotécnica antes del siglo XVIII 3"]
    pages[36].edge_lines = ["16 Capítulo 2: Origen de los depósitos del suelo"]
    pages[7].edge_lines = ["1 Ingeniería geotécnica: desde el principio 1"]  # contents page, disagrees
    assert detect_page_offset(pages) == 21
    assert detect_page_offset([PageInfo(chars=100) for _ in range(5)]) is None


def test_prose_and_results_are_low_priority_formulas():
    assert formula_priority("donde y distancia tiempo Lt", None)[0] == "baja"
    assert formula_priority("D60 0.41 mm", None)[0] == "baja"
    assert formula_priority("v rs rw 18h D2", None, "2.1")[0] == "normal"
    assert formula_priority("donde y distancia", r"y = d", "4.2")[0] == "normal"
    # Without a printed number it is usually a step of a worked example.
    assert formula_priority("e = Vv / Vs", r"e = \frac{V_v}{V_s}")[0] == "baja"


def test_review_files_show_printed_page_greek_letters_and_table_notes(tmp_path):
    blocks = [
        Block(HEADING, "2.14 Análisis mecánico de suelo", 57),
        Block(FORMULA, "v rs rw 18h D2", 57),
        Block(FORMULA, "D60 0.41 mm", 64),
        Block(TABLE, "", 54, table_rows=[["Mineral", "Gs"], ["Cuarzo Caolinita Ilita", "2.65 2.6 2.8 2.65-2.80"]], caption="Tabla 2.4"),
    ]
    blocks = structure_blocks(blocks, "libro", "Libro")
    formulas, tables = extract_records(blocks, "libro", page_offset=21, greek_pages={"57": {"r": "ρ", "h": "η"}})
    write_formula_review(tmp_path / "f.md", formulas, "Libro")
    write_table_review(tmp_path / "t.md", tables, "Libro")
    formulas_md = (tmp_path / "f.md").read_text(encoding="utf-8")
    tables_md = (tmp_path / "t.md").read_text(encoding="utf-8")
    assert "p. 57 del PDF (impresa 36)" in formulas_md
    assert "h es η, r es ρ" in formulas_md
    assert "prioridad baja" in formulas_md
    assert "p. 54 del PDF (impresa 33): Tabla 2.4" in tables_md
    assert "Con aviso" in tables_md


def test_docling_dropped_cells_warning_says_page_and_table():
    import pytest

    pytest.importorskip("docling")
    from docling.models.stages.table_structure.table_structure_model import TableStructureModel

    from pdfkb.engines import docling_engine

    class FakePredictor:
        def multi_table_predict(self, page_input, table_bboxes, do_matching=True):
            logging.getLogger("MatchingPostProcessor").warning(
                "1 of 27 pdf cells matched neither a row nor a column band of the 5x2 grid and were dropped from the table"
            )
            return [{"tf_responses": []}]

    class FakePage:
        def __init__(self, page_no):
            self.page_no = page_no

    def fake_predict_tables(self, conv_res, pages):
        for page in pages:
            for box in ([10, 20, 110, 220], [10, 300, 110, 400]):
                self.tf_predictor.multi_table_predict({}, [box])
        return [object() for _ in pages]

    saved = TableStructureModel.predict_tables
    TableStructureModel.predict_tables = fake_predict_tables
    records = []

    class Keep(logging.Handler):
        def emit(self, record):
            records.append(record.getMessage())

    handler = Keep()
    logging.getLogger("MatchingPostProcessor").addHandler(handler)
    try:
        docling_engine.track_table_pages()
        model = TableStructureModel.__new__(TableStructureModel)
        model.tf_predictor = FakePredictor()
        model.scale = 2.0
        docling_engine._table_notices.clear()
        assert len(TableStructureModel.predict_tables(model, None, [FakePage(54)])) == 1
    finally:
        TableStructureModel.predict_tables = saved
        logging.getLogger("MatchingPostProcessor").removeHandler(handler)
    assert "página 54 del PDF, tabla 2 de esa página" in records[-1]
    assert docling_engine._table_notices[-1]["bbox"] == [5.0, 150.0, 55.0, 200.0]


def test_short_contents_pages_and_far_page_numbers_do_not_become_chapters():
    blocks = [
        Block(HEADING, "Contenido", 9),
        Block(HEADING, "1 Ingeniería geotécnica: desde el principio 1", 9),
        Block(HEADING, "1.1 Introducción 1", 9),
        Block(HEADING, "1.2 Antes del siglo XVIII 2", 9),
        Block(HEADING, "10 Asentamiento 240", 11),
        Block(HEADING, "10.1 Introducción 240", 11),
        Block(HEADING, "10.2 Fundamentos 241", 11),
        # a contents page where only two lines came out as text, between two full ones
        Block(HEADING, "11 Mejoramiento del suelo 266", 12),
        Block(HEADING, "12 Exploración del subsuelo 287", 12),
        Block(HEADING, "13 Presión lateral 320", 13),
        Block(HEADING, "13.1 Introducción 320", 13),
        Block(HEADING, "13.2 Reposo 321", 13),
        # a contents line on a page with nothing else: its page number is far ahead
        Block(HEADING, "18 Pilotes de cimentación 533", 15),
        Block(HEADING, "1.1 Introducción", 22),
        Block(HEADING, "CAPÍTULO 1", 22),
        Block(TEXT, "Para propósitos de ingeniería, el suelo...", 22),
        Block(HEADING, "2.1 Introducción", 37),
    ]
    result = structure_blocks(blocks, "libro", "Libro")
    chapters = [block.text for block in result if block.kind == HEADING and block.level == 1]
    assert chapters == ["Capítulo 1: Ingeniería geotécnica: desde el principio", "Capítulo 2"]


def test_chapters_open_on_their_first_page_in_the_whole_book():
    blocks = [
        Block(HEADING, "Contenido", 8),
        Block(HEADING, "1 Ingeniería geotécnica: desde el principio 1", 8),
        Block(HEADING, "1.1 Introducción 1", 8),
        Block(HEADING, "1.2 Antes del siglo XVIII 2", 8),
        Block(HEADING, "2 Origen de los depósitos del suelo 16", 9),
        Block(HEADING, "2.1 Introducción 16", 9),
        Block(HEADING, "2.2 Ciclo de las rocas 16", 9),
        Block(TEXT, "C A P Í T U L O 1", 22),
        Block(HEADING, "1.1 Introducción", 22),
        Block(TEXT, "Para propósitos de ingeniería, el suelo...", 22),
        # the first page of chapter 2: its sections came out as plain text
        Block(TEXT, "16", 37),
        Block(TEXT, "C A P Í T U L O 2", 37),
        Block(TEXT, "Origen de los depósitos del suelo", 37),
        Block(TEXT, "2.1 Introducción", 37),
        Block(TEXT, "Durante la planificación...", 37),
        Block(TEXT, "2.2 Ciclo de las rocas y origen del suelo", 37),
        Block(HEADING, "Rocas ígneas", 37),
        # a running head reported as a heading, a few pages on
        Block(HEADING, "Capítulo 2: Origen de los depósitos del suelo", 43),
        Block(HEADING, "2.3 Depósitos de suelo en general", 43),
        # a page deep in the book with lines ending in numbers is not a contents page
        Block(TEXT, "Peso unitario 18", 105),
        Block(TEXT, "Altura del muro 20", 105),
        Block(TEXT, "Ancho de la base 30", 105),
        Block(HEADING, "2.4 Suelos residuales", 105),
        Block(HEADING, "2.1 A continuación se muestran los resultados de un análisis", 110),
    ]
    result = structure_blocks(blocks, "libro", "Libro")
    headings = [(block.page, block.level, block.text) for block in result if block.kind == HEADING]
    assert (22, 1, "Capítulo 1: Ingeniería geotécnica: desde el principio") in headings
    assert (37, 1, "Capítulo 2: Origen de los depósitos del suelo") in headings
    assert (37, 2, "2.1 Introducción") in headings
    assert (37, 2, "2.2 Ciclo de las rocas y origen del suelo") in headings
    assert (105, 2, "2.4 Suelos residuales") in headings
    assert [level for _, level, _ in headings].count(1) == 2
    assert not any(text.startswith("2.1 A continuación") for _, _, text in headings)


def test_a_numbered_point_inside_a_chapter_does_not_open_chapter_one():
    # A run of PDF pages 99 to 148: it starts in chapter 4, and "1. Tamaño de grano" is a point of 4.2.
    blocks = [
        Block(TEXT, "C A P Í T U L O 4", 99),
        Block(TEXT, "Clasificación de suelos", 99),
        Block(TEXT, "4.1 Introducción", 99),
        Block(HEADING, "4.2 Sistema de clasificación AASHTO", 99),
        Block(HEADING, "1. Tamaño de grano", 101),
        Block(TEXT, "Grava: fracción que pasa el tamiz de 75 mm...", 101),
        Block(HEADING, "4.3 Sistema unificado de clasificación de suelo", 103),
    ]
    result = structure_blocks(blocks, "libro", "Libro")
    headings = [(block.page, block.level, block.text) for block in result if block.kind == HEADING]
    assert [text for _, level, text in headings if level == 1] == ["Capítulo 4: Clasificación de suelos"]
    assert (101, 3, "1. Tamaño de grano") in headings
    assert (103, 2, "4.3 Sistema unificado de clasificación de suelo") in headings
