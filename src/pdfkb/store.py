"""Write a converted book into the knowledge-base folder.

Layout::

    knowledge_base/
      library.json                 catalog of every book in the base
      books/<book_id>/
        metadata.json              title, author, source file, pages, engine...
        book.md                    whole book in Markdown with <!-- página N --> markers
        <Título>.md                index note with links to every chapter (Obsidian)
        chapters/01 <capítulo>/01.02 <sección>.md  one note per section (long ones in parts),
                                   with YAML properties and prev/next links
        chunks.jsonl               citable pieces (one JSON per line) for search/apps
        formulas.json              every formula with page, chapter, section
        formulas_revision.md       same formulas, easy to read and check by hand
        tablas_revision.md         every table with its page; tables that look badly read first
        tables/index.json          every table with page, chapter, section
        tables/t0001_p0012.csv     one CSV per table (opens in Excel)
        tablas.xlsx                all tables in one Excel file (one sheet each)
        images/<book_id>-fig0001-p0012.png   figures and charts, embedded in the chapters
        images/index.json          every figure with caption, page, chapter, section
        blocks.jsonl               raw blocks, useful to rebuild without re-converting
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .blocks import FIGURE, HEADING, TABLE, Block
from .notes import DEFAULT_MAX_LINES, write_notes
from .render import blocks_to_markdown

LIBRARY_FILE = "library.json"


def slugify(value: str, max_length: int = 60) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalized).strip("-").lower()
    return slug[:max_length].strip("-") or "documento"


WINDOWS_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f#^\[\]]')


def safe_filename(value: str, max_length: int = 80) -> str:
    """Readable file name that works on Windows and in Obsidian (accents kept)."""
    name = WINDOWS_FORBIDDEN.sub(" ", value)
    name = re.sub(r"\s+", " ", name).strip(" .")
    return name[:max_length].rstrip(" .") or "documento"


def yaml_value(value) -> str:
    if isinstance(value, list):
        return "[" + ", ".join(yaml_value(item) for item in value) + "]"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return json.dumps(str(value), ensure_ascii=False)  # JSON strings are valid YAML


def frontmatter(fields: dict) -> str:
    """YAML block that Obsidian shows as note properties. Empty values are left out."""
    lines = ["---"]
    for key, value in fields.items():
        if value not in (None, "", []):
            lines.append(f"{key}: {yaml_value(value)}")
    lines.append("---")
    return "\n".join(lines) + "\n\n"


def note_fields(metadata: dict, **extra) -> dict:
    fields = {
        "title": extra.pop("title", metadata["title"]),
        "book": metadata["title"],
        "book_id": metadata["book_id"],
        "author": metadata.get("author"),
        "edition": metadata.get("edition"),
        "year": metadata.get("year"),
    }
    fields.update(extra)
    fields["source_file"] = metadata.get("source_file")
    fields["tags"] = ["pdfkb", metadata["book_id"]]
    return fields


def page_span(blocks: list[Block], page_offset: int) -> dict:
    pages = [block.page for block in blocks if block.page]
    if not pages:
        return {}
    span = {"pdf_page_start": min(pages), "pdf_page_end": max(pages)}
    if page_offset:
        span["printed_page_start"] = max(min(pages) - page_offset, 1)
        span["printed_page_end"] = max(max(pages) - page_offset, 1)
    return span


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for piece in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(piece)
    return digest.hexdigest()


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def split_by_chapter(blocks: list[Block]) -> list[tuple[str, list[Block]]]:
    """Group blocks under each level-1 heading. Text before the first chapter goes to 'inicio'."""
    groups: list[tuple[str, list[Block]]] = [("inicio", [])]
    for block in blocks:
        if block.kind == HEADING and block.level == 1:
            groups.append((block.text, []))
        groups[-1][1].append(block)
    return [(title, group) for title, group in groups if group]


def write_tables(book_dir: Path, blocks: list[Block], table_records: list[dict]) -> None:
    tables_dir = book_dir / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    rows_by_id = {block.extra["table_id"]: block.table_rows or [] for block in blocks if block.kind == TABLE}
    for record in table_records:
        # utf-8-sig so Excel shows accents and Greek letters correctly.
        with (book_dir / record["csv_file"]).open("w", encoding="utf-8-sig", newline="") as handle:
            csv.writer(handle).writerows(rows_by_id.get(record["id"], []))
    write_json(tables_dir / "index.json", table_records)
    write_tables_xlsx(book_dir / "tablas.xlsx", rows_by_id, table_records)


def write_tables_xlsx(path: Path, rows_by_id: dict, table_records: list[dict]) -> None:
    """One sheet per table plus an index sheet. Skipped if openpyxl is missing."""
    if not table_records:
        return
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Border, Font, PatternFill, Side
    except ImportError:
        return
    thin = Side(style="thin", color="999999")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    header_fill = PatternFill("solid", fgColor="E7E6E6")
    workbook = Workbook()
    index_sheet = workbook.active
    index_sheet.title = "Indice"
    index_sheet.append(["Tabla", "Página PDF", "Página impresa", "Capítulo", "Sección", "Título", "Estado", "Aviso"])
    for record in table_records:
        index_sheet.append(
            [
                record["id"], record["page"], record.get("printed_page"), record["chapter"], record["section"],
                record["caption"], record["review_status"], " ".join(record.get("review_notes") or []),
            ]
        )
        sheet = workbook.create_sheet(record["id"])
        sheet.append([f"Fuente: página {record['page']} — {record['chapter'] or ''} / {record['section'] or ''}"])
        sheet.append([])
        for row in rows_by_id.get(record["id"], []):
            sheet.append(list(row))
        for row_index, row in enumerate(sheet.iter_rows(min_row=3), start=3):
            for cell in row:
                cell.border = border
                if row_index == 3:
                    cell.font = Font(bold=True)
                    cell.fill = header_fill
    for row in index_sheet.iter_rows():
        for cell in row:
            cell.border = border
    for cell in index_sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill
    workbook.save(path)


def page_label(record: dict) -> str:
    """"p. 57 del PDF (impresa 36)" so the page can be found on screen and on paper."""
    label = f"p. {record['page']} del PDF"
    if record.get("printed_page"):
        label += f" (impresa {record['printed_page']})"
    return label


def greek_legend(letters: dict) -> str:
    return ", ".join(f"{latin} es {greek}" for latin, greek in sorted(letters.items()))


def write_formula_review(path: Path, formula_records: list[dict], book_title: str) -> None:
    lines = [
        f"# Fórmulas para revisar: {book_title}",
        "",
        "Compara cada fórmula con la página del PDF antes de usarla en un cálculo.",
        "Cuando la revises, cambia `review_status` a `revisada` en formulas.json.",
        "",
    ]
    if any(record.get("greek_letters") for record in formula_records):
        lines += [
            "**Ojo con las letras griegas.** Este PDF guarda algunas letras griegas como letras latinas,",
            "así que en el texto sin LaTeX ρ sale como r, η como h, γ como g, etc. En cada fórmula afectada",
            "dice qué letras son. Para tenerlas bien, convierte esas páginas con «Pasar fórmulas a LaTeX».",
            "",
        ]
    checked = [record for record in formula_records if record.get("latex_reader") == "pix2tex"]
    if checked:
        doubtful = sum(1 for record in checked if record.get("latex_check"))
        lines += [
            f"{len(checked)} fórmulas pasaron a LaTeX con pix2tex y se compararon con las letras del PDF. "
            f"{doubtful} no coinciden y dicen «Revisar»; las demás coinciden, pero igual conviene mirarlas.",
            "",
        ]
    low = sum(1 for record in formula_records if record.get("priority") == "baja")
    if low:
        lines += [f"{low} de {len(formula_records)} parecen texto o un resultado suelto, no ecuaciones; están marcadas como prioridad baja.", ""]
    for record in formula_records:
        where = " / ".join(part for part in [record.get("chapter"), record.get("section")] if part)
        title = f"## {record['id']}"
        if record.get("equation_number"):
            title += f" · ecuación ({record['equation_number']})"
        title += f" · {page_label(record)}"
        if record.get("latex_check"):
            title += " · revisar"
        if record.get("priority") == "baja":
            title += " · prioridad baja"
        lines.append(title)
        if where:
            lines.append(f"*{where}*")
        lines.append("")
        if record.get("priority") == "baja" and record.get("priority_reason"):
            lines += [f"Prioridad baja: {record['priority_reason']}.", ""]
        if record.get("latex_check"):
            lines += [f"Revisar: {record['latex_check']}.", ""]
        if record.get("greek_letters"):
            lines += [f"Letras griegas en esta página: {greek_legend(record['greek_letters'])}.", ""]
        if record.get("context_before"):
            lines.append(f"> …{record['context_before'][-200:]}")
            lines.append("")
        if record.get("latex"):
            lines += ["$$", record["latex"], "$$", "", "```latex", record["latex"], "```"]
            if record.get("latex_check") and (record.get("raw_text") or "").strip():
                lines += ["", "Texto tal cual del PDF (trae bien letras y números, no los signos):", "", "```", record["raw_text"].strip(), "```"]
        else:
            lines += ["Sin LaTeX (texto tal cual salió del PDF):", "", "```", record.get("raw_text") or "", "```"]
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def write_table_review(path: Path, table_records: list[dict], book_title: str) -> None:
    """Every table with its page, and first the ones that look badly read."""
    flagged = [record for record in table_records if record.get("review_notes")]
    lines = [
        f"# Tablas para revisar: {book_title}",
        "",
        f"{len(table_records)} tablas. {len(flagged)} tienen un aviso y conviene compararlas con el PDF primero.",
        "Cada tabla está también en `tablas.xlsx` y en la carpeta `tables/` como .csv.",
        "",
    ]
    for heading, records in (("Con aviso", flagged), ("Sin aviso", [r for r in table_records if not r.get("review_notes")])):
        if not records:
            continue
        lines += [f"## {heading}", ""]
        for record in records:
            caption = f": {record['caption']}" if record.get("caption") else ""
            lines.append(f"### {record['id']} · {page_label(record)}{caption}")
            where = " / ".join(part for part in [record.get("chapter"), record.get("section")] if part)
            if where:
                lines.append(f"*{where}*")
            lines.append(f"{record['rows']} filas x {record['columns']} columnas · `{record['csv_file']}`")
            for note in record.get("review_notes") or []:
                lines.append(f"- {note}")
            for note in record.get("fixed_notes") or []:
                lines.append(f"- Arreglado: {note}")
            lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def write_book_index(book_dir: Path, metadata: dict, notes: list) -> None:
    """Index note with [[links]] to every chapter and section, for Obsidian."""
    from .notes import link

    book_id = metadata["book_id"]
    lines = [frontmatter(note_fields(metadata, pages=metadata.get("pages"))) + f"# {metadata['title']}", ""]
    if metadata.get("author"):
        lines += [f"**Autor:** {metadata['author']}", ""]
    lines += ["## Contenido", ""]
    for note in notes:
        span = page_span(note.blocks, 0)
        pages = f" (pp. PDF {span['pdf_page_start']}-{span['pdf_page_end']})" if span else ""
        if note.section is None:
            if note.part == 1:
                lines.append(f"- {link(book_id, note, note.title)}")
        else:
            lines.append(f"    - {link(book_id, note)}{pages}")
    lines += ["", "## Para revisar", "", f"- [[{book_id}/formulas_revision|Fórmulas]]", f"- [[{book_id}/tablas_revision|Tablas]] (también en `tablas.xlsx`)", ""]
    (book_dir / f"{safe_filename(metadata['title'])}.md").write_text("\n".join(lines), encoding="utf-8")


def save_figure_images(book_dir: Path, blocks: list[Block], book_id: str) -> int:
    """Write each figure picture to images/ and remember its file name on the block."""
    images_dir = book_dir / "images"
    saved = 0
    for block in blocks:
        if block.kind != FIGURE or block.image is None:
            continue
        images_dir.mkdir(exist_ok=True)
        name = f"{book_id}-{block.extra.get('figure_id', 'fig')}-p{block.page:04d}.png"
        try:
            image = block.image
            if image.mode not in ("RGB", "RGBA", "L"):
                image = image.convert("RGB")
            image.save(images_dir / name)
        except Exception:  # a broken picture must not stop the book
            continue
        block.extra["image_file"] = name
        block.image = None
        saved += 1
    return saved


def update_library(kb_dir: Path, metadata: dict) -> None:
    library_path = kb_dir / LIBRARY_FILE
    library = {"books": []}
    if library_path.exists():
        library = json.loads(library_path.read_text(encoding="utf-8"))
    books = [book for book in library.get("books", []) if book.get("book_id") != metadata["book_id"]]
    books.append(
        {
            key: metadata.get(key)
            for key in ("book_id", "title", "author", "year", "source_file", "pages", "engine", "converted_at", "counts")
        }
    )
    library["books"] = sorted(books, key=lambda book: book["book_id"])
    write_json(library_path, library)


def save_book(
    kb_dir: Path,
    metadata: dict,
    blocks: list[Block],
    chunks: list[dict],
    formulas: list[dict],
    tables: list[dict],
    page_offset: int = 0,
    overwrite: bool = True,
    keep_images: bool = False,
    max_note_lines: int = DEFAULT_MAX_LINES,
) -> Path:
    book_dir = kb_dir / "books" / metadata["book_id"]
    kept_images = kb_dir / f".images-{metadata['book_id']}.tmp"
    if book_dir.exists():
        if not overwrite:
            raise FileExistsError(f"Ya existe {book_dir}. Usa --overwrite para reemplazarlo.")
        if keep_images and (book_dir / "images").exists():
            if kept_images.exists():
                shutil.rmtree(kept_images)
            shutil.move(str(book_dir / "images"), str(kept_images))
        shutil.rmtree(book_dir)
    book_dir.mkdir(parents=True)
    if kept_images.exists():
        shutil.move(str(kept_images), str(book_dir / "images"))
    save_figure_images(book_dir, blocks, metadata["book_id"])
    from .extract import extract_figure_records

    figures = extract_figure_records(blocks, metadata["book_id"], page_offset)

    metadata = dict(metadata)
    metadata["counts"] = {
        "blocks": len(blocks),
        "chunks": len(chunks),
        "formulas": len(formulas),
        "formulas_with_latex": sum(1 for formula in formulas if formula["has_latex"]),
        "tables": len(tables),
        "figures": len(figures),
        "figure_images": sum(1 for figure in figures if figure["image_file"]),
    }
    metadata.setdefault("converted_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))

    write_json(book_dir / "metadata.json", metadata)
    book_heading = f"# {metadata['title']}\n\n"
    (book_dir / "book.md").write_text(
        frontmatter(note_fields(metadata, **page_span(blocks, page_offset)))
        + book_heading
        + blocks_to_markdown(blocks, page_offset=page_offset),
        encoding="utf-8",
    )
    notes = write_notes(book_dir, metadata, blocks, page_offset, max_note_lines)
    write_book_index(book_dir, metadata, notes)

    write_jsonl(book_dir / "chunks.jsonl", chunks)
    write_json(book_dir / "formulas.json", formulas)
    write_formula_review(book_dir / "formulas_revision.md", formulas, metadata["title"])
    write_tables(book_dir, blocks, tables)
    write_table_review(book_dir / "tablas_revision.md", tables, metadata["title"])
    if figures:
        write_json(book_dir / "images" / "index.json", figures)
    write_jsonl(book_dir / "blocks.jsonl", [block.to_dict() for block in blocks])
    update_library(kb_dir, metadata)
    return book_dir


def load_blocks(book_dir: Path) -> list[Block]:
    blocks = []
    with (book_dir / "blocks.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                blocks.append(Block(**json.loads(line)))
    return blocks


def read_metadata(book_dir: Path) -> Optional[dict]:
    path = book_dir / "metadata.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
