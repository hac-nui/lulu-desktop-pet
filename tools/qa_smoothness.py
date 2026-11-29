"""Measure the real Tk presentation loop and preview the production compositor."""

from __future__ import annotations

import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time
import tkinter as tk

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lulu_pet.animation import SpriteAnimator
from lulu_pet.companion import Action, Companion, begin, pose_for
from lulu_pet.pet_window import PetWindow


def percentile(values: list[float], fraction: float) -> float:
    return sorted(values)[min(len(values) - 1, int(len(values) * fraction))]


def measure(assets: Path) -> dict:
    root = tk.Tk()
    root.withdraw()
    window = PetWindow(root, assets)
    stamps, costs = [], []
    original = window._show_current_frame

    def paint():
        start = time.perf_counter()
        original()
        stamps.append(start)
        costs.append((time.perf_counter() - start) * 1000)

    window._show_current_frame = paint
    window._feed_from_menu()
    root.after(3200, window.close)
    root.mainloop()
    intervals = [(b - a) * 1000 for a, b in zip(stamps[3:], stamps[4:])]
    report = {
        "frames": len(intervals),
        "fps": 1000 / statistics.mean(intervals),
        "interval_median_ms": statistics.median(intervals),
        "interval_p95_ms": percentile(intervals, 0.95),
        "render_p95_ms": percentile(costs, 0.95),
        "max_interval_ms": max(intervals),
    }
    report["ok"] = report["fps"] >= 22 and report["interval_p95_ms"] <= 60
    return report


def previews(assets: Path, output: Path) -> dict:
    paths = {folder.name: sorted(folder.glob("frame_*.png")) for folder in assets.iterdir()
             if folder.is_dir() and any(folder.glob("frame_*.png"))}
    examples = [(Action.PET, 2), (Action.FEED, 5.4), (Action.TICKLE, 2.2), (Action.DANCE, 3.8)]
    all_frames = []
    stills = Image.new("RGB", (768, 240 * len(examples)), "#eef2f4")
    errors = []
    unique = {}
    for row, (action, duration) in enumerate(examples):
        animator = SpriteAnimator(paths, 0)
        animator.render(("idle", 0), 0, "none")
        state = begin(Companion.new(0), action, 0)
        if action == Action.PET:
            state = replace(state, touching_head=True, strokes=4)
        frames, hashes = [], set()
        for tick in range(round(duration * 30)):
            now = tick / 30
            pose = pose_for(state, now)
            sprite = animator.render((pose.clip, pose.frame), now, action.value, now)
            hashes.add(hashlib.sha256(sprite.tobytes()).hexdigest())
            box = sprite.getchannel("A").point(lambda a: 255 if a >= 48 else 0).getbbox()
            if box is None or box[0] <= 0 or box[1] <= 0 or box[2] >= 192 or box[3] >= 208:
                errors.append(f"{action.value}@{now:.3f}: clipping or empty sprite")
            canvas = Image.new("RGB", (192, 240), "#eef2f4")
            canvas.paste(sprite, (0, 26), sprite)
            ImageDraw.Draw(canvas).text((8, 8), f"{action.value} {now:.2f}s", fill="#27343b")
            frames.append(canvas)
        frames[0].save(output / f"{action.value}.gif", save_all=True, append_images=frames[1:],
                       duration=33, loop=0, optimize=False)
        unique[action.value] = len(hashes)
        for col, fraction in enumerate((0.1, 0.3, 0.6, 0.9)):
            stills.paste(frames[int((len(frames) - 1) * fraction)], (192 * col, 240 * row))
        all_frames.extend(frames)
    all_frames[0].save(output / "all-interactions.gif", save_all=True, append_images=all_frames[1:],
                       duration=33, loop=0, optimize=False)
    stills.save(output / "stills.png")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(output / "all-interactions.gif"),
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output / "all-interactions.mp4")],
                   check=True, timeout=45)
    return {"ok": not errors, "errors": errors, "distinct_frames": unique}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    assets = Path(__file__).resolve().parents[1] / "assets" / "lulu"
    report = {"loop": measure(assets), "visual": previews(assets, args.output)}
    report["ok"] = report["loop"]["ok"] and report["visual"]["ok"]
    (args.output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
