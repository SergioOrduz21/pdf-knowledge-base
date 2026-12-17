"""The public API (pdfkb.api) and the rule that interfaces only use it."""

import ast
import json
from pathlib import Path

import pytest

from pdfkb import api
from pdfkb.engines import ENGINES, EngineInfo, register_engine

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_PDF = ROOT / "examples" / "apuntes_cimentaciones.pdf"
SCANNED_PDF = ROOT / "examples" / "apuntes_escaneado.pdf"
INTERFACE_FILES = [ROOT / "src" / "pdfkb" / "cli.py", *sorted((ROOT / "src" / "pdfkb" / "ui").glob("*.py"))]


def pdfkb_imports(path: Path) -> set[str]:
    """Names of pdfkb modules a file imports (relative imports resolved inside pdfkb)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level:  # from . import api / from .api import x / from .. import api
                base = node.module or ""
                if base:
                    found.add(base.split(".")[0])
                else:
                    found.update(alias.name for alias in node.names)
            elif node.module and node.module.startswith("pdfkb"):
                parts = node.module.split(".")
                found.add(parts[1] if len(parts) > 1 else "")
                if len(parts) == 1:
                    found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("pdfkb."):
                    found.add(alias.name.split(".")[1])
    found.discard("")
    return found


@pytest.mark.parametrize("path", INTERFACE_FILES, ids=lambda path: path.name)
def test_interfaces_only_import_the_api(path):
    # Helpers of the interface itself (pdfkb.ui.screen) are part of the interface.
    assert pdfkb_imports(path) <= {"api", "ui"}, f"{path.name} must only import pdfkb.api"


def test_engines_are_listed_from_the_registry():
    keys = [choice.key for choice in api.list_engines()]
    assert keys[:5] == ["docling", "ocr", "marker", "markitdown", "basic"]
    basic = next(choice for choice in api.list_engines() if choice.key == "basic")
    assert basic.available and not basic.supports_ocr


def test_a_new_engine_can_be_registered(tmp_path):
    register_engine(
        EngineInfo(
            key="prueba",
            label="Motor de prueba",
            description="solo para la prueba",
            module="pdfkb.engines.basic_engine",
            function="convert_with_basic",
            requires=("pdfplumber",),
        )
    )
    try:
        assert "prueba" in [choice.key for choice in api.list_engines(only_available=True)]
        result = api.convert(api.ConversionRequest(pdf_path=str(EXAMPLE_PDF), kb_dir=str(tmp_path), engine="prueba"))
        assert result.engine == "prueba"
    finally:
        ENGINES.pop("prueba")


def test_inspect_text_and_scanned():
    text = api.inspect_pdf_file(EXAMPLE_PDF)
    assert text.pages == 3 and not text.scanned
    assert "no necesita OCR" in text.message
    scanned = api.inspect_pdf_file(SCANNED_PDF)
    assert scanned.scanned and "ESCANEADO" in scanned.message
    assert scanned.warning_for_engine("basic")
    assert scanned.warning_for_engine("docling") is None
    with pytest.raises(ValueError):
        api.inspect_pdf_file(ROOT / "no-existe.pdf")


@pytest.mark.parametrize(
    "changes,message",
    [
        ({"pdf_path": "no-existe.pdf"}, "PDF que exista"),
        ({"page_from": "10", "page_to": "5"}, "mayor o igual"),
        ({"page_from": "abc"}, "número entero"),
        ({"max_note_lines": "20"}, "al menos 50"),
        ({"max_note_lines": ""}, "Falta"),
        ({"engine": "nada"}, "Motor desconocido"),
        ({"ocr": "quizas"}, "OCR"),
    ],
)
def test_request_validation_messages(changes, message):
    values = {"pdf_path": str(EXAMPLE_PDF), "engine": "basic"}
    values.update(changes)
    with pytest.raises(ValueError, match=message):
        api.ConversionRequest(**values).validate()


def test_request_accepts_form_text():
    pdf, kb_dir, book, options = api.ConversionRequest(
        pdf_path=f"  {EXAMPLE_PDF}  ",
        kb_dir="",
        title="",
        book_id="Mi Libro 2",
        engine="basic",
        page_from="2",
        page_to="",
        page_offset="18",
        max_note_lines="700",
    ).validate()
    assert book.title == "apuntes_cimentaciones" and book.book_id == "mi-libro-2"
    assert options.page_range == (2, 10**6) and options.page_offset == 18 and options.max_note_lines == 700
    assert kb_dir == api.default_kb_dir()


def test_convert_rebuild_search_and_list(tmp_path):
    messages = []
    result = api.convert(
        api.ConversionRequest(pdf_path=str(EXAMPLE_PDF), kb_dir=str(tmp_path), title="Apuntes", engine="basic"),
        on_progress=messages.append,
    )
    assert result.book_id == "apuntes" and result.notes >= 5 and result.counts["figures"] == 1
    assert any("OCR" in message for message in messages)
    assert json.dumps(result.to_dict())
    assert [book.book_id for book in api.list_books(tmp_path)] == ["apuntes"]
    hits = api.search("Fellenius dovelas", tmp_path)
    assert hits and "Fellenius" in hits[0].text and "Apuntes" in hits[0].citation
    again = api.rebuild("apuntes", tmp_path, max_note_lines=60)
    metadata = json.loads((again.book_dir / "metadata.json").read_text(encoding="utf-8"))
    assert metadata["max_note_lines"] == 60
    with pytest.raises(ValueError):
        api.rebuild("no-existe", tmp_path)


def test_scanned_pdf_with_engine_without_ocr_is_refused(tmp_path):
    with pytest.raises(RuntimeError, match="no hace OCR"):
        api.convert(api.ConversionRequest(pdf_path=str(SCANNED_PDF), kb_dir=str(tmp_path), engine="basic"))


def test_latex_formulas_are_off_unless_asked():
    from pdfkb import cli

    assert api.ConversionRequest(pdf_path="x.pdf").with_latex is False
    parser = cli.build_parser()
    assert parser.parse_args(["convert", "x.pdf", "--title", "T"]).latex is False
    assert parser.parse_args(["convert", "x.pdf", "--title", "T", "--latex"]).latex is True


def test_version_is_the_same_in_the_package_and_in_pyproject():
    import re
    from pathlib import Path

    import pdfkb

    pyproject = (Path(__file__).parent.parent / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r'^version = "([^"]+)"', pyproject, re.MULTILINE).group(1) == pdfkb.__version__
