"""Mapped production NestWindow/PetWindow replay, not desktop capture or native input."""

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
from lulu_pet.movement import Point
from lulu_pet.pet_window import PetWindow
from lulu_pet.companion import Action
from lulu_pet.window_styles import extended_style, TRANSPARENT


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--percent", type=int, default=100)
    parser.add_argument("--color", choices=("mint", "blue", "pink"), default="mint")
    parser.add_argument("--rest-seconds", type=int, default=35)
    parser.add_argument("--wake-at", type=float)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Use a fresh replay directory")
    args.output.mkdir(parents=True)
    root = tk.Tk()
    window = PetWindow(root, ROOT / "assets/lulu")
    window._apply_desktop_options(args.percent, window.display_id, True, False)
    window._change_nest_color(args.color)
    root.geometry("+400+360")
    root.update()
    for job in (window.frame_job, window.motion_job, window.state_job):
        root.after_cancel(job)
    errors, frames, phases, clips = [], [], [], []
    root.report_callback_exception = lambda *error: errors.append(str(error))
    try:
        with patch("lulu_pet.pet_window.time.monotonic", return_value=99):
            window._set_nest()
            point = SimpleNamespace(x_root=window.label.winfo_rootx() + round(112*window.render_scale),
                                    y_root=window.label.winfo_rooty() + round(160*window.render_scale))
            window._on_press(point)
        moved = SimpleNamespace(x_root=point.x_root + 250, y_root=point.y_root)
        with patch("lulu_pet.pet_window.time.monotonic", return_value=99.2):
            window._on_drag(moved)
            window._on_release(moved)
        root.update_idletasks()
        home = window.home_position
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100):
            window._rest_from_menu()
            window.nest_sleep_seconds = args.rest_seconds
        seated = False
        woke = False
        wake_position = None
        for tick in range((args.rest_seconds + 15)*30):
            now = 100 + tick / 30
            with patch("lulu_pet.pet_window.time.monotonic", return_value=now):
                if (args.wake_at is not None and not woke and window.nest_phase == "resting"
                        and now-window.companion.started_at >= args.wake_at):
                    point = SimpleNamespace(x_root=window.label.winfo_rootx()+round(96*window.render_scale),
                                            y_root=window.label.winfo_rooty()+round(103*window.render_scale))
                    window._on_press(point)
                    window._on_release(point)
                    woke = True
                    wake_position = Point(root.winfo_x(), root.winfo_y())
                if tick % 3 == 0:
                    window._advance_state()
                    root.after_cancel(window.state_job)
                window._advance_motion()
                root.after_cancel(window.motion_job)
                window._advance_frame()
                root.after_cancel(window.frame_job)
            root.update_idletasks()
            phase = window.nest_phase or "idle"
            seated |= window.nest_phase == "resting" and window.animator.sleep_family == "nest"
            canvas = Image.new("RGB", (round(350+192*window.render_scale), round(120+208*window.render_scale)), "#edf2f4")
            cushion = window.nest_window
            if cushion and cushion.visible:
                image = ImageTk.getimage(cushion.image).convert("RGBA")
                canvas.paste(image, (cushion.window.winfo_rootx() - 350, cushion.window.winfo_rooty() - 330 + 20), image)
            image = ImageTk.getimage(window.display_frame).convert("RGBA")
            x, y = root.winfo_x() - 350, root.winfo_y() - 330 + 20
            box = image.getchannel("A").point(lambda a: 255 if a >= 48 else 0).getbbox()
            if not box or box[0] <= 0 or box[1] <= 0 or box[2] >= image.width or box[3] >= image.height:
                errors.append(f"{phase}@{now}: empty or clipped actor")
            if not (0 <= x and x + image.width <= canvas.width and 0 <= y and y + image.height <= canvas.height):
                errors.append(f"{phase}@{now}: actor outside viewport")
            canvas.paste(image, (x, y), image)
            token = window.animator.dense_token
            if token and (not clips or clips[-1] != token[0]):
                clips.append(token[0])
            if token and token[0] in {"nest-settle", "nest-doze"} and token[1] in {25, 45}:
                canvas.save(args.output / f"{token[0]}-{token[1]}.png")
            ImageDraw.Draw(canvas).text((8, 4), f"{phase} / {window.companion.action.value} / {now-100:.2f}s", fill="#26363b")
            if not phases or phases[-1]["phase"] != phase:
                phases.append({"phase": phase, "at": round(now - 100, 3), "position": [root.winfo_x(), root.winfo_y()]})
                canvas.save(args.output / (phase + ".png"))
            if phase == "resting" and now - window.companion.started_at > 1:
                canvas.save(args.output / "seated.png") if not (args.output / "seated.png").exists() else None
            if tick % 3 == 0:
                frames.append(canvas)
            if phase == "idle" and tick > 30 and window.companion.action == Action.NONE:
                break
        frames[0].save(args.output / "nest-trip.gif", save_all=True, append_images=frames[1:], duration=100, loop=0, optimize=False)
        style_ready = bool(window.nest_window and extended_style(window.nest_window.window) & TRANSPARENT)
        report = {"boundary": __doc__, "phases": phases, "clips": clips, "errors": errors, "seated": seated,
                  "percent": args.percent, "color": args.color, "woke": woke,
                  "cushion_style_passthrough": style_ready, "home_unchanged": window.home_position == home,
                  "returned": abs(root.winfo_x() - home.x) <= 2 and abs(root.winfo_y() - home.y) <= 2,
                  "simulation_fps": 30, "gif_sample_fps": 10}
        report["ok"] = (not errors and seated and style_ready and report["home_unchanged"] and report["returned"]
                        and {"going", "resting", "returning", "idle"} <= {item["phase"] for item in phases})
        if args.wake_at is not None:
            report["stayed_after_manual_touch"] = (wake_position is not None and abs(root.winfo_x()-wake_position.x) <= 2
                                                   and abs(root.winfo_y()-wake_position.y) <= 2)
            report["ok"] = (not errors and seated and style_ready and report["home_unchanged"] and woke
                            and report["stayed_after_manual_touch"] and window.companion.action == Action.NONE
                            and "nest-wake" in clips)
        report["ok"] &= "nest-settle" in clips
        if args.wake_at is None and args.rest_seconds >= 31:
            report["ok"] &= "nest-doze" in clips
        (args.output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2))
        return 0 if report["ok"] else 1
    finally:
        window.close()


if __name__ == "__main__":
    raise SystemExit(main())
