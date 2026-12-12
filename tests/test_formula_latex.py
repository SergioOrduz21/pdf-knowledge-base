"""Equation numbers and the pix2tex reader, without the real model."""

from pathlib import Path

from pdfkb.blocks import FORMULA, Block
from pdfkb.formula_latex import (
    add_equation_numbers,
    check_against_pdf,
    equation_number_in,
    fix_accents,
    latex_letters,
    read_formulas_with_pix2tex,
    repair_with_pdf,
    tidy_latex,
)

PDF = Path(__file__).parent / "data" / "ecuaciones.pdf"  # source: ecuaciones.typ
HEIGHT = 255.12  # points (9 cm)


def formula(top: float, bottom: float, text: str = "") -> Block:
    # Boxes as Docling gives them: top-left origin, reaching over the number at the right.
    return Block(FORMULA, text, 1, extra={"bbox": [150.0, HEIGHT - top, 380.0, HEIGHT - bottom]})


def sample_formulas() -> list[Block]:
    return [formula(207, 180), formula(148, 126), formula(93, 69)]


def test_equation_number_in_text():
    assert equation_number_in("V Vs Vv (3.1)") == "3.1"
    assert equation_number_in("ver (2.10a) y (2.11)") == "2.11"
    assert equation_number_in("en 1998 (p. 12)") is None


def test_equation_numbers_are_read_next_to_the_formula():
    blocks = sample_formulas()
    assert add_equation_numbers(PDF, blocks) == 2
    assert [block.extra.get("equation_number") for block in blocks] == ["3.1", "3.2", None]
    assert 340 < blocks[0].extra["number_left"] < 350


def test_latex_is_checked_against_the_letters_of_the_pdf():
    chars = [("e", "Times-Italic"), ("V", "Times-Italic"), ("v", "Times-Italic"), ("V", "Times-Italic"), ("s", "Times-Italic")]
    assert check_against_pdf(r"e=\frac{V_{v}}{V_{s}}", chars) is None
    assert "sobra n; falta v" in check_against_pdf(r"e=\frac{V_{n}}{V_{s}}", chars)
    # bracket and root fonts give stray letters; Greek counts as Greek whatever letter the font uses
    greek = [("g", "Grk"), ("d", "Times-Italic"), ("a", "PBB"), ("B", "Rads"), ("W", "Times-Italic"), ("s", "Times-Italic"), ("V", "Times-Italic")]
    assert check_against_pdf(r"\gamma_{d}=\sqrt{\frac{W_{s}}{V}}", greek) is None
    assert "falta 0" in check_against_pdf(r"\frac{9.81}{100}", [(c, "Times-Roman") for c in "9.811000"])
    assert check_against_pdf("anything", []) is None  # scanned page: nothing to compare


def test_spanish_accents_and_split_numbers_are_fixed():
    assert fix_accents(r"e_{\mathrm{mix}}-e_{\mathrm{min}}", "emáx emín") == r"e_{\mathrm{máx}}-e_{\mathrm{mín}}"
    assert fix_accents(r"\mathrm{min}", "min") == r"\mathrm{min}"
    assert tidy_latex(r"\frac{9.8\,1\rho}{1000}") == r"\frac{9.81\rho}{1000}"
    assert tidy_latex(r"0.25\,+\,1.37") == r"0.25\,+\,1.37"


class FakeModel:
    """Answers with a wrong subscript first, then right on the sharper second picture."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.sizes = []

    def __call__(self, image):
        self.sizes.append(image.size)
        return self.answers.pop(0)


def test_only_numbered_formulas_are_read_and_a_second_try_fixes_a_mismatch():
    blocks = sample_formulas()
    add_equation_numbers(PDF, blocks)
    model = FakeModel([r"e=\frac{V_{n}}{V_{s}}", r"e=\frac{V_{v}}{V_{s}}", r"n=\frac{e}{1+e}", r"n=\frac{e}{1+e}"])
    counts = read_formulas_with_pix2tex(PDF, blocks, numbered_only=True, model=model)
    assert counts == {"read": 2, "review": 0, "skipped": 1, "unreadable": 0}
    assert blocks[0].latex == r"e=\frac{V_{v}}{V_{s}}" and "latex_check" not in blocks[0].extra
    assert blocks[2].latex is None
    assert model.sizes[1][0] > model.sizes[0][0]  # the second try uses the bigger picture
    # the equation number is cut out of the picture
    assert model.sizes[1][0] <= (blocks[0].extra["number_left"] - 150) * 3 + 12


def test_a_formula_that_never_matches_is_marked_for_review():
    blocks = sample_formulas()[:1]
    add_equation_numbers(PDF, blocks)
    counts = read_formulas_with_pix2tex(PDF, blocks, model=FakeModel([r"e=V_{n}", r"e=V_{n}"]))
    assert counts["review"] == 1
    assert "sobra n" in blocks[0].extra["latex_check"]
    assert blocks[0].latex == "e=V_{n}"


def test_function_names_and_math_italic_greek_match_the_pdf():
    latex = r"m_{\alpha(n)}=\cos\alpha_{n}+\frac{\tan\phi^{\prime}\sin\alpha_{n}}{F S}"
    pdf = [(char, "NewCMMath-Regular") for char in "𝑚𝛼(𝑛)=cos𝛼𝑛+tan𝜙′sin𝛼𝑛𝐹𝑆"]
    assert check_against_pdf(latex, pdf) is None


def test_array_column_specs_are_not_letters():
    assert latex_letters(r"\begin{array}{c c}{{x}}&{{y}}\end{array}") == latex_letters("x y")


def test_filler_from_pix2tex_is_thrown_away_and_marked():
    from pdfkb.formula_latex import CHECK_UNREADABLE, unreadable

    printed = [(char, "") for char in "SVwVv"]
    assert unreadable(r"\mathrm{~\sum~}\mathrm{~}\mathrm{~}\mathrm{~}", printed)
    assert unreadable(r"\begin{array}{c c}{{}}&{{}}\\ {{\cdot\cdot}}\end{array}", printed)
    assert not unreadable(r"S={\frac{V_{w}}{V_{v}}}", printed)

    blocks = sample_formulas()[:1]
    add_equation_numbers(PDF, blocks)
    filler = r"\begin{array}{c}{{\mathrm{~~~~~~~~}}}\end{array}"
    counts = read_formulas_with_pix2tex(PDF, blocks, model=FakeModel([filler, filler]))
    assert counts["unreadable"] == 1 and counts["read"] == 0
    assert blocks[0].latex is None
    assert blocks[0].extra["latex_check"] == CHECK_UNREADABLE


def test_values_inside_a_calculation_are_not_equation_numbers():
    assert equation_number_in("S(%) = (0.098)(2.66) / 0.48 (100) = 54.3%") is None
    assert equation_number_in("e = (2.66)(1000) / 1794.4 - 1 = 0.48") is None
    assert equation_number_in("Gs(9.81) / (1 + (0.20)Gs) = 16.2") is None
    assert equation_number_in("f(x) = 2 (b)") is None
    assert equation_number_in("SL = wi(%) - ( 3 . 3 9 )") == "3.39"
    assert equation_number_in("x = a + b (12.105a)") == "12.105a"


def test_an_equation_number_must_belong_to_its_chapter():
    from pdfkb.blocks import HEADING
    from pdfkb.formula_latex import fits_chapter

    assert fits_chapter("3.5", "3") and not fits_chapter("16.2", "3") and fits_chapter("16.2", None)
    blocks = [Block(HEADING, "3.2 Relaciones", 70), Block(FORMULA, "gsat gd(1 w) (16.2)", 75)]
    add_equation_numbers(PDF, blocks)
    assert "equation_number" not in blocks[1].extra


def chars(text: str, font: str = "Times-Italic") -> list[tuple[str, str]]:
    return [(char, font) for char in text]


def test_pix2tex_slips_are_fixed_only_when_the_pdf_agrees():
    # A subscript v read as \nu, the 50 of D50 read as "so" and "(%)" read as a letter with a subscript.
    assert repair_with_pdf(r"n={\frac{V_{\nu}}{V}}", chars("nVvV")) == r"n={\frac{V_{v}}{V}}"
    assert repair_with_pdf(r"\frac{0.06}{D_{\mathrm{so}}}", chars("0.06D50")) == r"\frac{0.06}{D_{\mathrm{50}}}"
    fixed = repair_with_pdf(r"w_{i}(\mathcal{Q}_{C})=\frac{m_{1}}{m_{2}}", chars("wi(%)m1m2"))
    assert fixed == r"w_{i}(\%)=\frac{m_{1}}{m_{2}}"
    assert check_against_pdf(fixed, chars("wi(%)m1m2")) is None
    # When the PDF really prints the Greek letter, nothing changes.
    assert repair_with_pdf(r"v=\nu A", [("v", "Times-Italic"), ("n", "Grk"), ("A", "Times-Italic")]) == r"v=\nu A"


def test_delta_in_the_operator_font_counts_as_a_greek_letter():
    assert check_against_pdf(r"i={\frac{\Delta h}{L}}", [("i", "Times-Italic"), ("¢", "Optr"), ("h", "Times-Italic"), ("L", "Times-Italic")]) is None


def test_a_doubtful_formula_keeps_the_pdf_text_next_to_its_latex(tmp_path):
    from pdfkb.render import formula_to_markdown
    from pdfkb.store import write_formula_review

    doubtful = Block(FORMULA, "Ur 1 exp a 8Tr m b", 301, latex=r"U_{r}=\mid-\exp(-8T_{r}/m)",
                     extra={"formula_id": "f0024", "latex_check": "no coincide con el texto del PDF (falta 1)"})
    good = Block(FORMULA, "n de 2rw", 302, latex=r"n=\frac{d_{e}}{2r_{w}}", extra={"formula_id": "f0025"})
    assert "```texto-pdf\nUr 1 exp a 8Tr m b\n```" in formula_to_markdown(doubtful)
    assert "texto-pdf" not in formula_to_markdown(good)

    records = [
        {"id": "f0024", "page": 301, "latex": doubtful.latex, "raw_text": doubtful.text,
         "latex_check": doubtful.extra["latex_check"]},
        {"id": "f0025", "page": 302, "latex": good.latex, "raw_text": good.text, "latex_check": None},
    ]
    path = tmp_path / "formulas_revision.md"
    write_formula_review(path, records, "Libro")
    text = path.read_text(encoding="utf-8")
    assert text.count("Texto tal cual del PDF") == 1
    assert "Ur 1 exp a 8Tr m b" in text
