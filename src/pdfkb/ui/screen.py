"""Where a window can go on the screen, and remembering where the user left it.

The taskbar can sit on any edge (Sergio's is at the top), so the usable area is
asked from Windows instead of guessed. Pure helpers, no tkinter: easy to test.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

GEOMETRY = re.compile(r"^(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)$")


@dataclass(frozen=True)
class Area:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top


def work_area(x: int, y: int, screen_w: int, screen_h: int) -> Area:
    """The part of the screen not covered by the taskbar, on the monitor that holds (x, y)."""
    if sys.platform == "win32":
        area = _windows_work_area(x, y)
        if area is not None:
            return area
    # Elsewhere the window manager keeps windows off its panels by itself.
    return Area(0, 0, screen_w, screen_h)


def _windows_work_area(x: int, y: int) -> Area | None:
    try:
        import ctypes
        from ctypes import wintypes

        class MONITORINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD),
            ]

        user32 = ctypes.windll.user32
        user32.MonitorFromPoint.restype = wintypes.HMONITOR
        user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
        monitor = user32.MonitorFromPoint(wintypes.POINT(x, y), 1)  # 1: nearest monitor
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return None
        work = info.rcWork
        return Area(work.left, work.top, work.right, work.bottom)
    except Exception:  # noqa: BLE001 - any failure falls back to the whole screen
        return None


def place(
    wanted_w: int, wanted_h: int, min_w: int, area: Area, frame_top: int, frame_side: int
) -> tuple[int, int, int, int]:
    """Size and position (w, h, x, y) for a window whose whole frame fits in the area.

    w and h are the inside of the window, as tkinter's geometry takes them; x and y
    are the top-left corner of the frame, title bar included. frame_top is the
    height of the title bar and top border; frame_side the width of the other borders.
    """
    room_w = area.width - 2 * frame_side
    room_h = area.height - frame_top - frame_side
    width = max(min(wanted_w, room_w), min(min_w, room_w))
    height = min(wanted_h, room_h)
    x = area.left + max(0, (area.width - width - 2 * frame_side) // 2)
    y = area.top + max(0, (area.height - height - frame_top - frame_side) // 2)
    return width, height, x, y


def parse_geometry(text: str) -> tuple[int, int, int, int] | None:
    match = GEOMETRY.match(text.strip())
    if not match:
        return None
    w, h, x, y = (int(part.replace("+", "")) for part in match.groups())
    return w, h, x, y


def fits(geometry: tuple[int, int, int, int], area: Area, frame_top: int, frame_side: int, min_w: int, min_h: int) -> bool:
    """True when a saved window would be wholly visible, title bar included."""
    w, h, x, y = geometry
    return (
        w >= min_w
        and h >= min_h
        and x >= area.left
        and y >= area.top
        and x + w + 2 * frame_side <= area.right
        and y + frame_top + h + frame_side <= area.bottom
    )


def read_saved(path: Path) -> tuple[str, tuple[int, int, int, int]] | None:
    """('normal' or 'zoomed', geometry) from the last time, or None."""
    try:
        lines = path.read_text(encoding="utf-8").split()
    except OSError:
        return None
    if len(lines) != 2 or lines[0] not in ("normal", "zoomed"):
        return None
    geometry = parse_geometry(lines[1])
    return (lines[0], geometry) if geometry else None


def save(path: Path, state: str, geometry: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{state}\n{geometry}\n", encoding="utf-8")
    except OSError:
        pass  # not remembering the position is no reason to fail closing the window


def make_sharp() -> None:
    """Tell Windows that the window draws itself at the screen's real resolution.

    Without this, at 125 % or 150 % scaling Windows draws the window small and then
    stretches it like a picture, so text and the file dialog look blurry. Tk then
    sizes its fonts from the real dots per inch. Call it before creating the window.
    """
    if sys.platform != "win32":
        return
    try:
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # 1: the scaling of the main screen
        except (AttributeError, OSError):
            ctypes.windll.user32.SetProcessDPIAware()  # Windows 7 and 8
    except Exception:  # noqa: BLE001 - a blurry window is no reason not to open
        pass


def desktop() -> Path:
    """The user's Desktop folder, also when Windows moved it into OneDrive."""
    if sys.platform == "win32":
        try:
            import ctypes

            buffer = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buffer) == 0:  # 0x10: desktop folder
                return Path(buffer.value)
        except Exception:  # noqa: BLE001 - fall back to the usual place
            pass
    for name in ("Desktop", "Escritorio"):
        if (Path.home() / name).is_dir():
            return Path.home() / name
    return Path.home()


def read_folder(path: Path, fallback: Path) -> Path:
    """The folder saved in the file, if it still exists; otherwise the fallback."""
    try:
        folder = Path(path.read_text(encoding="utf-8").strip())
    except OSError:
        return fallback
    return folder if str(folder) not in ("", ".") and folder.is_dir() else fallback


def save_folder(path: Path, folder: Path) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{folder}\n", encoding="utf-8")
    except OSError:
        pass  # not remembering the folder is no reason to fail choosing the file
