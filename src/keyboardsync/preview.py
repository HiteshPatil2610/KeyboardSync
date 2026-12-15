"""Screen-color preview with optional, explicit Legion C195 synchronization."""

from __future__ import annotations

import argparse
import ctypes
import sys
import time
import tkinter as tk
from collections import deque
from ctypes import wintypes
from datetime import datetime, timezone
from tkinter import font as tkfont
from typing import Any

from keyboardsync.capture import MonitorCapture
from keyboardsync.hue_analysis import DominantHueAnalyzer, HueAnalysis
from keyboardsync.models import RGB, ZoneFrame
from keyboardsync.preview_capture import GdiPreviewCapture
from keyboardsync.smoothing import ExponentialSmoother
from keyboardsync.tray import run_window


BACKGROUND = "#101820"
SURFACE = "#1B2732"
TEXT = "#F4F7FA"
MUTED = "#B5C1CC"
ACCENT = "#75B7FF"
ERROR = "#FF8A8A"
SUCCESS = "#80D5A6"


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
    """Capture a monitor and optionally mirror its selected color to C195."""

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
        self.keyboard_backend: Any | None = None
        self.sync_smoother: ExponentialSmoother | None = None
        self.last_sent_color: RGB | None = None
        self.last_reported_color: RGB | None = None
        self.latest_color: RGB | None = None

        root.title("KeyboardSync - Screen Color Preview")
        # Let wrapped error messages grow the window on scaled displays.
        root.minsize(410, 370)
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
        self.mode_badge = tk.Label(
            header,
            text="SCREEN ONLY",
            bg=BACKGROUND,
            fg=ACCENT,
            font=self.font_note,
        )
        self.mode_badge.pack(side="right")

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
        self.brightness_label = tk.Label(
            content, text="Dark area —  ·  Brightness —",
            bg=BACKGROUND, fg=ACCENT, font=self.font_note,
        )
        self.brightness_label.pack(anchor="w", pady=(0, 3))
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

        self.sync_status = tk.StringVar(value="Keyboard sync off")
        self.sync_status_label = tk.Label(
            content,
            textvariable=self.sync_status,
            bg=BACKGROUND,
            fg=MUTED,
            font=self.font_note,
            wraplength=370,
            justify="left",
        )
        self.sync_status_label.pack(anchor="w", pady=(3, 0))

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
        self.sync_button = tk.Button(
            controls,
            text="Start sync",
            command=self.toggle_keyboard_sync,
            bg="#245A77",
            fg=TEXT,
            activebackground="#327396",
            activeforeground=TEXT,
            font=self.font_note,
            padx=9,
            pady=4,
            cursor="hand2",
        )
        self.sync_button.pack(side="left", padx=(7, 0))
        tk.Button(
            controls,
            text="Quit",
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
        return f"+{left}+{top}"

    def _overlay_rect(self) -> tuple[int, int, int, int] | None:
        if not self.root.winfo_viewable():
            return None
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
            if not self.paused and (self.keyboard_backend is not None or self.root.winfo_viewable()):
                image = self.capture.grab()
                result = self.analyzer.analyze(
                    image,
                    self._overlay_rect(),
                    coordinate_size=self.source_size,
                )
                self.frame_count += 1
                self.latest_color = result.keyboard_color(self.latest_color)
                self.frame_starts.append(frame_started)
                cutoff = frame_started - 1.0
                while self.frame_starts and self.frame_starts[0] < cutoff:
                    self.frame_starts.popleft()
                actual_fps = 0.0
                if len(self.frame_starts) > 1:
                    elapsed = self.frame_starts[-1] - self.frame_starts[0]
                    if elapsed > 0:
                        actual_fps = (len(self.frame_starts) - 1) / elapsed
                if self.root.winfo_viewable():
                    self._show_result(result, actual_fps)
                self._sync_color(self.latest_color)
        except Exception as error:
            self.status.set(f"Preview error: {type(error).__name__}: {error}")
            self.status_label.configure(fg=ERROR)
            if self.keyboard_backend is not None:
                self._stop_keyboard_sync("Sync stopped because screen capture failed")
            print(f"keyboardsync-preview: {error}", file=sys.stderr)
        finally:
            if not self.closed:
                elapsed = time.perf_counter() - frame_started
                idle = self.paused or (self.keyboard_backend is None and not self.root.winfo_viewable())
                delay_ms = 150 if idle else max(1, round((self.frame_period - elapsed) * 1000))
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
        self.brightness_label.configure(
            text=f"Dark area {result.dark_coverage:.1%}  ·  Brightness {result.brightness:.0%}"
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
            self.status.set("Paused · screen analysis paused")
            if self.keyboard_backend is not None:
                held = self.last_sent_color.hex if self.last_sent_color else "current color"
                self.sync_status.set(f"Paused · last sent {held}")
        else:
            self.status.set("Live screen analysis")
            if self.keyboard_backend is not None:
                self.sync_status.set("Sync active · following selected screen color")
        self.status_label.configure(fg=MUTED)

    def toggle_keyboard_sync(self) -> None:
        if self.keyboard_backend is not None:
            self._stop_keyboard_sync()
            return
        if self.paused:
            self.sync_status.set("Resume screen analysis before starting sync")
            self.sync_status_label.configure(fg=ERROR)
            return

        self.sync_status.set("Connecting to the Legion C195 lighting interface…")
        self.sync_status_label.configure(fg=ACCENT)
        self.root.update_idletasks()
        try:
            # Import/open HID only after the user presses Start sync.
            from keyboardsync.lamp_array import LegionC195LampArray

            self.keyboard_backend = LegionC195LampArray()
        except Exception as error:
            self.keyboard_backend = None
            self.sync_status.set(f"Could not start sync · {str(error)[:78]}")
            self.sync_status_label.configure(fg=ERROR)
            print(f"keyboardsync-preview: could not start sync: {error}", file=sys.stderr)
            return

        self.sync_smoother = ExponentialSmoother(alpha=0.2, deadband=3)
        self.last_sent_color = None
        self.sync_button.configure(
            text="Stop sync",
            bg="#713A45",
            activebackground="#8A4855",
        )
        self.mode_badge.configure(text="SYNC ACTIVE", fg=SUCCESS)
        self.sync_status.set("Waiting for the first screen color")
        self.sync_status_label.configure(fg=SUCCESS)
        if self.latest_color is not None:
            self._sync_color(self.latest_color)

    def _sync_color(self, color: RGB) -> None:
        if self.keyboard_backend is None or self.sync_smoother is None:
            return
        filtered_color = self.sync_smoother.apply((color,))[0]
        try:
            changed = filtered_color != self.last_sent_color
            if changed:
                frame = ZoneFrame(
                    colors=(filtered_color,) * 24,
                    captured_at=datetime.now(timezone.utc),
                )
                self.keyboard_backend.send(frame)
                self.last_sent_color = filtered_color
            reported = self.keyboard_backend.check_output()
            if reported is not None:
                self.last_reported_color = reported
            if changed or reported is not None:
                check = (
                    f"24/24 reported {self.last_reported_color.hex}"
                    if self.last_reported_color else "Checking keyboard…"
                )
                self.sync_status.set(f"Sent {filtered_color.hex} · {check}")
        except Exception as error:
            print(f"keyboardsync-preview: sync failed: {error}", file=sys.stderr)
            self._stop_keyboard_sync(f"Sync stopped · {str(error)[:78]}")

    def _stop_keyboard_sync(self, message: str | None = None) -> None:
        backend = self.keyboard_backend
        self.keyboard_backend = None
        self.sync_smoother = None
        self.last_sent_color = None
        self.last_reported_color = None
        self.sync_button.configure(
            text="Start sync",
            bg="#245A77",
            activebackground="#327396",
        )
        self.mode_badge.configure(text="SCREEN ONLY", fg=ACCENT)

        if backend is None:
            self.sync_status.set(message or "Keyboard sync off")
            self.sync_status_label.configure(fg=ERROR if message else MUTED)
            return
        try:
            backend.close()
        except Exception as error:
            self.sync_status.set(
                f"Could not restore firmware lighting: {type(error).__name__}"
            )
            self.sync_status_label.configure(fg=ERROR)
            print(f"keyboardsync-preview: failed to stop sync: {error}", file=sys.stderr)
            return

        self.sync_status.set(message or "Sync stopped · keyboard control released")
        self.sync_status_label.configure(fg=ERROR if message else SUCCESS)

    def close(self) -> None:
        self.closed = True
        self._stop_keyboard_sync()
        self.root.destroy()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="keyboardsync-preview",
        description=(
            "Preview the dominant screen color; keyboard sync starts only when requested in the UI."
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
            try:
                preview.start()
                run_window(root, "Screen Preview", preview.close)
            finally:
                # Ctrl+C or root.quit() can skip the window close callback.
                if preview.keyboard_backend is not None:
                    preview.keyboard_backend.close()
    except (OSError, RuntimeError, ValueError) as error:
        print(f"keyboardsync-preview: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
