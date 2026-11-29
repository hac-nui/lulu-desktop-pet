"""Inspect this test process's own production speech window; no input injection."""

import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import sys
import tkinter as tk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from lulu_pet.displays import Rect, enable_dpi_awareness
from lulu_pet.speech import SpeechBubble
from lulu_pet.window_styles import _native
from window_surface import painted_surface

enable_dpi_awareness()
root = tk.Tk()
root.title('Lulu speech surface probe')
root.geometry('288x312+650+360')
root.update()
bubble = SpeechBubble(root, lambda: None)
bubble.show('\u8fd9\u4e0b\u7a33\u7a33\u7684\u3002', Rect(0, 0, 1920, 1080))
u = ctypes.windll.user32
u.WindowFromPoint.argtypes = [wintypes.POINT]
u.WindowFromPoint.restype = wintypes.HWND
u.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
u.GetAncestor.restype = wintypes.HWND
u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
report = {'boundary': __doc__, 'samples': []}


def inspect():
    root.update_idletasks()
    _, handle, getter, _ = _native(bubble.window)
    rect = wintypes.RECT()
    u.GetWindowRect(handle, ctypes.byref(rect))
    hit = u.WindowFromPoint(wintypes.POINT((rect.left+rect.right)//2, (rect.top+rect.bottom)//2))
    hit_root = u.GetAncestor(hit, 2)
    report['samples'].append({'visible': bool(u.IsWindowVisible(handle)),
        'expected_handle': handle, 'actual_top_handle': hit_root,
        'rect': [rect.left, rect.top, rect.right, rect.bottom],
        'style': getter(handle, -16), 'extended_style': getter(handle, -20),
        'label_text': bubble.label.cget('text'), 'topmost_at_center': handle == hit_root})


def finish():
    inspect()
    _, handle, _, _ = _native(bubble.window)
    surface = painted_surface(handle)
    output = ROOT / 'runs/lulu-v3.7-20261024/speech-before.png'
    output.parent.mkdir(parents=True, exist_ok=True)
    surface.save(output)
    report['painted_surface'] = str(output)
    report['ok'] = all(s['topmost_at_center'] for s in report['samples'])
    print(json.dumps(report, indent=2))
    bubble.close()
    root.destroy()


root.after(250, inspect)
root.after(750, inspect)
root.after(1250, finish)
root.mainloop()
raise SystemExit(0 if report['ok'] else 1)
