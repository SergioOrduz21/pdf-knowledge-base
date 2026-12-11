"""What every conversion engine must look like.

An engine is a plain function that reads a PDF and returns a list of
:class:`pdfkb.blocks.Block` in reading order, each with its PDF page number.
Everything after that (chapters, notes, chunks, formulas, tables, figures)
is shared and does not depend on the engine.

To add an engine, see docs/MOTORES.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from typing import Callable, Optional, Protocol

from ..blocks import Block

ProgressCallback = Callable[[str], None]


class EngineFunction(Protocol):
    """Signature of ``convert_with_<engine>``. Unknown keyword arguments must be accepted (``**_unused``)."""

    def __call__(
        self,
        pdf_path: Path,
        *,
        use_ocr: bool = False,
        force_full_page_ocr: bool = False,
        with_latex: bool = True,
        languages: Optional[list[str]] = None,
        page_range: Optional[tuple[int, int]] = None,
        batch_size: int = 40,
        threads: int = 4,
        on_progress: Optional[ProgressCallback] = None,
    ) -> list[Block]: ...


@dataclass(frozen=True)
class EngineInfo:
    """Description of one engine. The UI and the CLI only read this, never the engine module."""

    key: str  # short id used in the CLI (--engine) and in metadata.json
    label: str  # name shown in the window
    description: str  # one line for the README, the CLI help and the window
    module: str  # module that holds the function, e.g. "pdfkb.engines.basic_engine"
    function: str  # function name inside that module, e.g. "convert_with_basic"
    requires: tuple[str, ...] = ()  # import names that must be installed
    install_hint: str = ""  # what to run when it is missing
    supports_ocr: bool = False  # can read scanned pages
    supports_formulas: bool = False  # turns equations into LaTeX
    supports_tables: bool = True
    supports_figures: bool = False  # saves pictures as image files
    first_run_note: str = ""  # said before converting, e.g. that models are downloaded the first time

    def is_available(self) -> bool:
        return all(find_spec(name) is not None for name in self.requires)

    def load(self) -> EngineFunction:
        if not self.is_available():
            raise RuntimeError(f"El motor '{self.label}' no está instalado. Instálalo con:  {self.install_hint}")
        return getattr(import_module(self.module), self.function)
