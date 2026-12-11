"""Write a converted book into the knowledge-base folder.

Layout::

    knowledge_base/
      library.json                 catalog of every book in the base
      books/<book_id>/
        metadata.json              title, author, source file, pages, engine...
        book.md                    whole book in Markdown with <!-- página N --> markers
        <Título>.md                index note with links to every chapter (Obsidian)
        chapters/01 <capítulo>.md  one Markdown file per chapter, with YAML properties
        chunks.jsonl               citable pieces (one JSON per line) for search/apps
        formulas.json              every formula with page, chapter, section
        formulas_revision.md       same formulas, easy to read and check by hand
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
    index_sheet.append(["Tabla", "Página PDF", "Capítulo", "Sección", "Título", "Estado"])
    for record in table_records:
        index_sheet.append(
            [record["id"], record["page"], record["chapter"], record["section"], record["caption"], record["review_status"]]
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


def write_formula_review(path: Path, formula_records: list[dict], book_title: str) -> None:
    lines = [
        f"# Fórmulas para revisar: {book_title}",
        "",
        "Compara cada fórmula con la página del PDF antes de usarla en un cálculo.",
        "Cuando la revises, cambia `review_status` a `revisada` en formulas.json.",
        "",
    ]
    for record in formula_records:
        where = " / ".join(part for part in [record.get("chapter"), record.get("section")] if part)
        page = f"p. {record['page']}"
        if record.get("printed_page"):
            page += f" (impresa {record['printed_page']})"
        lines.append(f"## {record['id']} · {page}")
        if where:
            lines.append(f"*{where}*")
        lines.append("")
        if record.get("context_before"):
            lines.append(f"> …{record['context_before'][-200:]}")
            lines.append("")
        if record.get("latex"):
            lines += ["$$", record["latex"], "$$", "", "```latex", record["latex"], "```"]
        else:
            lines += ["Sin LaTeX (texto tal cual salió del PDF):", "", "```", record.get("raw_text") or "", "```"]
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def write_book_index(book_dir: Path, metadata: dict, chapter_links: list[tuple[str, dict]]) -> None:
    """Index note with [[links]] to every chapter, for Obsidian."""
    lines = [frontmatter(note_fields(metadata, pages=metadata.get("pages"))) + f"# {metadata['title']}", ""]
    if metadata.get("author"):
        lines += [f"**Autor:** {metadata['author']}", ""]
    lines += ["## Capítulos", ""]
    for name, fields in chapter_links:
        pages = ""
        if fields.get("pdf_page_start"):
            pages = f" (pp. PDF {fields['pdf_page_start']}-{fields['pdf_page_end']})"
        lines.append(f"- [[chapters/{name}|{fields['title']}]]{pages}")
    lines += ["", "## Para revisar", "", "- [[formulas_revision|Fórmulas]]", "- Tablas: `tablas.xlsx` y carpeta `tables/`", ""]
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
    chapters_dir = book_dir / "chapters"
    chapters_dir.mkdir()
    chapter_links = []
    chapter_number = 0
    for title, group in split_by_chapter(blocks):
        if title == "inicio":
            index, label = 0, "Inicio"
        else:
            chapter_number += 1
            index, label = chapter_number, title
        name = safe_filename(f"{index:02d} {label}")
        fields = note_fields(metadata, title=label, chapter=label, chapter_index=index, **page_span(group, page_offset))
        (chapters_dir / f"{name}.md").write_text(
            frontmatter(fields) + blocks_to_markdown(group, page_offset=page_offset), encoding="utf-8"
        )
        chapter_links.append((name, fields))
    write_book_index(book_dir, metadata, chapter_links)

    write_jsonl(book_dir / "chunks.jsonl", chunks)
    write_json(book_dir / "formulas.json", formulas)
    write_formula_review(book_dir / "formulas_revision.md", formulas, metadata["title"])
    write_tables(book_dir, blocks, tables)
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
