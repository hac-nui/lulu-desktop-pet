"""Production Tk touch replay with simulated clock/events, not native mouse evidence."""

import argparse
import json
from pathlib import Path
import sys
import tkinter as tk
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageTk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lulu_pet.pet_window import PetWindow


def replay(output, percent):
    output.mkdir(parents=True)
    root = tk.Tk()
    window = PetWindow(root, ROOT / "assets/lulu")
    window._apply_desktop_options(percent, window.display_id, True, False)
    root.update()
    for job in (window.frame_job, window.motion_job, window.state_job):
        root.after_cancel(job)
    errors, phases, frames, selected = [], [], [], []
    root.report_callback_exception = lambda *items: errors.append(str(items))

    def event(x, y):
        return SimpleNamespace(x_root=window.label.winfo_rootx() + round(x * window.render_scale),
                               y_root=window.label.winfo_rooty() + round(y * window.render_scale))

    try:
        for tick in range(210):
            now = 100 + tick / 30
            with patch("lulu_pet.pet_window.time.monotonic", return_value=now):
                if tick == 0:
                    window._on_press(event(96, 75))
                elif tick in (15, 24):
                    window._on_drag(event(100 if tick == 15 else 94, 75))
                elif tick == 54:
                    window._on_release(event(94, 75))
                elif tick in (120, 123):
                    window._on_press(event(96, 91))
                    window._on_release(event(96, 91))
                elif tick == 165:
                    window._on_press(event(96, 91))
                elif tick == 171:
                    moved = event(166, 110)
                    window._on_drag(moved)
                    window._on_release(moved)
                window._advance_state()
                root.after_cancel(window.state_job)
                window._show_current_frame()
            root.update_idletasks()
            frame = ImageTk.getimage(window.display_frame).convert("RGBA")
            box = frame.getchannel("A").getbbox()
            if not box or min(box[:2]) <= 0 or box[2] >= frame.width or box[3] >= frame.height:
                errors.append(f"Blank/clipped frame {tick}: {box}")
            token = window.animator.dense_token
            name = token[0] if token else window.companion.action.value
            canvas = Image.new("RGB", (frame.width * 2, frame.height + 25), "white")
            canvas.paste(Image.new("RGB", (frame.width, frame.height + 25), "#202326"), (frame.width, 0))
            canvas.paste(frame, (0, 25), frame)
            canvas.paste(frame, (frame.width, 25), frame)
            ImageDraw.Draw(canvas).text((5, 5), f"{name} {tick/30:.2f}s", fill="#29363c")
            if not phases or phases[-1]["clip"] != name:
                phases.append({"clip": name, "time": round(tick/30, 3)})
                canvas.save(output / f"{len(phases):02d}-{name}.png")
            if tick in (0, 18, 42, 60, 72, 84, 100, 130, 138, 155):
                selected.append(canvas)
            if tick % 2 == 0:
                frames.append(canvas)
        frames[0].save(output / "preview.gif", save_all=True, append_images=frames[1:], duration=67, loop=0, optimize=False)
        sheet = Image.new("RGB", (frames[0].width * 5, frames[0].height * 2), "#edf2f4")
        for index, frame in enumerate(selected):
            sheet.paste(frame, (index % 5 * frame.width, index // 5 * frame.height))
        sheet.save(output / "contact.png")
        names = {item["clip"] for item in phases}
        report = {"percent": percent, "phases": phases, "errors": errors,
                  "drag_released": window.drag_offset is None and window.label.grab_current() is None}
        report["ok"] = not errors and report["drag_released"] and {"touch-relax-enter", "touch-relax-hold", "touch-nuzzle", "touch-boop"} <= names
        return report
    finally:
        window.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    cases = [replay(args.output / str(percent), percent) for percent in (60, 100, 140)]
    report = {"boundary": __doc__, "cases": cases, "ok": all(case["ok"] for case in cases)}
    (args.output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
