"""Equation numbers and formula-to-LaTeX with pix2tex.

Docling finds where each formula is on the page. This module:

1. reads the printed equation number, like "(3.4)", from the PDF text next to it;
2. cuts the formula out of the page as a picture and turns it into LaTeX with
   pix2tex (LaTeX-OCR, MIT), which takes about half a second per formula on CPU;
3. checks the LaTeX against the letters the PDF itself has in that spot, and
   marks the formula for review when they don't match.

Docling's own formula model stays available as the slow alternative
(``formula_reader="docling"``).
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import shutil
import unicodedata
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Callable, Optional

from .blocks import FORMULA, HEADING, Block

log = logging.getLogger(__name__)

PIX2TEX = "pix2tex"
DOCLING = "docling"
FORMULA_READERS = (PIX2TEX, DOCLING)

# "(3.4)", "(2.10a)". Kept to chapter.number so page numbers and years don't match.
# "(3.4)", also with the spaces some PDFs put between every character: "( 3 . 4 )".
EQUATION_NUMBER = re.compile(r"\(\s*([1-9](?:\s?\d)?\s?\.\s?\d(?:\s?\d){0,2}\s?[a-z]?)\s*\)")
# "3.4 Relaciones..." or "Capítulo 3": the chapter a heading belongs to.
HEADING_CHAPTER = re.compile(r"^\s*(?:cap[ií]tulo\s+)?(\d{1,2})(?:\.\d{1,3})*\b", re.IGNORECASE)

# pix2tex weights: fixed release and hashes, so the program never runs a file that changed.
WEIGHTS_RELEASE = "https://github.com/lukas-blecher/LaTeX-OCR/releases/download/v0.0.1/"
WEIGHTS = {
    "weights.pth": "a63d9141c53d266cb682fb5a8bd83bd5cbe283145e0e78ebdc0f895195a1dfaa",
    "image_resizer.pth": "1c3820659985ad142b526490bb25c23d977176ac2073591b3bddada692718458",
}

# Pictures: the page is drawn at 216 dpi. pix2tex reads best a copy shrunk to 60 % (about 130 dpi);
# when that one doesn't match the PDF, the full-size copy gets a second try.
RENDER_SCALE = 3.0
GREEDY = 1e-4
PICTURE_SIZES = (0.6, 1.0)
PAPER = 185  # gray levels above this (paper and shaded boxes) become white
MARGIN = 6  # pixels of white around the formula

# How a Greek letter is typed in Symbol-style fonts, so LaTeX and PDF text can be compared.
GREEK_AS_LATIN = {
    "alpha": "a", "beta": "b", "gamma": "g", "delta": "d", "epsilon": "e", "varepsilon": "e", "eta": "h",
    "theta": "q", "lambda": "l", "mu": "m", "nu": "n", "pi": "p", "rho": "r", "sigma": "s", "tau": "t",
    "phi": "f", "varphi": "f", "chi": "c", "psi": "y", "omega": "w", "upsilon": "u",
    "Delta": "D", "Sigma": "S", "Phi": "F", "Omega": "W", "Gamma": "G",
}
UNICODE_GREEK = {
    "α": "a", "β": "b", "γ": "g", "δ": "d", "ε": "e", "η": "h", "θ": "q", "λ": "l", "μ": "m", "ν": "n",
    "π": "p", "ρ": "r", "σ": "s", "τ": "t", "φ": "f", "χ": "c", "ψ": "y", "ω": "w", "υ": "u",
    "Δ": "D", "Σ": "S", "Φ": "F", "Ω": "W", "Γ": "G",
}


# ---------------------------------------------------------------- equation numbers


def equation_number_in(text: str) -> Optional[str]:
    """The last "(N.M)" in a piece of text, without the parentheses or spaces.

    Some PDFs draw the number right to left, so ") 6 . 2 (" is read too, as "2.6".
    """
    text = text or ""
    found = _standalone_numbers(text)
    if not found and re.search(r"\)\s*\d", text):
        found = _standalone_numbers(text[::-1])
    return found[-1] if found else None


def _standalone_numbers(text: str) -> list[str]:
    """Each "(N.M)" that stands alone, not a value inside a calculation.

    In "(0.098)(2.66)" or "Gs(9.81)" the brackets touch another bracket or a letter:
    those are numbers being multiplied, not an equation's label.
    """
    numbers = []
    for match in EQUATION_NUMBER.finditer(text):
        before = text[match.start() - 1] if match.start() > 0 else " "
        after = text[match.end()] if match.end() < len(text) else " "
        if before.isalnum() or before in ")]" or after == "(" or after.isalnum():
            continue
        numbers.append(match.group(1).replace(" ", ""))
    return numbers


def fits_chapter(number: str, chapter: Optional[str]) -> bool:
    """Books number equations by chapter: (3.4) can only be in chapter 3."""
    return chapter is None or number.split(".")[0] == chapter


def add_equation_numbers(pdf_path: Path, blocks: list[Block]) -> int:
    """Fill ``extra["equation_number"]`` for each formula. Returns how many have one.

    Looks first at the formula's own text and then at the PDF text on the same
    line to its right, where books print the number. A number only counts when it
    stands alone and matches the chapter of the headings above it, so values in a
    worked example, like "(0.098)(2.66)" or "(16.2)" in chapter 3, are not taken.
    """
    pages = _PdfPages(pdf_path) if any(_box(block) for block in blocks if block.kind == FORMULA) else None
    count = 0
    chapter = None
    try:
        for block in blocks:
            if block.kind == HEADING:
                match = HEADING_CHAPTER.match(block.text)
                if match:
                    chapter = str(int(match.group(1)))
                continue
            if block.kind != FORMULA:
                continue
            number = equation_number_in(block.text)
            if number and not fits_chapter(number, chapter):
                number = None
            box = _box(block)
            if box and pages is not None:
                found = pages.number_right_of(block.page, box)
                if found and fits_chapter(found[0], chapter):
                    number, block.extra["number_left"] = found
            if number:
                block.extra["equation_number"] = number
                count += 1
    finally:
        if pages is not None:
            pages.close()
    return count


# ---------------------------------------------------------------- checking against the PDF

GREEK = "Γ"  # every Greek letter counts the same: fonts type them with different Latin letters
GREEK_NAMES = set(GREEK_AS_LATIN) | {"vartheta", "varrho", "varsigma", "zeta", "xi", "kappa", "iota", "omicron"}
# Fonts that only draw big brackets, roots and operators; their "letters" are pieces of those.
DELIMITER_FONT = re.compile(r"rads|pbb|optr|extension|mtextra|cmex|delim|bracket|radical", re.IGNORECASE)
# Greek letters that live in an operator font ("Optr") under another character.
OPERATOR_FONT_GREEK = {"¢"}


def _plain(text: str) -> str:
    return "".join(char for char in unicodedata.normalize("NFKD", text) if not unicodedata.combining(char))


# Functions the PDF prints as plain letters ("tan", "cos"), so their letters count.
OPERATOR_NAMES = {
    "sin", "cos", "tan", "cot", "sec", "csc", "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh",
    "log", "ln", "exp", "lim", "max", "min", "sup", "inf", "det", "dim", "deg", "arg",
}
# Environment names and column specs (\begin{array}{c c}) are not printed.
ENVIRONMENT = re.compile(r"\\(?:begin\{[A-Za-z*]+\}(?:\{[^{}]*\})?|end\{[A-Za-z*]+\})")


def _command(match: re.Match) -> str:
    name = match.group(1)
    if name in GREEK_NAMES or name.lower() in GREEK_NAMES:
        return GREEK
    if name in OPERATOR_NAMES:
        return f" {name} "
    return " "


def latex_letters(latex: str) -> Counter:
    """Letters and digits a LaTeX formula shows; Greek letters all count as one kind."""
    text = re.sub(r"\\([A-Za-z]+)", _command, ENVIRONMENT.sub(" ", latex))
    counts = Counter()
    for char in _plain(text):
        if char == GREEK or char in UNICODE_GREEK:
            counts[GREEK] += 1
        elif char.isalnum():
            counts[char] += 1
    return counts


def pdf_letters(chars: list[tuple[str, str]]) -> Counter:
    """Letters and digits of the PDF text, as (character, font name) pairs."""
    from .inspect_pdf import GREEK_FONT_HINTS

    counts = Counter()
    for char, font in chars:
        name = (font or "").lower()
        if DELIMITER_FONT.search(name):
            if char in OPERATOR_FONT_GREEK and "optr" in name:
                counts[GREEK] += 1  # this operator font types the capital Delta as "¢"
            continue
        plain = _plain(char)  # math italic letters (𝛾, 𝑐) fold to plain ones
        if any(letter in UNICODE_GREEK for letter in plain) or (
            char.isalpha() and any(hint in name for hint in GREEK_FONT_HINTS)
        ):
            counts[GREEK] += 1
            continue
        for letter in plain:
            if letter.isalnum():
                counts[letter] += 1
    return counts


def fix_accents(latex: str, pdf_text: str) -> str:
    """pix2tex reads the Spanish "máx" as "mix" and "mín" as "min"; put the accents back."""
    folded = (pdf_text or "").lower()
    if "máx" in folded:
        latex = latex.replace(r"\mathrm{mix}", r"\mathrm{máx}").replace(r"\mathrm{max}", r"\mathrm{máx}")
    if "mín" in folded:
        latex = latex.replace(r"\mathrm{min}", r"\mathrm{mín}")
    return latex


SPACE_IN_NUMBER = re.compile(r"(?<=[\d.])(?:\\[,;:! ]|\s)+(?=\d)")


def tidy_latex(latex: str) -> str:
    """Remove the thin spaces pix2tex sometimes puts inside a number ("9.8\\,1" -> "9.81")."""
    return SPACE_IN_NUMBER.sub("", latex).strip()


# Letters pix2tex mixes up with a Greek letter, and Latin letters or digits it mixes up with each other.
GREEK_LOOKALIKES = {
    "v": (r"\nu", r"\upsilon", r"\gamma"), "w": (r"\nu", r"\omega", r"\varpi"), "n": (r"\eta", r"\iota", r"\pi"),
    "u": (r"\mu", r"\upsilon"), "k": (r"\kappa",), "x": (r"\chi",), "p": (r"\rho",), "o": (r"\circ", r"\sigma"),
    "s": (r"\circ",),
}
CHAR_LOOKALIKES = {
    ("o", "0"), ("O", "0"), ("s", "5"), ("S", "5"), ("l", "1"), ("I", "1"), ("i", "1"), ("z", "2"), ("Z", "2"),
    ("b", "6"), ("g", "9"), ("v", "w"), ("w", "v"), ("u", "v"), ("r", "v"), ("c", "e"), ("e", "c"), ("m", "n"),
    ("n", "m"),
}
_SPACE = r"(?:\s|\\[,;:! ])*"
_ATOM = r"(?:\{?\\[A-Za-z]+(?:\{[^{}]*\})?\}?|\{[^{}]*\}|[A-Za-z0-9])"
_SCRIPT = r"(?:\s*[_^]\s*(?:\{(?:[^{}]|\{[^{}]*\})*\}|[A-Za-z0-9]|\\[A-Za-z]+))"
# "(%)" that pix2tex read as a letter with a subscript: "(\sigma_{O})", "(\mathcal{Q}_{C})".
PERCENT_MISREAD = re.compile(r"(\\left\(|\()" + _SPACE + _ATOM + _SCRIPT + "+" + _SPACE + r"(\\right\)|\))")
MAX_REPAIRS = 12


def _distance(latex: str, printed: Counter) -> int:
    shown = latex_letters(latex)
    return sum((shown - printed).values()) + sum((printed - shown).values())


def _repair_candidates(latex: str, printed: Counter, want_percent: bool) -> list[str]:
    shown = latex_letters(latex)
    extra, missing = shown - printed, printed - shown
    found = []
    if want_percent:
        for match in PERCENT_MISREAD.finditer(latex):
            found.append(latex[: match.start()] + match.group(1) + r"\%" + match.group(2) + latex[match.end() :])
    for letter in missing:
        for command in GREEK_LOOKALIKES.get(letter, ()):
            if extra[GREEK] or command == r"\circ":
                for match in re.finditer(re.escape(command) + r"(?![A-Za-z])", latex):
                    found.append(latex[: match.start()] + letter + latex[match.end() :])
    for wrong in extra:
        for right in missing:
            if (wrong, right) not in CHAR_LOOKALIKES:
                continue
            for match in re.finditer(re.escape(wrong), latex):
                if re.search(r"\\[A-Za-z]*$", latex[: match.start()]):
                    continue  # a letter inside a command name such as \frac
                found.append(latex[: match.start()] + right + latex[match.end() :])
    return found


def repair_with_pdf(latex: str, chars: list[tuple[str, str]]) -> str:
    """Fix pix2tex's usual slips (a subscript v read as \nu, "50" read as "so", "(%)" read as a letter)
    one at a time, and keep a change only when it brings the LaTeX closer to the letters the PDF prints."""
    if not chars or not latex:
        return latex
    printed = pdf_letters(chars)
    percents = sum(char == "%" for char, _font in chars)
    best, distance = latex, _distance(latex, printed)
    for _ in range(MAX_REPAIRS):
        if distance == 0:
            break
        want_percent = best.count(r"\%") < percents
        better = None
        for candidate in _repair_candidates(best, printed, want_percent):
            score = _distance(candidate, printed)
            if score < distance:
                better, distance = candidate, score
        if better is None:
            break
        best = better
    return best


def _describe(counts: Counter) -> str:
    return ", ".join(("una letra griega" if char == GREEK else char) for char in sorted(counts.elements()))


def check_against_pdf(latex: str, chars: list[tuple[str, str]]) -> Optional[str]:
    """None when the LaTeX has the same letters and digits as the PDF in that spot; otherwise what differs."""
    if not chars:
        return None  # scanned page: nothing to compare with
    shown, printed = latex_letters(latex), pdf_letters(chars)
    extra, missing = shown - printed, printed - shown
    if not extra and not missing:
        return None
    parts = []
    if extra:
        parts.append(f"sobra {_describe(extra)}")
    if missing:
        parts.append(f"falta {_describe(missing)}")
    return "no coincide con el texto del PDF (" + "; ".join(parts) + "): puede haber un subíndice o un número mal leído"


# pix2tex reads at least this share of the PDF's letters, or its answer is filler.
MIN_LETTERS_READ = 0.3
CHECK_UNREADABLE = (
    "pix2tex no pudo leer esta fórmula (salió vacía o solo con espacios y puntos), así que no guardé su LaTeX. "
    "Pásala a mano mirando el PDF"
)


def unreadable(latex: str, chars: list[tuple[str, str]]) -> bool:
    """True when pix2tex gave back filler (empty arrays, "\\mathrm{~}" over and over) instead of the formula."""
    shown = latex_letters(latex)
    if not chars:
        return sum(shown.values()) < 2
    printed = pdf_letters(chars)
    found = sum((shown & printed).values())
    return found < max(2, MIN_LETTERS_READ * sum(printed.values()))


# ---------------------------------------------------------------- pix2tex


def pix2tex_available() -> bool:
    from importlib.util import find_spec

    return find_spec("pix2tex") is not None


def models_dir() -> Path:
    base = os.environ.get("PDFKB_MODELS")
    if base:
        return Path(base) / "pix2tex"
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "pdfkb" / "modelos" / "pix2tex"
    return Path.home() / ".cache" / "pdfkb" / "pix2tex"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_weights(folder: Optional[Path] = None, say: Callable[[str], None] = log.info) -> Path:
    """Download the pix2tex weights once (about 120 MB) and check their hashes."""
    folder = folder or models_dir()
    folder.mkdir(parents=True, exist_ok=True)
    for name, expected in WEIGHTS.items():
        target = folder / name
        if target.exists() and _sha256(target) == expected:
            continue
        say(f"pix2tex: descargando {name} (solo la primera vez)…")
        partial = target.with_suffix(".parcial")
        with urllib.request.urlopen(WEIGHTS_RELEASE + name, timeout=120) as response, partial.open("wb") as handle:
            shutil.copyfileobj(response, handle)
        if _sha256(partial) != expected:
            partial.unlink(missing_ok=True)
            raise RuntimeError(f"El archivo {name} de pix2tex no es el esperado; no lo uso.")
        partial.replace(target)
    return folder


def load_pix2tex(threads: int = 4, say: Callable[[str], None] = log.info):
    """A ready pix2tex model (``model(image) -> latex``)."""
    import importlib.util

    import torch
    from munch import Munch

    folder = ensure_weights(say=say)
    torch.set_num_threads(max(1, threads))
    root = logging.getLogger()
    level = root.level
    from pix2tex.cli import LatexOCR

    package = Path(importlib.util.find_spec("pix2tex").origin).parent
    arguments = Munch(
        config=str(package / "model" / "settings" / "config.yaml"),
        checkpoint=str(folder / "weights.pth"),
        no_cuda=True,
        no_resize=False,
        temperature=GREEDY,  # pix2tex samples by default (0.2); near zero gives the same answer every time
    )
    try:
        return LatexOCR(arguments)
    finally:
        root.setLevel(level)  # pix2tex silences every log on load


def _quiet_call(model, image) -> str:
    """pix2tex logs malformed debug lines on every call; keep them out of the user's log."""
    root = logging.getLogger()
    level = root.level
    root.setLevel(max(level, logging.WARNING))
    try:
        return model(image)
    finally:
        root.setLevel(level)


def read_formulas_with_pix2tex(
    pdf_path: Path,
    blocks: list[Block],
    numbered_only: bool = True,
    threads: int = 4,
    on_progress: Optional[Callable[[str], None]] = None,
    model=None,
) -> dict:
    """Put LaTeX on the formula blocks that have a place on the page. Returns counts."""
    say = on_progress or log.info
    todo = [block for block in blocks if block.kind == FORMULA and _box(block)]
    skipped = 0
    if numbered_only:
        skipped = sum(1 for block in todo if not block.extra.get("equation_number"))
        todo = [block for block in todo if block.extra.get("equation_number")]
    counts = {"read": 0, "review": 0, "skipped": skipped, "unreadable": 0}
    if not todo:
        return counts
    model = model or load_pix2tex(threads, say)
    pages = _PdfPages(pdf_path)
    try:
        for done, block in enumerate(todo, start=1):
            if done == 1 or done % 10 == 0:
                say(f"pix2tex: fórmula {done} de {len(todo)}")
            box = _cut_box(block)
            chars = pages.chars_in(block.page, box)
            pdf_text = "".join(char for char, _font in chars)
            latex, problem = None, None
            for shrink in PICTURE_SIZES:
                try:
                    guess = tidy_latex(fix_accents(_quiet_call(model, pages.picture(block.page, box, shrink)), pdf_text))
                    guess = repair_with_pdf(guess, chars)
                except Exception as error:  # a bad crop should not stop the book
                    log.warning("pix2tex no pudo leer la fórmula de la página %s: %s", block.page, error)
                    continue
                if unreadable(guess, chars):
                    continue  # filler: try the next size, and keep nothing if none reads
                latex, problem = guess, check_against_pdf(guess, chars)
                if problem is None:
                    break
            if not latex:
                block.extra["latex_reader"] = PIX2TEX
                block.extra["latex_check"] = CHECK_UNREADABLE
                counts["unreadable"] += 1
            else:
                block.latex = latex
                block.extra["latex_reader"] = PIX2TEX
                counts["read"] += 1
                if problem:
                    block.extra["latex_check"] = problem
                    counts["review"] += 1
    finally:
        pages.close()
    return counts


# ---------------------------------------------------------------- PDF pages


def _box(block: Block) -> Optional[list[float]]:
    box = block.extra.get("bbox")
    return box if box and len(box) == 4 and box[2] > box[0] and box[3] > box[1] else None


def _cut_box(block: Block) -> list[float]:
    """The formula's box without the equation number at its right."""
    left, top, right, bottom = _box(block)
    number_left = block.extra.get("number_left")
    if number_left and left < number_left - 4 < right:
        right = number_left - 4
    return [left, top, right, bottom]


class _PdfPages:
    """Opens each page once and gives its text and pictures. Boxes are in points, top-left origin."""

    def __init__(self, pdf_path: Path) -> None:
        import pypdfium2 as pdfium

        self.pdf = pdfium.PdfDocument(str(pdf_path))
        self.page_no = None
        self.page = self.text = None
        self.pixels = None

    def _open(self, page_no: int) -> None:
        if page_no != self.page_no:
            self.page_no = page_no
            self.page = self.pdf[page_no - 1]
            self.text = self.page.get_textpage()
            self.pixels = None

    def text_in(self, page_no: int, box: list[float]) -> str:
        self._open(page_no)
        height = self.page.get_height()
        left, top, right, bottom = box
        return self.text.get_text_bounded(left, height - bottom, right, height - top) or ""

    def chars_in(self, page_no: int, box: list[float]) -> list[tuple[str, str]]:
        """Each character inside the box with the name of its font."""
        import ctypes

        import pypdfium2.raw as pdfium_c

        self._open(page_no)
        height = self.page.get_height()
        left, top, right, bottom = box
        low, high = height - bottom, height - top
        found = []
        buffer = ctypes.create_string_buffer(256)
        flags = ctypes.c_int()
        count = self.text.count_chars()
        index = -1
        while index + 1 < count:
            index += 1
            code = pdfium_c.FPDFText_GetUnicode(self.text.raw, index)
            if 0xD800 <= code < 0xDC00 and index + 1 < count:  # math letters like 𝑒 come as two halves
                low_half = pdfium_c.FPDFText_GetUnicode(self.text.raw, index + 1)
                code = 0x10000 + ((code - 0xD800) << 10) + (low_half - 0xDC00)
                first, index = index, index + 1
            else:
                first = index
            char = chr(code) if 0 < code < 0x110000 and not 0xD800 <= code < 0xE000 else ""
            if not char.strip():
                continue
            char_left, char_bottom, char_right, char_top = self.text.get_charbox(first)
            if char_left < left - 1 or char_right > right + 1 or char_bottom < low - 1 or char_top > high + 1:
                continue
            pdfium_c.FPDFText_GetFontInfo(self.text.raw, first, buffer, len(buffer), ctypes.byref(flags))
            found.append((char, buffer.value.decode("utf-8", "replace").split("+")[-1]))
        return found

    def number_right_of(self, page_no: int, box: list[float]) -> Optional[tuple[str, float]]:
        """The "(N.M)" printed on the formula's lines, to its right or inside its box."""
        self._open(page_no)
        height, width = self.page.get_height(), self.page.get_width()
        left, top, right, bottom = box
        best = None
        for index in range(self.text.count_rects()):
            rect_left, rect_bottom, rect_right, rect_top = self.text.get_rect(index)
            middle = height - (rect_bottom + rect_top) / 2
            if not (top - 2 <= middle <= bottom + 2) or rect_right < left or rect_left > width:
                continue
            number = equation_number_in(self.text.get_text_bounded(rect_left, rect_bottom, rect_right, rect_top))
            if number and (best is None or rect_left > best[1]):
                best = (number, rect_left)
        return best

    def picture(self, page_no: int, box: list[float], shrink: float = 1.0):
        import numpy as np
        from PIL import Image

        self._open(page_no)
        if self.pixels is None:
            self.pixels = np.array(self.page.render(scale=RENDER_SCALE, grayscale=True).to_pil().convert("L"))
        left, top, right, bottom = (int(round(value * RENDER_SCALE)) for value in box)
        crop = self.pixels[max(top, 0):bottom, max(left, 0):right]
        crop = np.where(crop > PAPER, 255, crop).astype("uint8")
        framed = np.full((crop.shape[0] + 2 * MARGIN, crop.shape[1] + 2 * MARGIN), 255, dtype="uint8")
        framed[MARGIN:MARGIN + crop.shape[0], MARGIN:MARGIN + crop.shape[1]] = crop
        image = Image.fromarray(framed)
        if shrink != 1.0:
            image = image.resize((max(1, int(image.width * shrink)), max(1, int(image.height * shrink))), Image.LANCZOS)
        return image.convert("RGB")

    def close(self) -> None:
        self.text = self.page = None
        self.pdf.close()
