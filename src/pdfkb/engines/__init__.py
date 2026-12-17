"""Registry of PDF conversion engines.

The rest of pdfkb only talks to engines through this registry, so adding an
engine means: write ``<name>_engine.py`` with a ``convert_with_<name>`` function
and add one :class:`EngineInfo` to ``ENGINES`` below (or call ``register_engine``).
See docs/MOTORES.md.
"""

from __future__ import annotations

from .base import EngineFunction, EngineInfo, ProgressCallback

ENGINES: dict[str, EngineInfo] = {}


def register_engine(info: EngineInfo) -> None:
    """Add or replace an engine. The order of registration is the order shown in the window."""
    ENGINES[info.key] = info


register_engine(
    EngineInfo(
        key="docling",
        label="Docling (completo: fórmulas, tablas, OCR)",
        description="Libros de texto y papers: fórmulas a LaTeX, tablas, figuras y OCR. Gratis (MIT).",
        module="pdfkb.engines.docling_engine",
        function="convert_with_docling",
        requires=("docling",),
        install_hint='pip install -e ".[docling]"',
        supports_ocr=True,
        supports_formulas=True,
        supports_figures=True,
        first_run_note="La primera vez Docling descarga sus modelos de internet. Puede tardar varios minutos.",
    )
)
register_engine(
    EngineInfo(
        key="ocr",
        label="Escaneados (OCR propio, para pliegos y contratos)",
        description="PDF escaneados de texto y tablas: EasyOCR lee y pdfkb arma párrafos, tablas y X. Sin fórmulas ni figuras.",
        module="pdfkb.engines.ocr_engine",
        function="convert_with_ocr",
        requires=("easyocr", "pypdfium2", "cv2"),
        install_hint='pip install -e ".[docling]"',
        supports_ocr=True,
        first_run_note="La primera vez EasyOCR descarga sus modelos de internet (unos 100 MB).",
    )
)
register_engine(
    EngineInfo(
        key="marker",
        label="Marker (alternativo)",
        description="Segunda opinión cuando Docling falla en algo. Pesos gratis para uso personal.",
        module="pdfkb.engines.marker_engine",
        function="convert_with_marker",
        requires=("marker",),
        install_hint="pip install marker-pdf",
        first_run_note="La primera vez Marker descarga sus modelos de internet. Puede tardar varios minutos.",
        supports_ocr=True,
        supports_formulas=True,
        supports_figures=True,
    )
)
register_engine(
    EngineInfo(
        key="markitdown",
        label="MarkItDown (simple, de Microsoft)",
        description="PDF de solo texto a Markdown, rápido. Sin fórmulas, sin OCR, sin figuras. Gratis (MIT).",
        module="pdfkb.engines.markitdown_engine",
        function="convert_with_markitdown",
        requires=("markitdown", "pdfminer"),
        install_hint='pip install -e ".[markitdown]"',
    )
)
register_engine(
    EngineInfo(
        key="basic",
        label="Básico (rápido, sin fórmulas ni OCR)",
        description="Prueba en segundos: texto, títulos por tamaño de letra, tablas con bordes y figuras.",
        module="pdfkb.engines.basic_engine",
        function="convert_with_basic",
        requires=("pdfplumber",),
        install_hint="pip install pdfplumber",
        supports_figures=True,
    )
)


def engine_keys() -> list[str]:
    return list(ENGINES)


def get_engine_info(key: str) -> EngineInfo:
    try:
        return ENGINES[key]
    except KeyError:
        raise ValueError(f"Motor desconocido: {key}. Opciones: {', '.join(ENGINES)}") from None


def available_engines() -> list[EngineInfo]:
    return [info for info in ENGINES.values() if info.is_available()]


def get_engine(key: str) -> EngineFunction:
    return get_engine_info(key).load()


__all__ = [
    "ENGINES",
    "EngineFunction",
    "EngineInfo",
    "ProgressCallback",
    "available_engines",
    "engine_keys",
    "get_engine",
    "get_engine_info",
    "register_engine",
]
