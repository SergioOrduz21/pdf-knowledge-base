"""Where the program keeps its files and how it behaves when packaged as an .exe.

No interface code here: any window, web page or command line can use it.
"""

from __future__ import annotations

import sys
from pathlib import Path

APP_HOME = Path.home() / "Documents" / "pdfkb"


def is_frozen() -> bool:
    """True when running as the packaged program (.exe), not from the source code."""
    return bool(getattr(sys, "frozen", False))


def default_kb_dir() -> Path:
    """Documents\\pdfkb\\knowledge_base for the .exe; ./knowledge_base when run from the code."""
    if is_frozen():
        return APP_HOME / "knowledge_base"
    return Path.cwd() / "knowledge_base"


def fix_missing_console() -> Path:
    """A windowed .exe has no console and some libraries crash writing to it. Send output to a log file."""
    APP_HOME.mkdir(parents=True, exist_ok=True)
    log_path = APP_HOME / "registro.txt"
    if sys.stdout is None or sys.stderr is None:
        log_file = open(log_path, "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log_file
        sys.stderr = sys.stderr or log_file
    return log_path


def prepare_frozen_process() -> None:
    """Needed by libraries that start worker processes inside a packaged program."""
    if is_frozen():
        import multiprocessing

        multiprocessing.freeze_support()
