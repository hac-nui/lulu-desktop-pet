"""Read current-session availability only; no app titles, input hooks, or screen capture.

Win32 references: OpenInputDesktop, GetUserObjectInformationW and
WTSQuerySessionInformationW(WTSConnectState), Microsoft Learn.
"""

import ctypes
from ctypes import wintypes
import sys
from functools import lru_cache


@lru_cache(maxsize=1)
def _native_apis():
    user = ctypes.WinDLL("user32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    wts = ctypes.WinDLL("wtsapi32", use_last_error=True)
    wts.WTSQuerySessionInformationW.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_int,
                                               ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.DWORD)]
    wts.WTSQuerySessionInformationW.restype = wintypes.BOOL
    wts.WTSFreeMemory.argtypes = [ctypes.c_void_p]
    wts.WTSFreeMemory.restype = None
    user.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    user.OpenInputDesktop.restype = wintypes.HANDLE
    user.CloseDesktop.argtypes = [wintypes.HANDLE]
    user.CloseDesktop.restype = wintypes.BOOL
    user.GetThreadDesktop.argtypes = [wintypes.DWORD]
    user.GetThreadDesktop.restype = wintypes.HANDLE
    kernel.GetCurrentThreadId.restype = wintypes.DWORD
    user.GetUserObjectInformationW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                              ctypes.POINTER(wintypes.DWORD)]
    user.GetUserObjectInformationW.restype = wintypes.BOOL
    return user, kernel, wts


def desktop_available():
    if sys.platform == "darwin":
        from Quartz import CGSessionCopyCurrentDictionary

        session = CGSessionCopyCurrentDictionary()
        return bool(session and session.get("kCGSSessionOnConsoleKey")
                    and session.get("kCGSessionLoginDoneKey") and not session.get("CGSSessionScreenIsLocked"))
    if sys.platform != "win32":
        return True
    user, kernel, wts = _native_apis()
    buffer, size = ctypes.c_void_p(), wintypes.DWORD()
    if wts.WTSQuerySessionInformationW(None, 0xFFFFFFFF, 8, ctypes.byref(buffer), ctypes.byref(size)):
        try:
            if not buffer or size.value < ctypes.sizeof(ctypes.c_int):
                return False
            if ctypes.cast(buffer, ctypes.POINTER(ctypes.c_int)).contents.value != 0:
                return False
        finally:
            if buffer:
                wts.WTSFreeMemory(buffer)
    # WTS may be unavailable on a console with Remote Desktop Services disabled.

    def name(handle):
        needed = wintypes.DWORD()
        user.GetUserObjectInformationW(handle, 2, None, 0, ctypes.byref(needed))
        if not 0 < needed.value <= 65536:
            return None
        value = ctypes.create_unicode_buffer(needed.value // ctypes.sizeof(ctypes.c_wchar) + 1)
        if not user.GetUserObjectInformationW(handle, 2, value, ctypes.sizeof(value), ctypes.byref(needed)):
            return None
        return value.value.casefold()

    input_desktop = user.OpenInputDesktop(0, False, 1)
    if not input_desktop:
        return False
    try:
        active = name(input_desktop)
        own = name(user.GetThreadDesktop(kernel.GetCurrentThreadId()))
        return active is not None and active == own
    finally:
        user.CloseDesktop(input_desktop)


class SessionPresence:
    def __init__(self, probe=None):
        self.probe = probe or desktop_available
        self.next_check = float("-inf")
        self.value = True

    def available(self, now):
        if now >= self.next_check:
            try:
                self.value = bool(self.probe())
            except (OSError, AttributeError):
                self.value = False
            self.next_check = now + 2
        return self.value
