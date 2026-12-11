from pdfkb.blocks import FORMULA, HEADING, TABLE, TEXT, Block
from pdfkb.notes import plan_notes, units_cost, write_notes
from pdfkb.structure import assign_heading_levels


def long_section_blocks(paragraphs=120):
    blocks = [
        Block(HEADING, "Capítulo 5 Muros de contención", 100),
        Block(TEXT, "Introducción al capítulo.", 100),
        Block(HEADING, "5.1 Empuje de tierras", 101),
    ]
    for number in range(paragraphs):
        page = 101 + number // 10
        blocks.append(Block(TEXT, f"Párrafo {number} sobre el empuje activo de Rankine.", page))
        if number % 20 == 5:
            blocks.append(Block(TEXT, "El coeficiente se calcula así:", page))
            blocks.append(Block(FORMULA, "Ka = tan2(45 - phi/2)", page, latex=r"K_a = \tan^2(45^\circ - \phi/2)"))
        if number % 30 == 7:
            rows = [["phi", "Ka"]] + [[str(angle), "0.3"] for angle in range(20, 41, 2)]
            blocks.append(Block(TABLE, "", page, table_rows=rows, caption="Tabla 5.1"))
    blocks.append(Block(HEADING, "5.2 Estabilidad", 115))
    blocks.append(Block(TEXT, "Texto corto.", 115))
    return assign_heading_levels(blocks)


def test_short_sections_are_one_note_each():
    notes = plan_notes(long_section_blocks(paragraphs=10), max_lines=500)
    assert [note.name for note in notes] == [
        "01.00 Capítulo 5 Muros de contención",
        "01.01 5.1 Empuje de tierras",
        "01.02 5.2 Estabilidad",
    ]
    assert notes[0].children == notes[1:]


def test_long_section_is_split_into_numbered_parts_without_cutting_blocks():
    blocks = long_section_blocks()
    notes = plan_notes(blocks, max_lines=200)
    parts = [note for note in notes if note.section == "5.1 Empuje de tierras"]
    assert len(parts) >= 2
    assert [note.part for note in parts] == list(range(1, len(parts) + 1))
    assert parts[0].name.endswith(f"(parte 1 de {len(parts)})")
    for note in parts:
        assert units_cost(note.blocks) <= 200
    # every block appears exactly once, in order
    flattened = [block for note in parts for block in note.blocks]
    section = blocks[2:-2]
    assert flattened == section
    # a sentence ending in ':' stays with its formula
    for note in parts:
        for index, block in enumerate(note.blocks):
            if block.kind == TEXT and block.text.endswith(":"):
                assert note.blocks[index + 1].kind == FORMULA
    # parts are balanced: none is tiny
    sizes = [units_cost(note.blocks) for note in parts]
    assert min(sizes) > max(sizes) / 3


def test_part_notes_have_frontmatter_and_links(tmp_path):
    metadata = {"book_id": "das-muros", "title": "Muros", "source_file": "muros.pdf"}
    notes = write_notes(tmp_path, metadata, long_section_blocks(), max_lines=200)
    folder = tmp_path / "chapters" / "01 Capítulo 5 Muros de contención"
    second = next(note for note in notes if note.part == 2)
    text = (folder / f"{second.name}.md").read_text(encoding="utf-8")
    assert 'section: "5.1 Empuje de tierras"' in text
    assert "part: 2" in text and f"parts: {second.parts}" in text
    assert 'chapter: "Capítulo 5 Muros de contención"' in text
    assert "pdf_page_start:" in text
    assert "[[das-muros/chapters/01 Capítulo 5 Muros de contención/01.01 5.1 Empuje de tierras (parte 1 de" in text
    assert "continuación (parte 2 de" in text
