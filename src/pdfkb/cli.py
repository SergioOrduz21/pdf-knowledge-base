"""Command line: pdfkb inspect | convert | rebuild | search | list."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from . import __version__
from .chunker import DEFAULT_MAX_CHARS
from .notes import DEFAULT_MAX_LINES, MIN_MAX_LINES

DEFAULT_KB = "knowledge_base"


def parse_page_range(value: str) -> tuple[int, int]:
    try:
        if "-" in value:
            first, last = (int(part) for part in value.split("-", 1))
        else:
            first = last = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Usa el formato 10-45 (páginas del PDF, desde 1)") from error
    if first < 1 or last < first:
        raise argparse.ArgumentTypeError("El rango debe empezar en 1 o más y terminar después de empezar")
    return first, last


def print_progress(message: str) -> None:
    print(message, flush=True)


def command_inspect(args) -> int:
    from .inspect_pdf import inspect_pdf

    report = inspect_pdf(Path(args.pdf))
    print(report.summary())
    print("Recomendación: " + ("motor docling con OCR (se activa solo)" if report.needs_ocr else "motor docling, sin OCR"))
    return 0


def command_convert(args) -> int:
    from .pipeline import BookInfo, ConvertOptions, convert_pdf

    pdf_path = Path(args.pdf)
    if not pdf_path.exists():
        print(f"No encuentro el archivo: {pdf_path}", file=sys.stderr)
        return 1
    book = BookInfo(
        title=args.title or pdf_path.stem,
        book_id=args.book_id,
        author=args.author,
        year=args.year,
        edition=args.edition,
    )
    options = ConvertOptions(
        engine=args.engine,
        ocr=args.ocr,
        with_latex=not args.no_latex,
        page_range=args.pages,
        page_offset=args.page_offset,
        max_chunk_chars=args.chunk_chars,
        max_note_lines=args.max_lines,
        batch_size=args.batch_size,
        threads=args.threads,
        overwrite=True,
    )
    convert_pdf(pdf_path, Path(args.kb), book, options, on_progress=print_progress)
    return 0


def command_rebuild(args) -> int:
    from .pipeline import rebuild_book

    book_dir = Path(args.kb) / "books" / args.book_id
    rebuild_book(book_dir, args.chunk_chars, args.page_offset, args.max_lines)
    print(f"Reconstruido: {book_dir}")
    return 0


def command_search(args) -> int:
    from .search import format_citation, load_chunks, search_chunks

    chunks = load_chunks(Path(args.kb), args.book)
    if not chunks:
        print("La base está vacía. Primero convierte un PDF con:  pdfkb convert archivo.pdf")
        return 1
    results = search_chunks(chunks, args.query, args.limit)
    if args.json:
        print(json.dumps([{"score": round(score, 3), **chunk} for score, chunk in results], ensure_ascii=False, indent=2))
        return 0
    if not results:
        print("Sin resultados. Prueba con otras palabras (en el idioma del libro).")
        return 0
    for position, (score, chunk) in enumerate(results, start=1):
        print(f"\n[{position}] {format_citation(chunk)}   (puntaje {score:.2f})")
        text = chunk["text"]
        print(text if len(text) <= args.chars else text[: args.chars] + " …")
    return 0


def command_list(args) -> int:
    library_path = Path(args.kb) / "library.json"
    if not library_path.exists():
        print("La base está vacía.")
        return 0
    library = json.loads(library_path.read_text(encoding="utf-8"))
    for book in library.get("books", []):
        counts = book.get("counts") or {}
        print(
            f"- {book['book_id']}: {book['title']} ({book.get('pages')} págs, motor {book.get('engine')}) "
            f"· {counts.get('chunks', 0)} fragmentos, {counts.get('formulas', 0)} fórmulas, {counts.get('tables', 0)} tablas"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pdfkb",
        description="Convierte libros y papers en PDF en una base de consulta con citas (libro, capítulo, página).",
    )
    parser.add_argument("--version", action="version", version=f"pdfkb {__version__}")
    parser.add_argument("--kb", default=DEFAULT_KB, help=f"carpeta de la base (por defecto: {DEFAULT_KB})")
    parser.add_argument("-v", "--verbose", action="store_true", help="muestra mensajes internos de los motores")
    commands = parser.add_subparsers(dest="command", required=True)

    inspect_cmd = commands.add_parser("inspect", help="revisa si el PDF tiene texto o es escaneado")
    inspect_cmd.add_argument("pdf")
    inspect_cmd.set_defaults(handler=command_inspect)

    convert_cmd = commands.add_parser("convert", help="convierte un PDF y lo agrega a la base")
    convert_cmd.add_argument("pdf", help="ruta del PDF")
    convert_cmd.add_argument("--title", help="título del libro (por defecto, el nombre del archivo)")
    convert_cmd.add_argument("--book-id", help="identificador corto, p. ej. das-cimentaciones-7ed")
    convert_cmd.add_argument("--author")
    convert_cmd.add_argument("--year")
    convert_cmd.add_argument("--edition")
    convert_cmd.add_argument("--engine", choices=["docling", "marker", "basic"], default="docling")
    convert_cmd.add_argument("--ocr", choices=["auto", "on", "off"], default="auto", help="auto detecta si hace falta")
    convert_cmd.add_argument("--no-latex", action="store_true", help="no convierte fórmulas a LaTeX (mucho más rápido)")
    convert_cmd.add_argument("--pages", type=parse_page_range, help="solo estas páginas del PDF, p. ej. 120-160")
    convert_cmd.add_argument(
        "--page-offset", type=int, default=0, help="páginas del PDF antes de la página impresa 1 (para citar bien)"
    )
    convert_cmd.add_argument("--chunk-chars", type=int, default=DEFAULT_MAX_CHARS, help="tamaño máximo de cada fragmento")
    convert_cmd.add_argument(
        "--max-lines",
        type=int,
        default=DEFAULT_MAX_LINES,
        help=f"máximo de líneas por nota .md; una sección más larga se parte en partes (por defecto {DEFAULT_MAX_LINES}, mínimo {MIN_MAX_LINES})",
    )
    convert_cmd.add_argument("--batch-size", type=int, default=40, help="páginas por tanda (baja si te falta RAM)")
    convert_cmd.add_argument("--threads", type=int, default=4, help="hilos de CPU para los modelos")
    convert_cmd.set_defaults(handler=command_convert)

    rebuild_cmd = commands.add_parser("rebuild", help="rehace fragmentos/fórmulas/tablas sin volver a convertir")
    rebuild_cmd.add_argument("book_id")
    rebuild_cmd.add_argument("--chunk-chars", type=int, default=DEFAULT_MAX_CHARS)
    rebuild_cmd.add_argument("--page-offset", type=int, default=None)
    rebuild_cmd.add_argument("--max-lines", type=int, default=None, help="máximo de líneas por nota .md (si no lo pones, usa el de la conversión)")
    rebuild_cmd.set_defaults(handler=command_rebuild)

    search_cmd = commands.add_parser("search", help="busca en todos los libros de la base")
    search_cmd.add_argument("query")
    search_cmd.add_argument("--book", action="append", help="limita a este book_id (se puede repetir)")
    search_cmd.add_argument("--limit", type=int, default=5)
    search_cmd.add_argument("--chars", type=int, default=700, help="cuánto texto mostrar de cada resultado")
    search_cmd.add_argument("--json", action="store_true", help="salida en JSON para otras apps")
    search_cmd.set_defaults(handler=command_search)

    list_cmd = commands.add_parser("list", help="lista los libros de la base")
    list_cmd.set_defaults(handler=command_list)
    return parser


def main(argv=None) -> int:
    # Windows consoles default to cp1252; force UTF-8 so accents and Greek letters print.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, format="%(levelname)s %(message)s")
    try:
        return args.handler(args)
    except (RuntimeError, FileNotFoundError, FileExistsError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
