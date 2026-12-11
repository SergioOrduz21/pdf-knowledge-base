"""Entry point for a console build, used to test the frozen program."""

import multiprocessing

from pdfkb.cli import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(main())
