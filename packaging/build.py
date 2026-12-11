"""Build the stand-alone program with PyInstaller.

    python packaging/build.py basico     # small, no AI models (motor Básico)
    python packaging/build.py completo   # with Docling (fórmulas, tablas, OCR); large
    python packaging/build.py completo --console   # same, as a terminal program (for testing)

The result is a folder in dist/ with pdfkb.exe inside. Zip the folder to share it.
"""

from __future__ import annotations

import argparse
import sys
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Packages that load data files, plugins or their own version at run time.
DOCLING_PACKAGES = ["docling", "docling_core", "docling_parse", "docling_ibm_models", "rapidocr", "easyocr", "pypdfium2", "latex2mathml", "transformers", "torchvision"]
MARKITDOWN_PACKAGES = ["markitdown", "magika", "pdfminer"]
MARKITDOWN_METADATA = ["markitdown", "magika", "pdfminer.six"]
DOCLING_METADATA = [
    "docling",
    "docling-core",
    "docling-parse",
    "docling-ibm-models",
    "rapidocr",
    "easyocr",
    "transformers",
    "huggingface-hub",
    "tokenizers",
    "safetensors",
    "torch",
    "torchvision",
    "tqdm",
    "regex",
    "requests",
    "filelock",
    "numpy",
    "packaging",
    "pyyaml",
    "pydantic",
    "pydantic-settings",
    "accelerate",
]


def installed(distribution: str) -> bool:
    from importlib.metadata import PackageNotFoundError, version

    try:
        version(distribution)
        return True
    except PackageNotFoundError:
        return False


def pyinstaller_args(flavor: str, console: bool) -> list[str]:
    name = "pdfkb" if not console else "pdfkb-consola"
    launcher = ROOT / "packaging" / ("launcher_cli.py" if console else "launcher_gui.py")
    args = [
        str(launcher),
        "--name", name,
        "--noconfirm",
        "--clean",
        "--onedir",
        "--paths", str(ROOT / "src"),
        "--distpath", str(ROOT / "dist" / flavor),
        "--workpath", str(ROOT / "build" / flavor),
        "--specpath", str(ROOT / "build" / flavor),
        "--collect-submodules", "pdfkb",
        "--collect-all", "pdfplumber",
        "--collect-all", "pypdfium2",
    ]
    args.append("--console" if console else "--windowed")
    # MarkItDown goes in both versions: it is small and reads simple PDFs.
    if find_spec("markitdown") is not None:
        for package in MARKITDOWN_PACKAGES:
            args += ["--collect-all", package]
        for distribution in MARKITDOWN_METADATA:
            if installed(distribution):
                args += ["--copy-metadata", distribution]
    if flavor == "completo":
        for package in DOCLING_PACKAGES:
            args += ["--collect-all", package]
        for distribution in DOCLING_METADATA:
            if installed(distribution):
                args += ["--copy-metadata", distribution]
    else:
        # Keep the small build small even if Docling is installed in this Python.
        for package in ["docling", "torch", "torchvision", "transformers", "marker", "cv2", "scipy", "pandas"]:
            args += ["--exclude-module", package]
    return args


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("flavor", choices=["basico", "completo"])
    parser.add_argument("--console", action="store_true")
    options = parser.parse_args()
    import PyInstaller.__main__

    args = pyinstaller_args(options.flavor, options.console)
    print("pyinstaller " + " ".join(args), flush=True)
    PyInstaller.__main__.run(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
