"""Full production story and own-window painted pixels; not a desktop screenshot or native click."""

import ctypes
from ctypes import wintypes
from dataclasses import replace
import json
from pathlib import Path
import sys
import tkinter as tk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from lulu_pet.displays import enable_dpi_awareness
from lulu_pet.pet_window import PetWindow
from lulu_pet.window_styles import _native
from window_surface import painted_surface

enable_dpi_awareness()
root = tk.Tk()
pet = PetWindow(root, ROOT/'assets/lulu')
pet._apply_behavior(replace(pet.preferences.behavior, speech_enabled=True))
report = {'boundary': __doc__}


def capture():
    bubble = pet.speech_window
    if bubble is not None and bubble.visible:
        _, handle, _, _ = _native(bubble.window)
        surface = painted_surface(handle)
        output = ROOT/'runs/lulu-v3.7-20261024/speech-production.png'
        output.parent.mkdir(parents=True, exist_ok=True)
        surface.save(output)
        inner = surface.crop((8, 8, surface.width-8, surface.height-8))
        dark = sum(max(pixel)-min(pixel) < 80 and max(pixel) < 120 for pixel in inner.get_flattened_data())
        user = ctypes.windll.user32
        user.WindowFromPoint.argtypes, user.WindowFromPoint.restype = [wintypes.POINT], wintypes.HWND
        user.GetAncestor.argtypes, user.GetAncestor.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
        point = wintypes.POINT(bubble.window.winfo_rootx()+bubble.window.winfo_width()//2,
                              bubble.window.winfo_rooty()+bubble.window.winfo_height()//2)
        top = user.GetAncestor(user.WindowFromPoint(point), 2)
        report.update(text=pet.speech.text, dark_text_pixels=dark, expected_handle=handle, top_handle=top,
                      painted_surface=str(output), ok=dark>40 and top==handle)
    else:
        report.update(ok=False, reason='Production story did not show a speech surface')
    pet.close()


root.after(150, pet._start_cup_story)
root.after(8500, capture)
root.mainloop()
output = ROOT/'runs/lulu-v3.7-20261024/speech-production.json'
output.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
print(json.dumps(report, indent=2))
raise SystemExit(0 if report['ok'] else 1)
