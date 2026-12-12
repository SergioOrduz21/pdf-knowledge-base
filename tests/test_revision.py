from pdfkb.revision import NUMBER, WORD, Problem, _missing, _squeeze, compare


def test_a_word_is_found_without_its_ligature_or_cut_by_a_hyphen():
    page = _squeeze("La uencia del suelo y las penetracio Figura 3.10 nes de cono")
    heads = {"penetracio"}
    assert _missing(["fluencia", "penetraciones"], page, WORD, heads) == []
    assert _missing(["plagioclasa"], page, WORD, heads) == ["plagioclasa"]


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
