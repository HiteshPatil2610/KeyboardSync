"""Per-session coordination for the two Windows lighting apps."""

import ctypes
from ctypes import wintypes


class Instance:
    """A named auto-reset event lets another launch request the original window."""

    def __init__(self, name):
        api = ctypes.WinDLL("kernel32", use_last_error=True)
        api.CreateEventW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
        api.CreateEventW.restype = wintypes.HANDLE
        api.SetEvent.argtypes = api.CloseHandle.argtypes = (wintypes.HANDLE,)
        api.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        api.WaitForSingleObject.restype = wintypes.DWORD
        self.api = api
        ctypes.set_last_error(0)
        self.handle = api.CreateEventW(None, False, False, "Local\\KeyboardSync." + name)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        self.exists = ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS

    def request_show(self):
        if not self.api.SetEvent(self.handle):
            raise ctypes.WinError(ctypes.get_last_error())

    def requested(self):
        return self.api.WaitForSingleObject(self.handle, 0) == 0

    def close(self):
        self.api.CloseHandle(self.handle)
