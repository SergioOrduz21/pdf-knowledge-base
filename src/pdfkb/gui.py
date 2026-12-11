"""Kept so `python -m pdfkb.gui` and older shortcuts keep working. The window lives in pdfkb.ui.tk_app."""

from .ui.tk_app import App, main

__all__ = ["App", "main"]

if __name__ == "__main__":
    raise SystemExit(main())
