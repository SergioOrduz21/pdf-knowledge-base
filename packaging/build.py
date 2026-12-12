"""Build the stand-alone program with PyInstaller.

    python packaging/build.py basico     # small, no AI models (motor Básico)
    python packaging/build.py completo   # with Docling (fórmulas, tablas, OCR); large
    python packaging/build.py completo --console   # same, as a terminal program (for testing)

The result is a folder in dist/ with pdfkb.exe inside. Zip the folder to share it.
It is portable: no installer, just unzip and open pdfkb.exe.

The folder also gets LICENSE, THIRD_PARTY_NOTICES.md and licencias/ with the
license texts of every bundled library (needed to distribute it).
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from importlib.metadata import distributions
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Marker is GPL-3.0 with restricted weights, PyMuPDF (fitz) is AGPL-3.0.
# See THIRD_PARTY_NOTICES.md and docs/decisions/.
BLOCKED_MODULES = ["marker", "surya", "fitz", "pymupdf"]
# Tools that only build or test the program; they are not shipped.
NOT_SHIPPED = {"pyinstaller", "pyinstaller-hooks-contrib", "altgraph", "pefile", "pywin32-ctypes",
               "pip", "setuptools", "wheel", "pytest", "pluggy", "iniconfig", "pygments"}
LICENSE_FILE = re.compile(r"(LICEN[CS]E|COPYING|NOTICE|AUTHORS)", re.IGNORECASE)

# Packages that load data files, plugins or their own version at run time.
DOCLING_PACKAGES = ["docling", "docling_core", "docling_parse", "docling_ibm_models", "rapidocr", "easyocr", "pypdfium2", "latex2mathml", "transformers", "torchvision",
                    "kernels", "huggingface_hub", "tokenizers", "safetensors", "accelerate"]
MARKITDOWN_PACKAGES = ["markitdown", "magika", "pdfminer"]
# pix2tex reads formulas to LaTeX; it loads its settings and tokenizer from its own folder.
FORMULA_PACKAGES = ["pix2tex", "x_transformers", "entmax", "timm", "einops", "munch", "albumentations", "albucore"]
FORMULA_METADATA = ["pix2tex", "x-transformers", "entmax", "timm", "einops", "munch", "albumentations", "albucore"]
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
    "kernels",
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
    # Never bundle copyleft engines: they would block closed distribution.
    for package in BLOCKED_MODULES:
        args += ["--exclude-module", package]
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
        if find_spec("pix2tex") is not None:
            for package in FORMULA_PACKAGES:
                args += ["--collect-all", package]
            for distribution in FORMULA_METADATA:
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
    copy_license_files(ROOT / "dist" / options.flavor / args[args.index("--name") + 1])
    return 0


def copy_license_files(app_dir: Path) -> None:
    """Put our license and every installed library's license text next to the .exe."""
    for name in ["LICENSE", "THIRD_PARTY_NOTICES.md"]:
        shutil.copy2(ROOT / name, app_dir / name)
    target = app_dir / "licencias"
    target.mkdir(exist_ok=True)
    for dist in distributions():
        project = (dist.metadata.get("Name") or "").lower()
        if not project or project in NOT_SHIPPED or project == "pdf-knowledge-base":
            continue
        for file in dist.files or []:
            in_metadata = ".dist-info" in str(file) or "licenses" in file.parts
            if in_metadata and LICENSE_FILE.search(file.name):
                source = Path(dist.locate_file(file))
                if source.is_file():
                    folder = target / f"{project}-{dist.version}"
                    folder.mkdir(exist_ok=True)
                    shutil.copy2(source, folder / file.name)
    # Python itself and Tcl/Tk (the window) are not pip packages.
    base = Path(sys.base_prefix)
    extras = {"python": ["LICENSE.txt", "LICENSE"], "tcl-tk": ["tcl/tcl8.6/license.terms", "tcl/tk8.6/license.terms"]}
    for project, names in extras.items():
        for name in names:
            source = base / name
            if source.is_file():
                folder = target / project
                folder.mkdir(exist_ok=True)
                shutil.copy2(source, folder / source.name.replace("license.terms", f"{source.parent.name}-license.terms"))
    print(f"licencias copiadas en {target}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
