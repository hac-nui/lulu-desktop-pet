"""Desktop input and overlay styles for this process's own Tk windows."""

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from functools import lru_cache
import logging
import os
import sys
import tkinter as tk

from lulu_pet.movement import Point


TRANSPARENT = 0x20
NOACTIVATE = 0x08000000
LAYERED = 0x80000
LOGGER = logging.getLogger(__name__)
MACOS = sys.platform == "darwin"
CONTEXT_BUTTON = "<Button-2>" if MACOS and tk.TkVersion < 9 else "<Button-3>"
UI_FONT = "PingFang SC" if MACOS else "Microsoft YaHei UI"


def overlay_background(window, color):
    if MACOS:
        from lulu_pet.macos import overlay_style

        window.wm_attributes("-transparent", True)
        overlay_style(window)
        color = "systemTransparent"
    else:
        window.wm_attributes("-transparentcolor", color)
    window.configure(background=color)
    return color


def sprite_label(window, **options):
    if MACOS:
        from lulu_pet.macos import SpriteLabel

        return SpriteLabel(window, **options)
    return tk.Label(window, **options)


def set_tool_window(window, enabled=True):
    if not MACOS:
        window.wm_attributes("-toolwindow", enabled)


def bind_context_menu(widget, callback):
    widget.bind(CONTEXT_BUTTON, callback)
    if MACOS:
        def context(event):
            callback(event)
            return "break"

        widget.bind("<Control-Button-1>", context)


def forward_overlay_close(window, root):
    """Route native close requests for a borderless child to the app."""
    close = root.protocol("WM_DELETE_WINDOW")
    if close:
        window.protocol("WM_DELETE_WINDOW", close)


@dataclass(frozen=True)
class NativeMouseState:
    point: Point
    primary_down: bool
    foreground: int
    capture: int | None


@lru_cache(maxsize=1)
def _mouse_api():
    user = ctypes.WinDLL("user32", use_last_error=True)
    user.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    user.GetCursorPos.restype = wintypes.BOOL
    user.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user.GetAsyncKeyState.restype = ctypes.c_short
    user.GetSystemMetrics.argtypes = [ctypes.c_int]
    user.GetSystemMetrics.restype = ctypes.c_int
    user.GetForegroundWindow.argtypes = []
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetCapture.argtypes = []
    user.GetCapture.restype = wintypes.HWND
    return user


def desktop_pointer(root) -> Point | None:
    """Read one desktop-coordinate sample without relying on mouse messages."""
    if os.name != "nt":
        return Point(*root.winfo_pointerxy())
    point = wintypes.POINT()
    if not _mouse_api().GetCursorPos(ctypes.byref(point)):
        return None
    return Point(point.x, point.y)


def native_mouse_state() -> NativeMouseState | None:
    """Read the pointer only while the caller owns a drag on this desktop."""
    if MACOS:
        from AppKit import NSEvent, NSWorkspace
        from Quartz import CGEventCreate, CGEventGetLocation

        front = NSWorkspace.sharedWorkspace().frontmostApplication()
        if front is None:
            return None
        point = CGEventGetLocation(CGEventCreate(None))
        return NativeMouseState(Point(round(point.x), round(point.y)),
                                bool(NSEvent.pressedMouseButtons() & 1), front.processIdentifier(), None)
    user = _mouse_api()
    point = wintypes.POINT()
    foreground = user.GetForegroundWindow()
    if not user.GetCursorPos(ctypes.byref(point)):
        return None
    # SM_SWAPBUTTON selects the physical button corresponding to Tk's logical button 1.
    primary = 0x02 if user.GetSystemMetrics(23) else 0x01
    return NativeMouseState(Point(point.x, point.y), user.GetAsyncKeyState(primary) < 0,
                            foreground or 0, user.GetCapture())


def _native(root, *, flush=True):
    if os.name != "nt":
        raise OSError("Click-through requires Windows")
    if flush:
        root.update_idletasks()
    user = ctypes.WinDLL("user32", use_last_error=True)
    user.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    user.GetAncestor.restype = wintypes.HWND
    handle = user.GetAncestor(root.winfo_id(), 2)
    pid = wintypes.DWORD()
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowThreadProcessId(handle, ctypes.byref(pid))
    if not handle or pid.value != os.getpid():
        raise OSError("Refusing to alter a window outside this process")
    getter = user.GetWindowLongPtrW if ctypes.sizeof(ctypes.c_void_p) == 8 else user.GetWindowLongW
    setter = user.SetWindowLongPtrW if ctypes.sizeof(ctypes.c_void_p) == 8 else user.SetWindowLongW
    getter.argtypes, getter.restype = [wintypes.HWND, ctypes.c_int], ctypes.c_ssize_t
    setter.argtypes, setter.restype = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t], ctypes.c_ssize_t
    return user, handle, getter, setter


def extended_style(root):
    _, handle, getter, _ = _native(root)
    return getter(handle, -20)


def set_noactivate(root):
    """Let an owned overlay receive clicks without stealing keyboard focus."""
    if MACOS:
        from lulu_pet.macos import overlay_style

        overlay_style(root)
        return
    user, handle, getter, setter = _native(root)
    wanted = getter(handle, -20) | NOACTIVATE
    ctypes.set_last_error(0)
    if not setter(handle, -20, wanted) and ctypes.get_last_error():
        raise ctypes.WinError(ctypes.get_last_error())
    if not getter(handle, -20) & NOACTIVATE:
        raise OSError("Reminder activation style readback mismatch")
    return user, handle


def own_overlay_window(window, root):
    """Keep an overlay above its own pet in the native Z order."""
    if os.name != "nt":
        return
    user, hwnd, _, setter = _native(window)
    _, owner, _, _ = _native(root)
    user.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
    user.GetWindow.restype = wintypes.HWND
    if user.GetWindow(hwnd, 4) != owner:  # GW_OWNER
        ctypes.set_last_error(0)
        if not setter(hwnd, -8, owner) and ctypes.get_last_error():  # GWLP_HWNDPARENT
            raise ctypes.WinError(ctypes.get_last_error())
        if user.GetWindow(hwnd, 4) != owner:
            raise OSError("Overlay owner readback mismatch")


def noactivate_on_hit(root, widget, matches):
    """Let a matched widget pixel receive the click without activating Tk."""
    if MACOS:
        # The Aqua pet is already an override-redirect window that cannot become key.
        return True
    user, hwnd, _, _ = _native(root, flush=False)
    client = widget.winfo_id()
    screen_to_client = user.ScreenToClient
    screen_to_client.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    screen_to_client.restype = wintypes.BOOL
    mouse = _mouse_api()
    controls = ctypes.WinDLL("comctl32", use_last_error=True)
    result = ctypes.c_ssize_t
    proc_type = ctypes.WINFUNCTYPE(result, wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                                  wintypes.LPARAM, ctypes.c_size_t, ctypes.c_size_t)
    install = controls.SetWindowSubclass
    install.argtypes = [wintypes.HWND, proc_type, ctypes.c_size_t, ctypes.c_size_t]
    install.restype = wintypes.BOOL
    remove = controls.RemoveWindowSubclass
    remove.argtypes = [wintypes.HWND, proc_type, ctypes.c_size_t]
    remove.restype = wintypes.BOOL
    forward = controls.DefSubclassProc
    forward.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    forward.restype = result

    @proc_type
    def proc(window, message, wparam, lparam, subclass, _):
        if message == 0x0021:  # WM_MOUSEACTIVATE
            # Tk can dispatch this while Tcl_DoOneEvent owns the thread state.
            # Neither coordinate conversion nor matches may call Tcl here.
            try:
                point = wintypes.POINT()
                if (mouse.GetCursorPos(ctypes.byref(point))
                        and screen_to_client(client, ctypes.byref(point))
                        and matches(point.x, point.y)):
                    return 3  # MA_NOACTIVATE, with the click still delivered.
            except Exception:
                LOGGER.exception("Could not route mouse activation for the gift")
        elif message == 0x0082:  # WM_NCDESTROY
            remove(window, proc, subclass)
        return forward(window, message, wparam, lparam)

    if not install(hwnd, proc, 1, 0):
        raise OSError("Could not install the gift's mouse activation handler")
    return proc


def noactivate_mover(root):
    """Build a position-only move for the overlay's own wrapper window."""
    if MACOS:
        set_noactivate(root)

        def move(left: int, top: int) -> None:
            root.geometry(f"+{left}+{top}")

        return move
    user, handle = set_noactivate(root)
    user.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user.SetWindowPos.restype = wintypes.BOOL

    def move(left: int, top: int) -> None:
        # NOSIZE | NOZORDER | NOACTIVATE | NOOWNERZORDER
        if not user.SetWindowPos(handle, None, left, top, 0, 0, 0x0215):
            raise ctypes.WinError(ctypes.get_last_error())

    return move


def show_noactivate(root):
    """Raise this process's visible overlay without activating its owner."""
    set_noactivate(root)
    if MACOS:
        root.lift()
        return
    user, handle, _, _ = _native(root)
    user.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, ctypes.c_int, wintypes.UINT]
    if not user.SetWindowPos(handle, -1, 0, 0, 0, 0, 0x53):
        raise ctypes.WinError(ctypes.get_last_error())


def repaint_overlay(window):
    """Flush layout and paint every child of an owned overlay synchronously."""
    window.update_idletasks()
    if MACOS:
        return
    user, handle, _, _ = _native(window, flush=False)
    user.RedrawWindow.argtypes = [wintypes.HWND, ctypes.c_void_p, wintypes.HRGN, wintypes.UINT]
    user.RedrawWindow.restype = wintypes.BOOL
    # INVALIDATE | ERASE | ALLCHILDREN | UPDATENOW
    if not user.RedrawWindow(handle, None, None, 0x185):
        raise ctypes.WinError(ctypes.get_last_error())
    window.update_idletasks()


def set_passthrough(root, enabled, *, stable_layer=False):
    if MACOS:
        from lulu_pet.macos import overlay_style

        overlay_style(root, passthrough=enabled)
        return
    user, handle, getter, setter = _native(root)
    style = getter(handle, -20)
    mask = TRANSPARENT | NOACTIVATE | LAYERED
    if stable_layer:
        wanted = style | LAYERED | NOACTIVATE
        wanted = wanted | TRANSPARENT if enabled else wanted & ~TRANSPARENT
    elif enabled:
        if not hasattr(root, "_lulu_original_input_style"):
            root._lulu_original_input_style = style & mask
        wanted = style | mask
    else:
        wanted = (style & ~mask) | getattr(root, "_lulu_original_input_style", style & mask)
    if style != wanted:
        ctypes.set_last_error(0)
        if not setter(handle, -20, wanted) and ctypes.get_last_error():
            raise ctypes.WinError(ctypes.get_last_error())
    if wanted & LAYERED and not style & LAYERED:
        # Tk initialized windows that already use a color key or alpha.
        # A newly layered, opaque card needs its own compositor attributes.
        user.SetLayeredWindowAttributes.argtypes = [wintypes.HWND, wintypes.COLORREF,
                                                   ctypes.c_ubyte, wintypes.DWORD]
        user.SetLayeredWindowAttributes.restype = wintypes.BOOL
        if not user.SetLayeredWindowAttributes(handle, 0, 255, 2):  # LWA_ALPHA
            error = ctypes.get_last_error()
            setter(handle, -20, style)
            raise ctypes.WinError(error)
    user.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, ctypes.c_int, wintypes.UINT]
    # Retain the existing painted surface when toggling hit testing alone.
    flags = 0x17 if stable_layer else 0x37
    if not user.SetWindowPos(handle, 0, 0, 0, 0, 0, flags):
        raise ctypes.WinError(ctypes.get_last_error())
    if getter(handle, -20) & mask != wanted & mask:
        raise OSError("Click-through style readback mismatch")
    if not enabled and hasattr(root, "_lulu_original_input_style"):
        del root._lulu_original_input_style

