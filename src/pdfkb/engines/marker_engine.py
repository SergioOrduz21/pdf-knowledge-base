"""Marker engine (optional). https://github.com/datalab-to/marker

License: the code is GPL-3.0 and the model weights are free for personal use,
research and companies under 5 million USD in revenue (see Marker's README).
Install it apart with:  pip install marker-pdf
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from ..blocks import Block
from .markdown_parser import markdown_to_blocks


def convert_with_marker(
    pdf_path: Path,
    use_ocr: bool = False,
    force_full_page_ocr: bool = False,
    with_latex: bool = True,
    page_range: Optional[tuple[int, int]] = None,
    on_progress: Optional[Callable[[str], None]] = None,
    **_unused,
) -> list[Block]:
    try:
        from marker.config.parser import ConfigParser
        from marker.converters.pdf import PdfConverter
        from marker.models import create_model_dict
        from marker.output import text_from_rendered
    except ImportError as error:
        raise RuntimeError(
            "Marker no está instalado. Instálalo con:  pip install marker-pdf  "
            "(o usa el motor por defecto: --engine docling)"
        ) from error

    config = {
        "output_format": "markdown",
        "paginate_output": True,
        "disable_image_extraction": False,
        "force_ocr": bool(force_full_page_ocr),
    }
    if page_range:
        # Marker counts pages from 0.
        config["page_range"] = f"{page_range[0] - 1}-{page_range[1] - 1}"
    if on_progress:
        on_progress("Marker: cargando modelos y convirtiendo (puede tardar)")
    parser = ConfigParser(config)
    converter = PdfConverter(
        config=parser.generate_config_dict(),
        artifact_dict=create_model_dict(),
        processor_list=parser.get_processors(),
        renderer=parser.get_renderer(),
    )
    rendered = converter(str(pdf_path))
    markdown, _, images = text_from_rendered(rendered)
    blocks = markdown_to_blocks(markdown, first_page=page_range[0] if page_range else 1)
    for block in blocks:
        source = block.extra.pop("src", None)
        if source and images and source in images:
            block.image = images[source]
    return blocks
