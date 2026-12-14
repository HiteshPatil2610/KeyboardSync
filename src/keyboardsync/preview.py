"""Always-on-top screen color preview; this module never writes to a keyboard."""

from __future__ import annotations

import argparse
import ctypes
import sys
import time
import tkinter as tk
from collections import deque
from ctypes import wintypes
from tkinter import font as tkfont
from typing import Any

from keyboardsync.capture import MonitorCapture
from keyboardsync.hue_analysis import DominantHueAnalyzer, HueAnalysis
from keyboardsync.preview_capture import GdiPreviewCapture


BACKGROUND = "#101820"
SURFACE = "#1B2732"
TEXT = "#F4F7FA"
MUTED = "#B5C1CC"
ACCENT = "#75B7FF"
ERROR = "#FF8A8A"


def _hue_name(hue_degrees: int) -> str:
    names = (
        "Red",
        "Orange",
        "Yellow",
        "Lime",
        "Green",
        "Teal",
        "Cyan",
        "Sky",
        "Blue",
        "Indigo",
        "Purple",
        "Magenta",
    )
    return names[int((hue_degrees + 15) % 360 // 30)]


def _native_window_bounds(root: tk.Tk) -> tuple[int, int, int, int]:
    """Return the complete top-level window rectangle in desktop pixels."""
    if sys.platform == "win32":
        rectangle = wintypes.RECT()
        get_window_rect = ctypes.windll.user32.GetWindowRect
        get_window_rect.argtypes = (
            wintypes.HWND,
            ctypes.POINTER(wintypes.RECT),
        )
        get_window_rect.restype = wintypes.BOOL
        if get_window_rect(root.winfo_id(), ctypes.byref(rectangle)):
            return (
                rectangle.left,
                rectangle.top,
                rectangle.right,
                rectangle.bottom,
            )

    left = root.winfo_rootx()
    top = root.winfo_rooty()
    return (left, top, left + root.winfo_width(), top + root.winfo_height())


class _WindowsTimerResolution:
    """Request 1 ms timer resolution only while the preview is running."""

    def __init__(self) -> None:
        self._winmm: Any | None = None
        self._active = False

    def __enter__(self) -> _WindowsTimerResolution:
        if sys.platform != "win32":
            return self
        try:
            winmm = ctypes.WinDLL("winmm", use_last_error=True)
            winmm.timeBeginPeriod.argtypes = (wintypes.UINT,)
            winmm.timeBeginPeriod.restype = wintypes.UINT
            winmm.timeEndPeriod.argtypes = (wintypes.UINT,)
            winmm.timeEndPeriod.restype = wintypes.UINT
            if winmm.timeBeginPeriod(1) == 0:
                self._winmm = winmm
                self._active = True
        except (AttributeError, OSError):
            # Keep the preview usable with the system's default timer rate.
            pass
        return self

    def __exit__(self, *_: object) -> None:
        if self._active and self._winmm is not None:
            self._winmm.timeEndPeriod(1)
            self._active = False
            self._winmm = None


class ScreenColorPreview:
    """Capture a monitor, display its dominant hue, and mask this window."""

    def __init__(
        self,
        root: tk.Tk,
        capture: MonitorCapture | GdiPreviewCapture,
        monitor: dict[str, int],
        monitor_index: int,
        fps: float,
    ) -> None:
        self.root = root
        self.capture = capture
        self.monitor = monitor
        self.monitor_index = monitor_index
        self.target_fps = fps
        self.frame_period = 1 / fps
        self.source_size = (monitor["width"], monitor["height"])
        sample_size = getattr(capture, "sample_size", (96, 54))
        self.analyzer = DominantHueAnalyzer(sample_size=sample_size)
        self.frame_starts: deque[float] = deque()
        self.frame_count = 0
        self.paused = False
        self.closed = False

        root.title("KeyboardSync - Screen Color Preview")
        root.geometry(self._initial_geometry())
        root.resizable(False, False)
        root.attributes("-topmost", True)
        root.configure(bg=BACKGROUND)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Escape>", lambda _event: self.close())

        self.font_title = tkfont.Font(
            root=root, family="Segoe UI", size=12, weight="bold"
        )
        self.font_body = tkfont.Font(root=root, family="Segoe UI", size=10)
        self.font_note = tkfont.Font(root=root, family="Segoe UI", size=9)
        self.font_hex = tkfont.Font(
            root=root, family="Consolas", size=16, weight="bold"
        )

        content = tk.Frame(root, bg=BACKGROUND)
        content.pack(fill="both", expand=True, padx=14, pady=12)

        header = tk.Frame(content, bg=BACKGROUND)
        header.pack(fill="x")
        tk.Label(
            header,
            text="Screen color preview",
            bg=BACKGROUND,
            fg=TEXT,
            font=self.font_title,
        ).pack(side="left")
        tk.Label(
            header,
            text="SCREEN ONLY",
            bg=BACKGROUND,
            fg=ACCENT,
            font=self.font_note,
        ).pack(side="right")

        sample_size = tk.Label(
            content,
            text=(
                f"Monitor {monitor_index}  ·  {monitor['width']}×{monitor['height']}"
                "  ·  overlay excluded"
            ),
            bg=BACKGROUND,
            fg=MUTED,
            font=self.font_note,
        )
        sample_size.pack(anchor="w", pady=(3, 10))

        result = tk.Frame(content, bg=SURFACE, padx=11, pady=9)
        result.pack(fill="x")
        self.color_swatch = tk.Label(
            result,
            bg="#202A35",
            relief=tk.SOLID,
            bd=1,
            width=6,
            height=3,
        )
        self.color_swatch.pack(side="left", padx=(0, 12))

        color_info = tk.Frame(result, bg=SURFACE)
        color_info.pack(side="left", fill="y")
        self.hue_label = tk.Label(
            color_info,
            text="Finding dominant hue...",
            bg=SURFACE,
            fg=TEXT,
            font=self.font_body,
        )
        self.hue_label.pack(anchor="w")
        self.hex_label = tk.Label(
            color_info,
            text="#------",
            bg=SURFACE,
            fg=TEXT,
            font=self.font_hex,
        )
        self.hex_label.pack(anchor="w", pady=(2, 0))

        self.details_label = tk.Label(
            content,
            text="Hue weight: --  ·  colored screen area: --",
            bg=BACKGROUND,
            fg=MUTED,
            font=self.font_note,
        )
        self.details_label.pack(anchor="w", pady=(9, 3))
        self.status = tk.StringVar(
            value=f"Starting screen analysis · target {fps:g} fps..."
        )
        self.status_label = tk.Label(
            content,
            textvariable=self.status,
            bg=BACKGROUND,
            fg=MUTED,
            font=self.font_note,
        )
        self.status_label.pack(anchor="w")

        controls = tk.Frame(content, bg=BACKGROUND)
        controls.pack(fill="x", pady=(9, 0))
        self.pause_button = tk.Button(
            controls,
            text="Pause",
            command=self.toggle_pause,
            bg=SURFACE,
            fg=TEXT,
            activebackground="#2B3B4B",
            activeforeground=TEXT,
            font=self.font_note,
            padx=10,
            pady=4,
            cursor="hand2",
        )
        self.pause_button.pack(side="left")
        tk.Button(
            controls,
            text="Close",
            command=self.close,
            bg=SURFACE,
            fg=TEXT,
            activebackground="#2B3B4B",
            activeforeground=TEXT,
            font=self.font_note,
            padx=10,
            pady=4,
            cursor="hand2",
        ).pack(side="right")

    def _initial_geometry(self) -> str:
        left = max(0, self.monitor["left"] + 24)
        top = max(0, self.monitor["top"] + 54)
        return f"390x330+{left}+{top}"

    def _overlay_rect(self) -> tuple[int, int, int, int]:
        left, top, right, bottom = _native_window_bounds(self.root)
        monitor_left = self.monitor["left"]
        monitor_top = self.monitor["top"]
        return (
            left - monitor_left,
            top - monitor_top,
            right - monitor_left,
            bottom - monitor_top,
        )

    def start(self) -> None:
        self.root.after(150, self._update_preview)

    def _update_preview(self) -> None:
        if self.closed:
            return
        frame_started = time.perf_counter()
        try:
            if not self.paused:
                image = self.capture.grab()
                result = self.analyzer.analyze(
                    image,
                    self._overlay_rect(),
                    coordinate_size=self.source_size,
                )
                self.frame_count += 1
                self.frame_starts.append(frame_started)
                cutoff = frame_started - 1.0
                while self.frame_starts and self.frame_starts[0] < cutoff:
                    self.frame_starts.popleft()
                actual_fps = 0.0
                if len(self.frame_starts) > 1:
                    elapsed = self.frame_starts[-1] - self.frame_starts[0]
                    if elapsed > 0:
                        actual_fps = (len(self.frame_starts) - 1) / elapsed
                self._show_result(result, actual_fps)
        except Exception as error:
            self.status.set(f"Preview error: {type(error).__name__}: {error}")
            self.status_label.configure(fg=ERROR)
            print(f"keyboardsync-preview: {error}", file=sys.stderr)
        finally:
            if not self.closed:
                elapsed = time.perf_counter() - frame_started
                delay_ms = max(1, round((self.frame_period - elapsed) * 1000))
                self.root.after(delay_ms, self._update_preview)

    def _show_result(self, result: HueAnalysis, actual_fps: float) -> None:
        color = result.color
        self.color_swatch.configure(bg=color.hex)
        self.hex_label.configure(text=color.hex)
        if result.kind == "white":
            self.hue_label.configure(text="Dominant color: White")
        elif result.kind == "average":
            self.hue_label.configure(text="Neutral screen · using average")
        else:
            assert result.hue_degrees is not None
            self.hue_label.configure(
                text=f"Dominant hue: {_hue_name(result.hue_degrees)}"
            )
        self.details_label.configure(
            text=(
                f"Weight: {result.histogram_share:.0%}  ·  "
                f"Color: {result.chromatic_coverage:.0%}  ·  "
                f"White: {result.white_coverage:.0%}"
            )
        )
        self.status.set(
            f"Live · {actual_fps:.1f}/{self.target_fps:g} fps · "
            f"frame {self.frame_count}"
        )
        self.status_label.configure(fg=MUTED)

    def toggle_pause(self) -> None:
        self.paused = not self.paused
        self.pause_button.configure(text="Resume" if self.paused else "Pause")
        if self.paused:
            self.status.set("Paused · keyboard output disabled")
        else:
            self.status.set("Live analysis · keyboard output disabled")
        self.status_label.configure(fg=MUTED)

    def close(self) -> None:
        self.closed = True
        self.root.destroy()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="keyboardsync-preview",
        description=(
            "Show a live dominant-hue preview of a monitor without writing to a keyboard."
        ),
    )
    parser.add_argument("--monitor", type=int, default=1)
    parser.add_argument(
        "--fps",
        type=float,
        default=30.0,
        help="Screen analysis update rate, from 1 to 30 frames per second.",
    )
    return parser


def main() -> int:
    args = _parser().parse_args()
    if not 1 <= args.fps <= 30:
        _parser().error("--fps must be between 1 and 30")

    try:
        monitors = MonitorCapture.list_monitors()
        if not 1 <= args.monitor < len(monitors):
            raise ValueError(
                f"Monitor {args.monitor} is unavailable; "
                f"choose an index from 1 to {len(monitors) - 1}"
            )
        monitor = monitors[args.monitor]
        capture_context = (
            GdiPreviewCapture(monitor)
            if sys.platform == "win32"
            else MonitorCapture(args.monitor)
        )
        with _WindowsTimerResolution(), capture_context as capture:
            root = tk.Tk()
            preview = ScreenColorPreview(
                root,
                capture,
                monitor,
                monitor_index=args.monitor,
                fps=args.fps,
            )
            preview.start()
            root.mainloop()
    except (OSError, RuntimeError, ValueError) as error:
        print(f"keyboardsync-preview: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
