"""Text that the PDF draws right to left is read back in order from the letter positions."""

import pytest

from pdfkb.glyphs import Glyph, read_backwards, reread, same_letters, text_by_position

# Helvetica advance widths at 12 pt, enough for the characters used here.
WIDTHS = {"0": 6.672, "1": 6.672, "2": 6.672, "3": 6.672, "6": 6.672, "9": 6.672, "–": 6.672, "4": 6.672, "5": 6.672, "7": 6.672, ".": 3.336, "T": 7.332, "a": 6.672, "m": 9.996, "i": 2.664, "z": 6.0}
PAGE_HEIGHT = 800


def placed(text: str, x: float, y: float) -> list[tuple[str, float, float]]:
    """Each character with the x where it is printed, left to right."""
    out = []
    for char in text:
        out.append((char, x, y))
        x += WIDTHS[char]
    return out


def as_glyphs(chars) -> list[Glyph]:
    return [Glyph(c, x, PAGE_HEIGHT - y - 9, x + WIDTHS[c], PAGE_HEIGHT - y) for c, x, y in chars]


def make_pdf(path, runs) -> None:
    """A one-page PDF that draws each run's characters in the given order (forward or backwards)."""
    ops = []
    for chars in runs:
        for char, x, y in chars:
            ops.append(f"1 0 0 1 {x:.3f} {y:.3f} Tm ({char}) Tj")
    stream = ("BT /F1 12 Tf\n" + "\n".join(ops) + "\nET").encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    data = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(data))
        data += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(data)
    data += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    data += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    data += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(data)


def test_backwards_number_is_rebuilt_from_positions():
    glyphs = as_glyphs(list(reversed(placed("4.750", 100, 500))))
    assert read_backwards("0 5 7 . 4", "4.750")
    assert text_by_position(glyphs) == "4.750"
    assert reread(glyphs, (90, 280, 140, 310), "0 5 7 . 4") == "4.750"


def test_text_drawn_in_order_is_left_alone():
    glyphs = as_glyphs(placed("Tamiz", 100, 500))
    assert not read_backwards("Tamiz", "Tamiz")
    assert reread(glyphs, (90, 280, 160, 310), "Tamiz") is None


def test_words_and_lines_keep_their_spaces():
    first = list(reversed(placed("10", 100, 500)))
    second = list(reversed(placed("4.750", 130, 500)))
    below = list(reversed(placed("0.5", 100, 485)))
    assert text_by_position(as_glyphs(first + second + below)) == "10 4.750 0.5"


def test_letters_must_match_or_the_cell_is_kept():
    glyphs = as_glyphs(list(reversed(placed("4.750", 100, 500))))
    assert reread(glyphs, (90, 280, 140, 310), "1 2 3") is None  # the box doesn't hold this cell
    assert same_letters("10 21.6", "0 1,6 . 1 2")  # Docling glued two cells with a comma
    assert read_backwards("0 1,6 . 1 2", "10 21.6")


def test_superscripts_out_of_line_are_not_reordered():
    # "(kN/m3)" rebuilt by position puts the raised 3 first; Docling's order is right, keep it.
    assert not read_backwards("(kN/m3)", "3 (kN/m )")


def test_docling_table_cell_is_fixed_from_the_pdf(tmp_path):
    pytest.importorskip("pypdfium2")
    docling_core = pytest.importorskip("docling_core")  # noqa: F841
    from docling_core.types.doc import BoundingBox, CoordOrigin, DoclingDocument, ProvenanceItem, Size, TableCell, TableData

    from pdfkb.engines.docling_engine import NOTE_REORDERED, docling_document_to_blocks, reorder_backwards_text
    from pdfkb.glyphs import PageGlyphs

    pdf = tmp_path / "tabla.pdf"
    make_pdf(pdf, [placed("Tamiz", 100, 600), list(reversed(placed("4.750", 100, 500)))])

    def box(left, top, right, bottom):
        return BoundingBox(l=left, t=top, r=right, b=bottom, coord_origin=CoordOrigin.TOPLEFT)

    document = DoclingDocument(name="t")
    document.add_page(page_no=1, size=Size(width=600, height=800))
    cells = [
        TableCell(text="Tamiz", bbox=box(95, 185, 160, 205), start_row_offset_idx=0, end_row_offset_idx=1, start_col_offset_idx=0, end_col_offset_idx=1),
        TableCell(text="0 5 7 . 4", bbox=box(95, 285, 140, 305), start_row_offset_idx=1, end_row_offset_idx=2, start_col_offset_idx=0, end_col_offset_idx=1),
    ]
    prov = ProvenanceItem(page_no=1, bbox=box(90, 180, 200, 310), charspan=(0, 1))
    document.add_table(data=TableData(num_rows=2, num_cols=1, table_cells=cells), prov=prov)

    glyphs = PageGlyphs(pdf)
    try:
        reordered = reorder_backwards_text(document, glyphs)
    finally:
        glyphs.close()
    table = docling_document_to_blocks(document, reordered_tables=reordered)[0]
    assert table.table_rows == [["Tamiz"], ["4.750"]]
    assert NOTE_REORDERED in table.extra["fixed_notes"]
    assert "review_notes" not in table.extra  # the numbers are right now, nothing to review


def test_glued_rows_are_split_by_line_height():
    from pdfkb.glyphs import Line, stack_rows

    def column(texts, top=100.0, step=12.0):
        return [Line(text, top + i * step, top + i * step + 10) for i, text in enumerate(texts)]

    names = column(["Cuarzo", "Caolinita", "Ilita", "Hornblenda"])
    values = column(["2.65", "2.6", "2.8", "3.0–3.47"])
    assert stack_rows([names, values]) == [
        ["Cuarzo", "2.65"], ["Caolinita", "2.6"], ["Ilita", "2.8"], ["Hornblenda", "3.0–3.47"],
    ]
    # A cell that only wraps its text over two lines is not several rows.
    assert stack_rows([column(["Arena limosa angular", "de grano denso"]), column(["0.4"])]) is None


def test_table_without_title_row_is_flagged():
    from pdfkb.blocks import TABLE, Block
    from pdfkb.textfix import NOTE_NO_HEADER, check_table

    table = Block(TABLE, "", 55, table_rows=[["4", "4.750"], ["6", "3.350"]])
    check_table(table)
    assert NOTE_NO_HEADER in table.extra["review_notes"]
    titled = Block(TABLE, "", 55, table_rows=[["Tamiz núm.", "Abertura (mm)"], ["4", "4.750"]])
    check_table(titled)
    assert NOTE_NO_HEADER not in titled.extra.get("review_notes", [])


def test_table_label_in_first_cell_goes_to_the_caption():
    from pdfkb.blocks import TABLE, Block
    from pdfkb.textfix import check_table

    table = Block(TABLE, "", 100, table_rows=[["Tabla 4.1 Clasificación general", "Materiales granulares"], ["A-1", "A-2"]],
                  caption="Clasificación de materiales de carreteras subrasantes")
    check_table(table)
    assert table.table_rows[0][0] == "Clasificación general"
    assert table.caption == "Tabla 4.1 Clasificación de materiales de carreteras subrasantes"


def test_formula_gets_its_greek_letters_and_order_back():
    from pdfkb.glyphs import formula_text

    def glyph(char, left, right, font="TimesLTStd-Italic"):
        return Glyph(char, left, 100, right, 110, font)

    # "ρs" drawn with a Greek font that stores ρ as "r", then "(2.1)" drawn right to left.
    glyphs = [
        glyph("r", 100, 106, "Grk"), glyph("s", 106, 112),
        glyph(")", 154, 158), glyph("1", 148, 154), glyph(".", 145, 148), glyph("2", 139, 145), glyph("(", 135, 139),
    ]
    assert formula_text(glyphs, (90, 90, 200, 120), "r s ) 1 . 2 (") == "ρs (2.1)"
    # Nothing to change: same letters, read forward, no Greek font.
    plain = [glyph("x", 100, 106), glyph("y", 106, 112)]
    assert formula_text(plain, (90, 90, 200, 120), "x y") is None


def test_equation_number_with_spaces_or_backwards():
    from pdfkb.formula_latex import equation_number_in

    assert equation_number_in("D10 ( 2 . 7 )") == "2.7"
    assert equation_number_in(") 6 . 2 ( K B 30h") == "2.6"
    assert equation_number_in("f(x) = 2 (b)") is None


def test_backwards_range_with_a_different_dash_is_reread():
    glyphs = as_glyphs(list(reversed(placed("0.9–1.4", 100, 500))))
    assert reread(glyphs, (90, 280, 160, 310), "4 . 1 - 9 . 0") == "0.9–1.4"


def test_a_row_is_reread_when_docling_split_a_backwards_word_between_cells():
    from pdfkb.glyphs import reread_row

    # "10" and "21.6" are drawn backwards; Docling put the "1" of "10" in the second cell.
    glyphs = as_glyphs(list(reversed(placed("10", 100, 500))) + list(reversed(placed("21.6", 140, 500))))
    boxes = [(95, 280, 120, 310), (135, 280, 175, 310)]
    assert reread_row(glyphs, boxes, ["0", "1 6 . 1 2"]) == ["10", "21.6"]
    assert reread_row(glyphs, boxes, ["10", "21.6"]) is None  # already right
    assert reread_row(glyphs, boxes, ["0", "9 9"]) is None  # other letters: not this row


def test_letters_line_up_with_their_boxes_on_every_line(tmp_path):
    pytest.importorskip("pypdfium2")
    import pypdfium2

    from pdfkb.glyphs import read_page_glyphs

    pdf = tmp_path / "lineas.pdf"
    runs = [placed("Tamiz", 100, 600), placed("10", 300, 600), list(reversed(placed("4.750", 100, 500))), placed("0.5", 100, 400)]
    make_pdf(pdf, runs)
    document = pypdfium2.PdfDocument(str(pdf))
    try:
        glyphs = read_page_glyphs(document[0])
    finally:
        document.close()
    expected = {(char, round(x)) for run in runs for char, x, _y in run}
    assert {(glyph.char, round(glyph.left)) for glyph in glyphs} == expected


def test_rows_with_backwards_words_spread_over_cells_are_read_again_from_the_page():
    pytest.importorskip("docling_core")
    from docling_core.types.doc import BoundingBox, CoordOrigin, TableCell

    from pdfkb.engines.docling_engine import rebuild_backwards_rows

    # Two printed lines, "Tamiz 4.750" and "Tamiz 10", with the numbers drawn backwards.
    # Docling made one row of both lines and cut its columns through the numbers.
    glyphs = as_glyphs(
        placed("Tamiz", 100, 500) + list(reversed(placed("4.750", 170, 500)))
        + placed("Tamiz", 100, 485) + list(reversed(placed("10", 205, 485)))
    )
    height = PAGE_HEIGHT

    def cell(column, left, right, text, row=0):
        return TableCell(
            text=text, bbox=BoundingBox(l=left, t=285, r=right, b=320, coord_origin=CoordOrigin.TOPLEFT),
            start_row_offset_idx=row, end_row_offset_idx=row + 1, start_col_offset_idx=column, end_col_offset_idx=column + 1,
        )

    def text_in(left, right):
        return " ".join(g.char for g in glyphs if left <= (g.left + g.right) / 2 <= right)

    grid = [[cell(0, 95, 160, text_in(95, 160)), cell(1, 160, 212, text_in(160, 212)), cell(2, 212, 240, text_in(212, 240))]]
    assert rebuild_backwards_rows(grid, glyphs, height) == [(0, 0, [["Tamiz", "4.750", ""], ["Tamiz", "10", ""]])]

    # The same row in the right order is left alone.
    fine = [[cell(0, 95, 160, "Tamiz Tamiz"), cell(1, 160, 240, "4.750 10")]]
    assert rebuild_backwards_rows(fine, glyphs, height) == []


def test_a_label_between_two_lines_does_not_merge_them():
    from pdfkb.glyphs import pieces_by_position

    # "Tamiz" printed on two lines 11 points apart, a label centered between them
    # (like "Plagioclasa" before a brace that spans "feldespato de calcio" and
    # "feldespato de sodio"), and the tall brace itself.
    glyphs = as_glyphs(placed("Tamiz", 100, 500) + placed("Tamiz", 100, 489) + placed("ma", 40, 494.5))
    glyphs.append(Glyph("{", 90, PAGE_HEIGHT - 494.5 - 15, 95, PAGE_HEIGHT - 494.5 + 6))
    lines = [[piece.text for piece in pieces] for _, pieces in pieces_by_position(glyphs)]
    assert lines == [["Tamiz"], ["ma", "{"], ["Tamiz"]]


def test_two_values_under_one_wide_column_go_to_the_empty_column_beside_it():
    pytest.importorskip("docling_core")
    from docling_core.types.doc import BoundingBox, CoordOrigin, TableCell

    from pdfkb.engines.docling_engine import rebuild_backwards_rows

    # One printed line, "Tamiz 4.750 10", with the numbers drawn backwards. Docling's
    # second column is wide enough to cover both numbers, and the third one sits further
    # right (in the AASHTO table the columns come from the top half, laid out differently).
    glyphs = as_glyphs(placed("Tamiz", 100, 500) + list(reversed(placed("4.750", 170, 500))) + list(reversed(placed("10", 215, 500))))

    def cell(column, left, right, text):
        return TableCell(
            text=text, bbox=BoundingBox(l=left, t=290, r=right, b=310, coord_origin=CoordOrigin.TOPLEFT),
            start_row_offset_idx=0, end_row_offset_idx=1, start_col_offset_idx=column, end_col_offset_idx=column + 1,
        )

    numbers = " ".join(g.char for g in glyphs if g.left >= 160)
    grid = [[cell(0, 95, 160, "Tamiz"), cell(1, 160, 240, numbers), cell(2, 250, 290, "")]]
    assert rebuild_backwards_rows(grid, glyphs, PAGE_HEIGHT) == [(0, 0, [["Tamiz", "4.750", "10"]])]


def test_backwards_number_that_reads_the_same_both_ways_loses_its_spaces():
    # The PDF draws "9.9" right to left, Docling gives "9 . 9", and no direction can be told.
    glyphs = as_glyphs(list(reversed(placed("9.9", 100, 500))))
    assert reread(glyphs, (90, 280, 140, 310), "9 . 9") == "9.9"
    glyphs = as_glyphs(list(reversed(placed("20.02", 100, 500))))
    assert reread(glyphs, (90, 280, 140, 310), "2 0 . 0 2") == "20.02"
    glyphs = as_glyphs(placed("9.9", 100, 500))
    assert reread(glyphs, (90, 280, 140, 310), "9.9") is None
