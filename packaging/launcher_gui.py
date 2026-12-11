"""Entry point for the Windows program (PyInstaller).

With no arguments it opens the window. With arguments it runs the same
commands as the terminal tool (pdfkb convert ..., pdfkb search ...) and writes
the output to Documents/pdfkb/registro.txt, because a windowed program has no console.
"""

import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    if len(sys.argv) > 1:
        from pdfkb.cli import main as cli_main
        from pdfkb.runtime import fix_missing_console

        fix_missing_console()
        raise SystemExit(cli_main())
    from pdfkb.ui.tk_app import main

    raise SystemExit(main())
