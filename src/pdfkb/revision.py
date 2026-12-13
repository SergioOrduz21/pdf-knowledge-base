"""Check a converted book against its source PDF and compare with the previous run.

Each run leaves a list of problems, by kind (table, number, word, formula, chapter)
and page, in docs/pruebas/. Comparing with the list of the run before shows which
problems are new, which are still there and which were fixed.

    python -m pdfkb.revision LIBRO_CONVERTIDO PDF [PDF ...] --nombre 2026-12-12-braja-0.2.1
        [--anterior docs/pruebas/ANTERIOR.json] [--salida docs/pruebas]

PDF can be the whole book or its parts in order (the pages are counted across them).
Only short pieces of the book (a word, a number, a cell) go into the report.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from .glyphs import read_page_glyphs, text_by_position

KINDS = {
    "numero": "Números que no están en la página",
    "palabra": "Palabras que no están en la página",
    "tabla": "Tablas con aviso",
    "formula": "Fórmulas para revisar",
    "capitulo": "Capítulos y secciones",
}
# A paragraph can run on past a page or two of figures, so it is looked for in its page and the next 3.
TEXT_WINDOW = 4
SNIPPET = 40  # characters of the book kept in the report for each problem
NUMBER = re.compile(r"\d+(?:[.,]\d+)+|\d{2,}")
WORD = re.compile(r"[^\W\d_]{4,}")


@dataclass(frozen=True)
class Problem:
    kind: str
    page: int
    key: str  # the same problem keeps the same key from one run to the next
    detail: str


def _squeeze(text: str) -> str:
    """Letters and digits only, so line breaks, hyphens and spaces don't matter."""
    text = unicodedata.normalize("NFKC", text)  # NFKC also opens ligatures like ﬂ and ﬁ
    return "".join(char for char in text if char.isalnum()).lower()


class Source:
    """The pages of the source PDF, read by the position of their letters."""

    def __init__(self, pdfs: list[Path]):
        import pypdfium2

        self.documents = [pypdfium2.PdfDocument(str(path)) for path in pdfs]
        self.cache: dict[int, str] = {}
        self.raw_cache: dict[int, str] = {}
        self.heads_cache: dict[int, set[str]] = {}

    @property
    def pages(self) -> int:
        return sum(len(document) for document in self.documents)

    def _page(self, page: int):
        index = page - 1
        for document in self.documents:
            if index < len(document):
                return document[index]
            index -= len(document)
        return None

    def text(self, page: int) -> str:
        """The squeezed text of a page of the whole book (counted from 1), read by position.
        Numbers are checked against this one: the PDF draws some of them backwards."""
        if page not in self.cache:
            pdf_page = self._page(page)
            self.cache[page] = _squeeze(text_by_position(read_page_glyphs(pdf_page))) if pdf_page else ""
        return self.cache[page]

    def numbers(self, page: int) -> str:
        """Numbers are read by position, because the PDF draws some backwards. On a page
        turned sideways, like a long table, the position reading comes out letter by letter
        down the columns, so there they are also read in drawing order."""
        pdf_page = self._page(page)
        if pdf_page is not None and pdf_page.get_rotation():
            return self.words(page)
        return self.text(page)

    def words(self, page: int) -> str:
        """The text by position plus the text in drawing order. Words are checked against
        both, because labels turned sideways in figures only read well in drawing order."""
        if page not in self.raw_cache:
            pdf_page = self._page(page)
            raw = _squeeze(pdf_page.get_textpage().get_text_range()) if pdf_page else ""
            self.raw_cache[page] = self.text(page) + " " + raw
        return self.raw_cache[page]


    def heads(self, page: int) -> set[str]:
        """The first halves of the words the page splits at the end of a line with a hyphen.
        The second half can come much later in the text, after a figure caption."""
        if page not in self.heads_cache:
            pdf_page = self._page(page)
            raw = pdf_page.get_textpage().get_text_range() if pdf_page else ""
            found = re.findall(r"(\w+) ?(?:\ufffe|\u00ad|-\s*\r?\n)", raw)
            self.heads_cache[page] = {_squeeze(head) for head in found if len(head) >= 3}
        return self.heads_cache[page]


# Some PDFs draw the ligatures fi, fl and ff as a picture with no letter behind it, so
# the page reads "uencia" where the book prints "fluencia".
LIGATURES = re.compile("ffi|ffl|ff|fi|fl")


# Greek letters the PDF draws as a picture or under a control code, so its text has nothing there.
GREEK_LETTER = re.compile("[\u0370-\u03ff]")


def _found(squeezed: str, reference: str, heads: set[str]) -> bool:
    if squeezed in reference or LIGATURES.sub("", squeezed) in reference:
        return True
    without_greek = GREEK_LETTER.sub("", squeezed)
    if without_greek != squeezed and len(without_greek) >= 2 and without_greek in reference:
        return True  # "esΔs" where the page text reads "ess"
    # A word cut with a hyphen at the end of a line: its first half on the page, its end later.
    return any(
        squeezed.startswith(head) and (squeezed[len(head):] in reference or LIGATURES.sub("", squeezed[len(head):]) in reference)
        for head in heads
    )


def _missing(pieces, reference: str, pattern: re.Pattern, heads: set[str] = frozenset()) -> list[str]:
    out = []
    for piece in pieces:
        for match in pattern.findall(piece):
            squeezed = _squeeze(match)
            if squeezed and not _found(squeezed, reference, heads):
                out.append(match)
    return out


def _cut(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= SNIPPET else text[: SNIPPET - 1] + "…"


def check_book(book_dir: Path, source: Source) -> list[Problem]:
    problems: list[Problem] = []
    seen: set[tuple[str, int, str]] = set()

    def add(kind: str, page: int, key: str, detail: str) -> None:
        if (kind, page, key) not in seen:
            seen.add((kind, page, key))
            problems.append(Problem(kind, page, key, detail))

    # Text of the notes, block by block.
    for line in (book_dir / "blocks.jsonl").read_text(encoding="utf-8").splitlines():
        block = json.loads(line)
        if block.get("kind") not in ("text", "heading", "list_item", "caption") or not block.get("page"):
            continue
        # A paragraph can run on over the next pages, past a figure or a table.
        page = block["page"]
        window = range(page, min(page + TEXT_WINDOW, source.pages + 1))
        for number in _missing([block["text"]], "".join(source.numbers(n) for n in window), NUMBER):
            add("numero", page, number, f"«{_cut(number)}» en el texto")
        heads = set().union(*(source.heads(n) for n in window))
        for word in _missing([block["text"]], "".join(source.words(n) for n in window), WORD, heads):
            add("palabra", page, word, f"«{_cut(word)}» en el texto")

    # Tables: every cell against its page, and the tables the program flagged.
    index = json.loads((book_dir / "tables" / "index.json").read_text(encoding="utf-8"))
    tables = index if isinstance(index, list) else index.get("tables", [])
    on_page: Counter = Counter()
    for table in tables:
        page = table["page"]
        on_page[page] += 1
        name = f"tabla {on_page[page]} de la página"
        window = range(page, min(page + 2, source.pages + 1))
        with open(book_dir / table["csv_file"], encoding="utf-8-sig", newline="") as handle:
            cells = [cell for row in csv.reader(handle) for cell in row if cell.strip()]
        for number in _missing(cells, "".join(source.numbers(n) for n in window), NUMBER):
            add("numero", page, f"{name}: {number}", f"«{_cut(number)}» en la {name}")
        heads = set().union(*(source.heads(n) for n in window))
        for word in _missing(cells, "".join(source.words(n) for n in window), WORD, heads):
            add("palabra", page, f"{name}: {word}", f"«{_cut(word)}» en la {name}")
        if table.get("review_status") == "revisar":
            notes = "; ".join(note.split(";")[0].rstrip(".") for note in table.get("review_notes", []))
            add("tabla", page, name, f"{table['id']}: {_cut(notes) if len(notes) <= SNIPPET else notes}")

    # Formulas whose LaTeX did not match the page, or could not be read.
    formulas = json.loads((book_dir / "formulas.json").read_text(encoding="utf-8"))
    for formula in formulas:
        if not formula.get("latex_check"):
            continue
        number = formula.get("equation_number")
        key = f"ecuación {number}" if number else f"sin número: {_cut(formula.get('raw_text') or '')}"
        reason = formula["latex_check"].split(":")[0]
        add("formula", formula.get("page") or 0, key, f"{key}: {reason}")

    # Chapters and sections: chapter numbers without gaps, each "N.M" section inside chapter N,
    # and no section missing between the first and the last of a chapter.
    for folder in sorted((book_dir / "chapters").iterdir()):
        name = re.sub(r"^\d+ ", "", folder.name)
        if folder.is_dir() and name != "Inicio" and not name.startswith("Capítulo "):
            # "1. Tamaño de grano" made a chapter of its own and took the next sections with it
            add("capitulo", 0, f"capítulo de más: {name}", f"«{_cut(name)}» salió como capítulo")
    chapters: dict[int, list[tuple[int, int]]] = {}
    for folder, number in _chapter_folders(book_dir):
        chapters[number] = []
        for note in sorted(folder.glob("*.md")):
            section = re.match(r"\d+\.\d+ (\d{1,2})\.(\d{1,3}) ", note.name)
            if section:
                chapters[number].append((int(section.group(1)), int(section.group(2))))
    # A run of a page range starts at its first chapter, not at chapter 1.
    for missing in sorted(set(range(min(chapters, default=1), max(chapters, default=0) + 1)) - set(chapters)):
        add("capitulo", 0, f"capítulo {missing}", f"no salió el capítulo {missing}")
    for number, sections in chapters.items():
        own = sorted({section for chapter, section in sections if chapter == number})
        for chapter, section in sections:
            if chapter != number:
                add("capitulo", 0, f"sección {chapter}.{section} en capítulo {number}", f"la sección {chapter}.{section} quedó dentro del capítulo {number}")
        for missing in sorted(set(range(1, own[-1] + 1)) - set(own)) if own else []:
            add("capitulo", 0, f"sección {number}.{missing}", f"no salió la sección {number}.{missing} como título")
    return problems


def _chapter_folders(book_dir: Path) -> list[tuple[Path, int]]:
    found = []
    for folder in sorted((book_dir / "chapters").iterdir()):
        match = re.match(r"\d+ Capítulo (\d+)", folder.name)
        if match:
            found.append((folder, int(match.group(1))))
    return found


def _chapter_of(problem: Problem) -> int | None:
    """The chapter a chapter or section problem is about: "sección 5.2" -> 5, "... en capítulo 7" -> 7."""
    match = re.search(r"capítulo (\d+)$", problem.key) or re.match(r"sección (\d+)\.", problem.key)
    return int(match.group(1)) if match else None


def compare(
    now: list[Problem], before: list[Problem] | None, pages: range, chapters: set[int] | None = None
) -> dict[str, list[Problem]]:
    """New, still there and fixed, counting as fixed only problems on pages this run covered.
    Chapter and section problems have no page; they count as fixed only for chapters this run has."""
    if before is None:
        return {"nuevo": now, "sigue": [], "arreglado": []}
    old = {(p.kind, p.page, p.key): p for p in before}
    new = {(p.kind, p.page, p.key): p for p in now}

    def covered(problem: Problem) -> bool:
        if problem.page:
            return problem.page in pages
        return chapters is None or _chapter_of(problem) in chapters

    return {
        "nuevo": [p for k, p in new.items() if k not in old],
        "sigue": [p for k, p in new.items() if k in old],
        "arreglado": [p for k, p in old.items() if k not in new and covered(p)],
    }


def write_report(out_dir: Path, name: str, book_dir: Path, pages: range, now: list[Problem], groups: dict, previous: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = json.loads((book_dir / "metadata.json").read_text(encoding="utf-8"))
    (out_dir / f"{name}.json").write_text(
        json.dumps({"nombre": name, "paginas": [pages.start, pages.stop - 1], "problemas": [asdict(p) for p in now]}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    lines = [
        f"# Corrida {name}",
        "",
        f"Libro: {meta.get('title', book_dir.name)}. Páginas del PDF revisadas: {pages.start} a {pages.stop - 1}.",
        f"Comparada con: {previous or 'nada (es la primera)'}.",
        "",
        "| Tipo | Ahora | Nuevos | Siguen | Arreglados |",
        "|---|---|---|---|---|",
    ]
    for kind, label in KINDS.items():
        count = lambda group: sum(1 for p in groups[group] if p.kind == kind)  # noqa: E731
        lines.append(f"| {label} | {sum(1 for p in now if p.kind == kind)} | {count('nuevo')} | {count('sigue')} | {count('arreglado')} |")
    titles = {"nuevo": "Nuevos", "arreglado": "Arreglados", "sigue": "Siguen"}
    for group in ("nuevo", "arreglado", "sigue"):
        if not groups[group]:
            continue
        lines += ["", f"## {titles[group]}"]
        for kind, label in KINDS.items():
            items = sorted((p for p in groups[group] if p.kind == kind), key=lambda p: (p.page, p.key))
            if items:
                lines += ["", f"### {label} ({len(items)})", ""]
                lines += [f"- p. {p.page}: {p.detail}" if p.page else f"- {p.detail}" for p in items]
    path = out_dir / f"{name}.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Revisa un libro convertido contra su PDF y lo compara con la corrida anterior.")
    parser.add_argument("libro", type=Path, help="carpeta del libro convertido (la que tiene blocks.jsonl)")
    parser.add_argument("pdf", type=Path, nargs="+", help="el PDF original, entero o en partes en orden")
    parser.add_argument("--nombre", required=True, help="nombre de la corrida, p. ej. 2026-12-12-braja-0.2.1")
    parser.add_argument("--anterior", type=Path, help="el .json de la corrida anterior")
    parser.add_argument("--salida", type=Path, default=Path("docs/pruebas"))
    args = parser.parse_args(argv)

    source = Source(args.pdf)
    blocks = [json.loads(line) for line in (args.libro / "blocks.jsonl").read_text(encoding="utf-8").splitlines()]
    covered = [b["page"] for b in blocks if b.get("page")]
    pages = range(min(covered), max(covered) + 1) if covered else range(1, source.pages + 1)
    now = check_book(args.libro, source)
    before = None
    if args.anterior:
        before = [Problem(**p) for p in json.loads(args.anterior.read_text(encoding="utf-8"))["problemas"]]
    groups = compare(now, before, pages, {number for _folder, number in _chapter_folders(args.libro)})
    path = write_report(args.salida, args.nombre, args.libro, pages, now, groups, args.anterior.stem if args.anterior else "")
    print(f"{len(now)} problemas: {len(groups['nuevo'])} nuevos, {len(groups['sigue'])} siguen, {len(groups['arreglado'])} arreglados -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
