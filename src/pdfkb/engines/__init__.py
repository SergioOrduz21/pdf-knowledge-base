"""PDF conversion engines. Each returns a list of pdfkb.blocks.Block."""

ENGINES = ("docling", "marker", "basic")


def get_engine(name: str):
    if name == "docling":
        from .docling_engine import convert_with_docling

        return convert_with_docling
    if name == "marker":
        from .marker_engine import convert_with_marker

        return convert_with_marker
    if name == "basic":
        from .basic_engine import convert_with_basic

        return convert_with_basic
    raise ValueError(f"Motor desconocido: {name}. Opciones: {', '.join(ENGINES)}")
