"""Fast Windows capture scaled to a small preview image using GDI."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import sys
from typing import Any

from PIL import Image


class _BitmapInfoHeader(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _RgbQuad(ctypes.Structure):
    _fields_ = [
        ("rgbBlue", wintypes.BYTE),
        ("rgbGreen", wintypes.BYTE),
        ("rgbRed", wintypes.BYTE),
        ("rgbReserved", wintypes.BYTE),
    ]


class _BitmapInfo(ctypes.Structure):
    _fields_ = [("bmiHeader", _BitmapInfoHeader), ("bmiColors", _RgbQuad * 1)]


class GdiPreviewCapture:
    """Sample a full monitor directly into a small RGB image.

    GDI scales the whole monitor to the preview dimensions before returning
    pixels. This avoids copying and converting every full-resolution pixel for
    each color-preview frame.
    """

    def __init__(
        self,
        monitor: dict[str, Any],
        sample_size: tuple[int, int] = (64, 36),
    ) -> None:
        if sys.platform != "win32":
            raise RuntimeError("GDI preview capture is only available on Windows")
        if min(sample_size) < 1:
            raise ValueError("sample_size values must be positive")
        self.monitor = monitor
        self.sample_size = sample_size
        self._user32: Any = None
        self._gdi32: Any = None
        self._screen_dc: Any = None
        self._memory_dc: Any = None
        self._bitmap: Any = None
        self._previous_bitmap: Any = None
        self._buffer: Any = None

    def __enter__(self) -> GdiPreviewCapture:
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
        self._set_signatures()

        try:
            self._screen_dc = self._user32.GetDC(None)
            if not self._screen_dc:
                raise self._windows_error("Could not open the desktop capture surface")
            self._memory_dc = self._gdi32.CreateCompatibleDC(self._screen_dc)
            if not self._memory_dc:
                raise self._windows_error("Could not create the preview capture surface")

            width, height = self.sample_size
            bitmap_info = _BitmapInfo()
            bitmap_info.bmiHeader.biSize = ctypes.sizeof(_BitmapInfoHeader)
            bitmap_info.bmiHeader.biWidth = width
            bitmap_info.bmiHeader.biHeight = -height  # top-down pixel rows
            bitmap_info.bmiHeader.biPlanes = 1
            bitmap_info.bmiHeader.biBitCount = 32
            bitmap_info.bmiHeader.biCompression = 0  # BI_RGB
            bitmap_info.bmiHeader.biSizeImage = width * height * 4

            bits = ctypes.c_void_p()
            self._bitmap = self._gdi32.CreateDIBSection(
                self._screen_dc,
                ctypes.byref(bitmap_info),
                0,  # DIB_RGB_COLORS
                ctypes.byref(bits),
                None,
                0,
            )
            if not self._bitmap or not bits.value:
                raise self._windows_error("Could not allocate the preview pixel buffer")
            self._previous_bitmap = self._gdi32.SelectObject(
                self._memory_dc,
                self._bitmap,
            )
            if not self._previous_bitmap:
                raise self._windows_error("Could not select the preview pixel buffer")

            # COLORONCOLOR samples the full source rectangle quickly. The
            # uniform grid is sufficient for broad screen-color regions.
            if not self._gdi32.SetStretchBltMode(self._memory_dc, 3):
                raise self._windows_error("Could not set the screen sampling mode")
            self._buffer = (ctypes.c_ubyte * (width * height * 4)).from_address(
                bits.value
            )
        except Exception:
            self.close()
            raise
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def grab(self) -> Image.Image:
        if self._memory_dc is None or self._screen_dc is None or self._buffer is None:
            raise RuntimeError("Use GdiPreviewCapture as a context manager")

        width, height = self.sample_size
        copied = self._gdi32.StretchBlt(
            self._memory_dc,
            0,
            0,
            width,
            height,
            self._screen_dc,
            self.monitor["left"],
            self.monitor["top"],
            self.monitor["width"],
            self.monitor["height"],
            0x00CC0020,  # SRCCOPY
        )
        if not copied:
            raise self._windows_error("Could not capture the monitor")

        return Image.frombytes(
            "RGB",
            self.sample_size,
            bytes(self._buffer),
            "raw",
            "BGRX",
        )

    def close(self) -> None:
        if self._gdi32 is not None:
            if self._memory_dc and self._previous_bitmap:
                self._gdi32.SelectObject(self._memory_dc, self._previous_bitmap)
            if self._bitmap:
                self._gdi32.DeleteObject(self._bitmap)
            if self._memory_dc:
                self._gdi32.DeleteDC(self._memory_dc)
        if self._screen_dc and self._user32 is not None:
            self._user32.ReleaseDC(None, self._screen_dc)

        self._screen_dc = None
        self._memory_dc = None
        self._bitmap = None
        self._previous_bitmap = None
        self._buffer = None

    def _set_signatures(self) -> None:
        self._user32.GetDC.argtypes = (wintypes.HWND,)
        self._user32.GetDC.restype = wintypes.HDC
        self._user32.ReleaseDC.argtypes = (wintypes.HWND, wintypes.HDC)
        self._user32.ReleaseDC.restype = ctypes.c_int

        self._gdi32.CreateCompatibleDC.argtypes = (wintypes.HDC,)
        self._gdi32.CreateCompatibleDC.restype = wintypes.HDC
        self._gdi32.DeleteDC.argtypes = (wintypes.HDC,)
        self._gdi32.DeleteDC.restype = wintypes.BOOL
        self._gdi32.CreateDIBSection.argtypes = (
            wintypes.HDC,
            ctypes.POINTER(_BitmapInfo),
            wintypes.UINT,
            ctypes.POINTER(ctypes.c_void_p),
            wintypes.HANDLE,
            wintypes.DWORD,
        )
        self._gdi32.CreateDIBSection.restype = wintypes.HBITMAP
        self._gdi32.SelectObject.argtypes = (wintypes.HDC, wintypes.HGDIOBJ)
        self._gdi32.SelectObject.restype = wintypes.HGDIOBJ
        self._gdi32.DeleteObject.argtypes = (wintypes.HGDIOBJ,)
        self._gdi32.DeleteObject.restype = wintypes.BOOL
        self._gdi32.SetStretchBltMode.argtypes = (wintypes.HDC, ctypes.c_int)
        self._gdi32.SetStretchBltMode.restype = ctypes.c_int
        self._gdi32.StretchBlt.argtypes = (
            wintypes.HDC,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.HDC,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.DWORD,
        )
        self._gdi32.StretchBlt.restype = wintypes.BOOL

    @staticmethod
    def _windows_error(message: str) -> OSError:
        code = ctypes.get_last_error()
        if code:
            return OSError(code, f"{message}: {ctypes.FormatError(code).strip()}")
        return OSError(message)
