"""Command line: pdfkb inspect | engines | convert | rebuild | search | list.

Like the window, it only imports pdfkb.api.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from . import api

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
    summary = api.inspect_pdf_file(args.pdf)
    print(summary.details)
    print("Recomendación: " + ("motor docling con OCR (se activa solo)" if summary.scanned else "motor docling, sin OCR"))
    return 0


def command_engines(_args) -> int:
    for choice in api.list_engines():
        state = "instalado" if choice.available else f"no instalado ({choice.install_hint})"
        print(f"- {choice.key}: {choice.label} · {state}\n    {choice.description}")
    return 0


def command_convert(args) -> int:
    first, last = args.pages or ("", "")
    request = api.ConversionRequest(
        pdf_path=args.pdf,
        kb_dir=args.kb,
        title=args.title or "",
        author=args.author or "",
        edition=args.edition or "",
        year=args.year or "",
        book_id=args.book_id or "",
        engine=args.engine,
        ocr=args.ocr,
        page_from=first,
        page_to=last,
        page_offset=args.page_offset,
        max_note_lines=args.max_lines,
        max_chunk_chars=args.chunk_chars,
        with_latex=args.latex and not args.no_latex,
        formula_reader=args.formula_reader,
        latex_numbered_only=not args.all_formulas,
        batch_size=args.batch_size,
        threads=args.threads,
    )
    result = api.convert(request, on_progress=print_progress)
    print(f"Notas: {result.notes} archivos .md en {result.book_dir / 'chapters'}")
    return 0


def command_rebuild(args) -> int:
    result = api.rebuild(args.book_id, args.kb, args.max_lines, args.page_offset, args.chunk_chars)
    print(f"Reconstruido: {result.book_dir} ({result.notes} notas)")
    return 0


def command_search(args) -> int:
    if not api.list_books(args.kb):
        print("La base está vacía. Primero convierte un PDF con:  pdfkb convert archivo.pdf")
        return 1
    hits = api.search(args.query, args.kb, args.book, args.limit)
    if args.json:
        print(json.dumps([{"score": hit.score, **hit.chunk} for hit in hits], ensure_ascii=False, indent=2))
        return 0
    if not hits:
        print("Sin resultados. Prueba con otras palabras (en el idioma del libro).")
        return 0
    for position, hit in enumerate(hits, start=1):
        print(f"\n[{position}] {hit.citation}   (puntaje {hit.score:.2f})")
        print(hit.text if len(hit.text) <= args.chars else hit.text[: args.chars] + " …")
    return 0


def command_list(args) -> int:
    books = api.list_books(args.kb)
    if not books:
        print("La base está vacía.")
        return 0
    for book in books:
        counts = book.counts
        print(
            f"- {book.book_id}: {book.title} ({book.pages} págs, motor {book.engine}) "
            f"· {counts.get('chunks', 0)} fragmentos, {counts.get('formulas', 0)} fórmulas, {counts.get('tables', 0)} tablas"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pdfkb",
        description="Convierte libros y papers en PDF en una base de consulta con citas (libro, capítulo, página).",
    )
    parser.add_argument("--version", action="version", version=f"pdfkb {api.__version__}")
    parser.add_argument("--kb", default=DEFAULT_KB, help=f"carpeta de la base (por defecto: {DEFAULT_KB})")
    parser.add_argument("-v", "--verbose", action="store_true", help="muestra mensajes internos de los motores")
    commands = parser.add_subparsers(dest="command", required=True)

    inspect_cmd = commands.add_parser("inspect", help="revisa si el PDF tiene texto o es escaneado")
    inspect_cmd.add_argument("pdf")
    inspect_cmd.set_defaults(handler=command_inspect)

    engines_cmd = commands.add_parser("engines", help="lista los motores de conversión y si están instalados")
    engines_cmd.set_defaults(handler=command_engines)

    convert_cmd = commands.add_parser("convert", help="convierte un PDF y lo agrega a la base")
    convert_cmd.add_argument("pdf", help="ruta del PDF")
    convert_cmd.add_argument("--title", help="título del libro (por defecto, el nombre del archivo)")
    convert_cmd.add_argument("--book-id", help="identificador corto, p. ej. das-cimentaciones-7ed")
    convert_cmd.add_argument("--author")
    convert_cmd.add_argument("--year")
    convert_cmd.add_argument("--edition")
    convert_cmd.add_argument(
        "--engine", choices=[choice.key for choice in api.list_engines()], default=api.DEFAULT_ENGINE, help="motor de conversión (mira `pdfkb engines`)"
    )
    convert_cmd.add_argument("--ocr", choices=["auto", "on", "off"], default="auto", help="auto detecta si hace falta")
    convert_cmd.add_argument(
        "--latex", action="store_true", help="pasa a LaTeX las ecuaciones numeradas, como (3.4), con pix2tex (cerca de 1 s cada una)"
    )
    convert_cmd.add_argument(
        "--formula-reader", choices=["pix2tex", "docling"], default="pix2tex",
        help="con --latex: pix2tex (rápido) o el modelo de Docling (minutos por fórmula, para fórmulas largas)"
    )
    convert_cmd.add_argument(
        "--all-formulas", action="store_true", help="con --latex: también las fórmulas sin número (pasos de ejemplos)"
    )
    convert_cmd.add_argument("--no-latex", action="store_true", help=argparse.SUPPRESS)  # old flag; LaTeX is off by default now
    convert_cmd.add_argument("--pages", type=parse_page_range, help="solo estas páginas del PDF, p. ej. 120-160")
    convert_cmd.add_argument(
        "--page-offset", type=int, default=None,
        help="páginas del PDF antes de la página impresa 1 (si no lo pones, se lee de los encabezados)"
    )
    convert_cmd.add_argument("--chunk-chars", type=int, default=api.DEFAULT_MAX_CHARS, help="tamaño máximo de cada fragmento")
    convert_cmd.add_argument(
        "--max-lines",
        type=int,
        default=api.DEFAULT_MAX_LINES,
        help=f"máximo de líneas por nota .md; una sección más larga se parte en partes (por defecto {api.DEFAULT_MAX_LINES}, mínimo {api.MIN_MAX_LINES})",
    )
    convert_cmd.add_argument("--batch-size", type=int, default=40, help="páginas por tanda (baja si te falta RAM)")
    convert_cmd.add_argument("--threads", type=int, default=4, help="hilos de CPU para los modelos")
    convert_cmd.set_defaults(handler=command_convert)

    rebuild_cmd = commands.add_parser("rebuild", help="rehace fragmentos/fórmulas/tablas sin volver a convertir")
    rebuild_cmd.add_argument("book_id")
    rebuild_cmd.add_argument("--chunk-chars", type=int, default=api.DEFAULT_MAX_CHARS)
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
    except (ValueError, RuntimeError, FileNotFoundError, FileExistsError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
