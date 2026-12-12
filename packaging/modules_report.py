"""Which files of each library a real pdfkb run actually loaded, with their sizes.

Dependency-free (standard library only). Four ways to use it:

1. Wrap a real conversion in the same process (recommended, e.g. in CI on Windows,
   where Docling can download its models):

       python modules_report.py informe.json -m pdfkb -- --kb salida convert libro.pdf --engine docling
       python modules_report.py informe.json -m pdfkb -- --kb salida convert escaneado.pdf --ocr on

   Everything after ``--`` is passed to the module as its command line. The
   conversion runs with runpy in this same process, and the report is written
   when it ends (also if it fails).

2. From your own code, at the end of a conversion:

       import modules_report
       modules_report.dump("informe.json")

   or at the start, to write it when the process exits:

       modules_report.install("informe.json")

3. Merge several reports (one per conversion type) into one, keeping the union:

       python modules_report.py --merge total.json a.json b.json c.json

4. Size of each folder of a built program (what PyInstaller actually packed):

       python modules_report.py --folder dist/completo/pdfkb/_internal carpetas.json

What it records, per top-level package (``torch``, ``transformers``, ``cv2``...):
- ``modules``: number of Python modules imported from it,
- ``loaded_files``: the files behind those modules (.py/.pyc/.pyd/.so) and the
  native libraries (.dll/.so) the process had mapped, with sizes,
- ``loaded_bytes``: the sum of those sizes,
- ``package_bytes``: the size of the whole package folder on disk (without __pycache__),
- ``stdlib``: true for Python's own standard library (left out of the printed summary),
so ``loaded_bytes / package_bytes`` shows how much of each library is used.

Native libraries come from /proc/self/maps on Linux and from the Windows API
(EnumProcessModulesEx) on Windows; on other systems only Python modules are listed.
Data files read with open() (configs, vocabularies) are not seen: they are usually small.
In a frozen PyInstaller program pure-Python modules live inside the PYZ archive and
have no file on disk, so run it from the source install (pip install -e) instead.
"""

from __future__ import annotations

import atexit
import json
import os
import sys
import sysconfig
from pathlib import Path

__all__ = ["collect", "dump", "install", "main"]


def _roots() -> list[Path]:
    """Folders that hold installed packages (site-packages and the standard library)."""
    found = []
    for key in ("purelib", "platlib", "stdlib", "platstdlib"):
        try:
            path = sysconfig.get_paths().get(key)
        except Exception:
            path = None
        if path:
            found.append(Path(path))
    for entry in sys.path:
        if entry and os.path.isdir(entry):
            found.append(Path(entry))
    unique = []
    for path in sorted({p.resolve() for p in found}, key=lambda p: -len(str(p))):
        unique.append(path)
    return unique  # longest first, so site-packages wins over its parent lib folder


def _stdlib_roots() -> set[Path]:
    paths = set()
    for key in ("stdlib", "platstdlib"):
        path = sysconfig.get_paths().get(key)
        if path:
            paths.add(Path(path).resolve())
    base = Path(sys.base_prefix).resolve()
    paths.update({base / "DLLs", base / "Lib", base / "lib"})
    return paths


def _top_level_for(path: Path, roots: list[Path]) -> tuple[str, Path] | None:
    """('torch', <site-packages>/torch) for <site-packages>/torch/lib/x.dll."""
    try:
        resolved = path.resolve()
    except OSError:
        return None
    for root in roots:
        try:
            relative = resolved.relative_to(root)
        except ValueError:
            continue
        if not relative.parts:
            return None
        first = relative.parts[0]
        if first.endswith((".dist-info", ".egg-info")):
            return None
        # *.libs folders (numpy.libs, pillow.libs: native libraries bundled by the wheel)
        # keep their own name; single-file modules (six.py, x.cpython-312-win_amd64.pyd)
        # are named without their suffixes.
        name = first if first.endswith(".libs") else first.split(".")[0]
        return name, root / first
    return None


def _native_libraries() -> list[Path]:
    """Shared libraries mapped into this process."""
    paths: set[str] = set()
    if sys.platform.startswith("linux") and os.path.exists("/proc/self/maps"):
        with open("/proc/self/maps", encoding="utf-8", errors="replace") as maps:
            for line in maps:
                parts = line.split(None, 5)
                if len(parts) == 6 and parts[5].startswith("/"):
                    paths.add(parts[5].strip())
    elif os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            psapi = ctypes.WinDLL("psapi")
            kernel32 = ctypes.WinDLL("kernel32")
            # 64-bit handles: declare the types, or ctypes would cut them to 32-bit ints.
            kernel32.GetCurrentProcess.restype = wintypes.HANDLE
            psapi.EnumProcessModulesEx.argtypes = [
                wintypes.HANDLE, ctypes.POINTER(wintypes.HMODULE), wintypes.DWORD,
                ctypes.POINTER(wintypes.DWORD), wintypes.DWORD,
            ]
            psapi.EnumProcessModulesEx.restype = wintypes.BOOL
            psapi.GetModuleFileNameExW.argtypes = [wintypes.HANDLE, wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD]
            psapi.GetModuleFileNameExW.restype = wintypes.DWORD
            process = kernel32.GetCurrentProcess()
            count = 4096
            modules = (wintypes.HMODULE * count)()
            needed = wintypes.DWORD()
            LIST_MODULES_ALL = 0x03
            if psapi.EnumProcessModulesEx(process, modules, ctypes.sizeof(modules), ctypes.byref(needed), LIST_MODULES_ALL):
                total = min(count, needed.value // ctypes.sizeof(wintypes.HMODULE))
                buffer = ctypes.create_unicode_buffer(32768)
                for index in range(total):
                    if psapi.GetModuleFileNameExW(process, modules[index], buffer, len(buffer)):
                        paths.add(buffer.value)
        except Exception:
            pass
    return [Path(p) for p in paths if os.path.isfile(p)]


def _folder_size(folder: Path) -> int:
    if folder.is_symlink():
        return 0  # PyInstaller links some libraries on Linux/macOS: count the real file once
    if folder.is_file():
        return folder.stat().st_size
    total = 0
    for base, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in files:
            path = os.path.join(base, name)
            if os.path.islink(path):
                continue
            try:
                total += os.path.getsize(path)
            except OSError:
                pass
    return total


def collect() -> dict:
    """{'python': ..., 'packages': {top_level: {...}}} for what is loaded right now."""
    roots = _roots()
    packages: dict[str, dict] = {}

    def entry(name: str, folder: Path) -> dict:
        return packages.setdefault(name, {"folder": str(folder), "modules": 0, "files": {}})

    for module_name, module in list(sys.modules.items()):
        file = getattr(module, "__file__", None)
        if not file:
            continue
        path = Path(file)
        if module_name == __name__ or module_name == "modules_report":
            continue
        place = _top_level_for(path, roots)
        if place is None:
            continue
        name, folder = place
        item = entry(name, folder)
        item["modules"] += 1
        # The source file (.py) or, without it, the compiled one. __pycache__ is not
        # counted on either side, so the share is comparable with package_bytes.
        if path.is_file():
            item["files"][str(path)] = path.stat().st_size

    for library in _native_libraries():
        place = _top_level_for(library, roots)
        if place is None:
            continue
        name, folder = place
        entry(name, folder)["files"][str(library)] = library.stat().st_size

    stdlib = _stdlib_roots()
    for item in packages.values():
        parent = Path(item["folder"]).resolve().parent
        item["stdlib"] = parent in stdlib or parent.name in ("lib-dynload", "DLLs")
        item["loaded_bytes"] = sum(item["files"].values())
        item["package_bytes"] = _folder_size(Path(item["folder"]))
        item["loaded_files"] = dict(sorted(item.pop("files").items(), key=lambda kv: -kv[1]))
    ordered = dict(sorted(packages.items(), key=lambda kv: -kv[1]["package_bytes"]))
    return {
        "python": sys.version,
        "platform": sys.platform,
        "argv": sys.argv,
        "packages": ordered,
    }


def dump(path: str | os.PathLike) -> dict:
    report = collect()
    Path(path).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    return report


def install(path: str | os.PathLike) -> None:
    """Write the report when the process exits."""
    atexit.register(dump, path)


def summary(report: dict, top: int = 40) -> str:
    lines = [f"{'paquete':28s} {'cargado MB':>10s} {'total MB':>9s} {'%':>5s} {'módulos':>8s}"]
    shown = [(n, i) for n, i in report["packages"].items() if not i.get("stdlib")]
    for name, item in shown[:top]:
        loaded, total = item["loaded_bytes"] / 1e6, item["package_bytes"] / 1e6
        share = 100 * loaded / total if total else 0
        lines.append(f"{name:28s} {loaded:10.1f} {total:9.1f} {share:5.0f} {item['modules']:8d}")
    return "\n".join(lines)


def merge(reports: list[dict]) -> dict:
    merged: dict[str, dict] = {}
    for report in reports:
        for name, item in report["packages"].items():
            target = merged.setdefault(name, {"folder": item["folder"], "modules": 0, "loaded_files": {}, "package_bytes": item["package_bytes"]})
            target["modules"] = max(target["modules"], item["modules"])
            target["loaded_files"].update(item["loaded_files"])
    for item in merged.values():
        item["loaded_bytes"] = sum(item["loaded_files"].values())
    ordered = dict(sorted(merged.items(), key=lambda kv: -kv[1]["package_bytes"]))
    return {"python": reports[0]["python"] if reports else sys.version, "merged_from": len(reports), "packages": ordered}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[0] == "--folder":
        # Size of each top-level entry of a built program, e.g. dist/completo/pdfkb/_internal
        folder, out = Path(argv[1]), (argv[2] if len(argv) > 2 else None)
        sizes = {entry.name: _folder_size(entry) for entry in folder.iterdir()}
        ordered = dict(sorted(sizes.items(), key=lambda kv: -kv[1]))
        if out:
            Path(out).write_text(json.dumps(ordered, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"total {sum(sizes.values()) / 1e6:.1f} MB en {folder}")
        for name, size in list(ordered.items())[:40]:
            print(f"{size / 1e6:9.1f} MB  {name}")
        return 0
    if argv[0] == "--merge":
        out, sources = argv[1], argv[2:]
        report = merge([json.loads(Path(s).read_text(encoding="utf-8")) for s in sources])
        Path(out).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
        print(summary(report))
        return 0
    out = argv.pop(0)
    code = 0
    if argv and argv[0] == "-m":
        import runpy

        module = argv[1]
        rest = argv[2:]
        if rest and rest[0] == "--":
            rest = rest[1:]
        sys.argv = [module] + rest
        try:
            runpy.run_module(module, run_name="__main__", alter_sys=True)
        except SystemExit as stop:
            code = stop.code if isinstance(stop.code, int) else (0 if stop.code is None else 1)
        except BaseException as error:  # still write the report: it shows what was loaded until the failure
            print(f"modules_report: la ejecución falló: {error!r}", file=sys.stderr)
            code = 1
    report = dump(out)
    print(summary(report))
    return code


if __name__ == "__main__":
    sys.exit(main())
