"""Mapped production-player dance replays with simulated time, not desktop recordings."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tkinter as tk
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageTk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lulu_pet.companion import Action
from lulu_pet.displays import Display, DesktopRegion, Rect
from lulu_pet.pet_window import PetWindow


def replay(output, count, percent, interactive):
    output.mkdir(parents=True)
    root = tk.Tk()
    region = DesktopRegion((Display("qa", Rect(0, 0, 1600, 1000), Rect(0, 0, 1600, 1000), 1, True),))
    window = PetWindow(root, ROOT / "assets/lulu", display_provider=lambda: region)
    window._apply_desktop_options(percent, "qa", True, False)
    root.update()
    for job in (window.frame_job, window.state_job, window.motion_job):
        root.after_cancel(job)
    window.dance_count = count
    errors, frames, phases, distinct = [], [], [], set()
    root.report_callback_exception = lambda *items: errors.append(str(items))
    bounds = []
    try:
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100):
            window._play_from_menu(Action.DANCE)
        session = window.dance_session
        origin = root.winfo_x(), root.winfo_y()
        for tick in range(340):
            now = 100 + tick / 30
            with patch("lulu_pet.pet_window.time.monotonic", return_value=now):
                if interactive and tick == 50:
                    event = SimpleNamespace(x_root=window.label.winfo_rootx() + round(112 * window.render_scale),
                                            y_root=window.label.winfo_rooty() + round(150 * window.render_scale))
                    window._on_press(event)
                    window._on_release(event)
                window._show_current_frame()
            root.update_idletasks()
            image = ImageTk.getimage(window.display_frame).convert("RGBA")
            box = image.getchannel("A").getbbox()
            if not box or box[0] <= 0 or box[1] <= 0 or box[2] >= image.width or box[3] >= image.height:
                errors.append(f"Blank or clipped frame {tick}: {box}")
            token = window.animator.dense_token
            name = token[0] if token else window.companion.action.value
            if name in {"dance-routine", "dance-routine-clap"} and box:
                bounds.append(box[3] / window.render_scale)
            distinct.add(hashlib.sha256(image.tobytes()).hexdigest())
            canvas = Image.new("RGB", (image.width * 2, image.height + 28), "white")
            canvas.paste(Image.new("RGB", (image.width, image.height + 28), "#202326"), (image.width, 0))
            canvas.paste(image, (0, 28), image)
            canvas.paste(image, (image.width, 28), image)
            ImageDraw.Draw(canvas).text((5, 5), f"{name} {now-100:.2f}s / {percent}%", fill="#29363c")
            if not phases or phases[-1]["clip"] != name:
                phases.append({"clip": name, "at": round(now - 100, 3)})
                canvas.save(output / f"{len(phases):02d}-{name}.png")
            if tick % 2 == 0:
                frames.append(canvas)
            if not session.active:
                break
        frames[0].save(output / "preview.gif", save_all=True, append_images=frames[1:], duration=67, loop=0, optimize=False)
        report = {"phases": phases, "errors": errors, "duration": session.finished_at - session.started_at,
                  "sole_bbox_bottom_range": [min(bounds), max(bounds)] if bounds else None,
                  "distinct_frames": len(distinct),
                  "home_unchanged": origin == (root.winfo_x(), root.winfo_y()), "hat": count % 5 == 4,
                  "interactive": interactive, "simulation_fps": 30, "gif_sample_fps": 15}
        names = {item["clip"] for item in phases}
        report["ok"] = (not errors and not session.active and 5 <= report["duration"] <= 8.1
                        and bounds and 181 <= min(bounds) <= max(bounds) <= 195
                        and len(distinct) >= 60 and report["home_unchanged"]
                        and "dance-outro" in names and (not interactive or "dance-routine-clap" in names)
                        and (not report["hat"] or "balance" in names))
        (output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return report
    finally:
        window.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    args.output.mkdir(parents=True)
    cases = {}
    for name, count, percent, interactive in (("basic", 0, 100, False), ("hat", 4, 140, False),
                                             ("responding", 1, 60, True)):
        cases[name] = replay(args.output / name, count, percent, interactive)
    report = {"boundary": __doc__, "cases": cases, "ok": all(case["ok"] for case in cases.values())}
    (args.output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
