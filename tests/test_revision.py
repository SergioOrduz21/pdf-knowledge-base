from pdfkb.revision import NUMBER, WORD, Problem, _missing, _squeeze, check_book, compare


def test_a_word_is_found_without_its_ligature_or_cut_by_a_hyphen():
    page = _squeeze("La uencia del suelo y las penetracio Figura 3.10 nes de cono")
    heads = {"penetracio"}
    assert _missing(["fluencia", "penetraciones"], page, WORD, heads) == []
    assert _missing(["plagioclasa"], page, WORD, heads) == ["plagioclasa"]


def test_a_greek_letter_the_page_text_lacks_is_not_a_missing_word():
    # The PDF draws the Δ as a picture and the γ under a control code; the conversion has them.
    page = _squeeze("por unidad de área ess(p) y un hn\x04w. La fuerza")
    assert _missing(["es\U0001d6abs", "hn\U0001d6c4w"], page, WORD) == []
    assert _missing(["esΔt"], page, WORD) == ["esΔt"]


def test_a_number_missing_from_the_page_is_reported():
    page = _squeeze("Ca(Al2Si2O8) 0,25 mm")
    assert _missing(["O88 y 0,25"], page, NUMBER) == ["88"]


def test_compare_sorts_problems_into_new_still_there_and_fixed():
    before = [
        Problem("tabla", 39, "tabla 1 de la página", "t0005: aviso"),
        Problem("numero", 50, "88", "«88» en el texto"),
        Problem("numero", 300, "12", "«12» en el texto"),  # a page this run did not cover
    ]
    now = [
        Problem("tabla", 39, "tabla 1 de la página", "t0005: aviso"),
        Problem("palabra", 60, "ddee", "«ddee» en el texto"),
    ]
    groups = compare(now, before, range(1, 101))
    assert [p.key for p in groups["nuevo"]] == ["ddee"]
    assert [p.key for p in groups["sigue"]] == ["tabla 1 de la página"]
    assert [p.key for p in groups["arreglado"]] == ["88"]


def test_the_first_run_has_only_new_problems():
    now = [Problem("formula", 57, "ecuación 2.2", "ecuación 2.2: no coincide")]
    assert compare(now, None, range(1, 101)) == {"nuevo": now, "sigue": [], "arreglado": []}


class _NoSource:
    pages = 0


def test_sections_outside_their_chapter_or_missing_are_reported(tmp_path):
    (tmp_path / "blocks.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "tables").mkdir()
    (tmp_path / "tables" / "index.json").write_text("[]", encoding="utf-8")
    (tmp_path / "formulas.json").write_text("[]", encoding="utf-8")
    for folder, notes in {
        "01 Capítulo 1 Ingeniería": ["01.00 Capítulo 1.md", "01.01 1.1 Introducción.md", "01.02 1.3 Fin.md", "01.03 Rocas.md", "01.04 2.3 Depósitos.md"],
        "03 Capítulo 3 Relaciones": ["03.01 3.1 Introducción.md"],
        "04 1. Tamaño de grano": ["04.00 1. Tamaño de grano.md"],
    }.items():
        (tmp_path / "chapters" / folder).mkdir(parents=True)
        for note in notes:
            (tmp_path / "chapters" / folder / note).write_text("", encoding="utf-8")
    details = [p.detail for p in check_book(tmp_path, _NoSource())]
    assert "no salió el capítulo 2" in details
    assert "no salió la sección 1.2 como título" in details
    assert "la sección 2.3 quedó dentro del capítulo 1" in details
    assert "«1. Tamaño de grano» salió como capítulo" in details


def test_a_page_range_run_only_fixes_chapter_problems_of_its_own_chapters():
    before = [
        Problem("capitulo", 0, "sección 5.2", "no salió la sección 5.2 como título"),
        Problem("capitulo", 0, "sección 12.1", "no salió la sección 12.1 como título"),
        Problem("capitulo", 0, "sección 4.3 en capítulo 1", "la sección 4.3 quedó dentro del capítulo 1"),
    ]
    groups = compare([], before, range(99, 149), {4, 5, 6})
    assert [p.key for p in groups["arreglado"]] == ["sección 5.2"]
