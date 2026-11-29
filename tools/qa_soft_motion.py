"""Production-renderer previews and real Tk presentation timing, not a desktop recording."""

import argparse
from dataclasses import replace
import hashlib
import json
from math import sin
from pathlib import Path
import statistics
import sys
import time
import tkinter as tk
from types import SimpleNamespace

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lulu_pet.animation import SpriteAnimator
from lulu_pet.companion import Action, Companion, advance, begin, pose_for, release_head
from lulu_pet.motion_feel import MotionFeel
from lulu_pet.pet_window import PetWindow
from preview_playful import game_replay, save_gif


ASSETS = Path(__file__).resolve().parents[1] / "assets" / "lulu"


def previews(output):
    paths = {p.name: sorted(p.glob("frame_*.png")) for p in ASSETS.iterdir()
             if p.is_dir() and any(p.glob("frame_*.png"))}
    rows = ["lift-land", "walk-stop", "pet-release", "work-nap", "work-stretch"]
    sheet = Image.new("RGB", (768, 240 * len(rows)), "#edf2f4")
    reports = {}
    for row, name in enumerate(rows):
        animator = SpriteAnimator(paths, 0)
        feel = MotionFeel(0)
        state = replace(begin(Companion.new(0), Action.PET, 0), touching_head=True, strokes=4)
        frames, errors, hashes = [], [], set()
        if name.startswith("work-"):
            state = begin(state, Action.WORK_NAP if name == "work-nap" else Action.WORK_STRETCH, 0)
        duration = 9 if name == "work-nap" else 4
        for tick in range(duration * 30):
            now = tick / 30
            held = name == "lift-land" and 0.3 <= now < 2.1
            if name == "lift-land" and tick == 63:
                feel.drop(now)
            if held:
                feel.move_hand(now, 150 + 55 * sin(now * 5), 0)
            x = min(160, now * 80) if name == "walk-stop" else 0
            style = feel.sample(now, held, (x, 0))
            prop = None
            if name == "lift-land":
                if held:
                    key,action,age=("poke",2),"lift",now-0.3
                elif 2.1 <= now < 2.7:
                    key,action,age=("idle",0),"land",now-2.1
                else:
                    key,action,age=("idle",0),"none",now
            elif name == "walk-stop":
                key, action, age = ("fetch", 5), "carry", now
                prop = 0
            else:
                if name == "pet-release" and tick == 45:
                    state = release_head(state, now)
                state = advance(state, now)
                pose = pose_for(state, now)
                key = (pose.clip, pose.frame) if pose else ("idle", 0)
                action, age = state.action.value, now - state.started_at
            sprite = animator.render(key, now, action, age, motion=style, prop=prop)
            alpha = sprite.getchannel("A")
            box = alpha.point(lambda a: 255 if a >= 48 else 0).getbbox()
            if box is None or box[0] <= 0 or box[1] <= 0 or box[2] >= 192 or box[3] >= 208:
                errors.append({"tick":tick, "bounds":box})
            hashes.add(hashlib.sha256(sprite.tobytes()).hexdigest())
            canvas = Image.new("RGB", (192, 240), "#edf2f4")
            canvas.paste(sprite, (0, 26), sprite)
            ImageDraw.Draw(canvas).text((6, 6), f"{name} {now:.2f}s", fill="#28373e")
            frames.append(canvas)
        for col, fraction in enumerate((0.1, 0.3, 0.6, 0.9)):
            sheet.paste(frames[int((len(frames)-1)*fraction)], (col * 192, row * 240))
        save_gif(frames, output / f"{name}.gif")
        reports[name] = {"ok":not errors, "errors":errors, "distinct_frames":len(hashes)}
    sheet.save(output / "motion-stills.png")
    return reports


def timing():
    root = tk.Tk()
    window = PetWindow(root, ASSETS)
    root.geometry("+650+360")
    root.update_idletasks()
    samples = {"held":[], "landing":[], "work":[]}
    errors = []
    root.report_callback_exception = lambda *args: errors.append(str(args))
    original = window._show_current_frame
    released_at = None

    def render():
        original()
        group = "held" if window.drag_active else "work" if window.state.work_mode else "landing" if released_at else None
        if group:
            samples[group].append(time.perf_counter())

    window._show_current_frame = render
    points = {}

    def press():
        point = SimpleNamespace(x_root=window.label.winfo_rootx()+112, y_root=window.label.winfo_rooty()+150)
        points["press"] = point
        points["moved"] = SimpleNamespace(x_root=point.x_root-80, y_root=point.y_root-30)
        window._on_press(point)

    def release():
        nonlocal released_at
        released_at = time.perf_counter()
        window._on_release(points["moved"])

    def work():
        window.work_var.set(True)
        window._toggle_work()
        window.companion = begin(window.companion, Action.WORK_STRETCH, time.monotonic())

    root.after(200, press)
    root.after(350, lambda: window._on_drag(points["moved"]))
    root.after(1800, release)
    root.after(3000, work)
    root.after(5400, window.close)
    root.mainloop()
    report = {}
    for group, stamps in samples.items():
        intervals = [(b-a)*1000 for a,b in zip(stamps[2:],stamps[3:]) if b-a > 0.012]
        report[group] = {"fps":1000/statistics.mean(intervals) if intervals else 0,
                         "p95_ms":sorted(intervals)[int(len(intervals)*0.95)] if intervals else 9999,
                         "frames":len(stamps)}
    report["errors"] = errors
    report["ok"] = not errors and all(report[group]["fps"] >= 22 and report[group]["p95_ms"] <= 70 for group in samples)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--skip-games", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"previews":previews(args.output), "timing":timing(), "games":{}}
    if not args.skip_games:
        for variant in ("plain", "inspect", "fumble"):
            folder = args.output / variant
            folder.mkdir(exist_ok=True)
            report["games"][variant] = game_replay(folder, variant)
    report["ok"] = (all(value["ok"] for value in report["previews"].values()) and report["timing"]["ok"]
                    and all(value["ok"] for value in report["games"].values()))
    (args.output / "validation.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
