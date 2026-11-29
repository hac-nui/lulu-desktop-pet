"""Validate final frames and render previews from the runtime action timelines."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lulu_pet.companion import Action, Companion, FRAME_COUNTS, begin, pose_for


def render(root: Path, output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    frames = {}
    report = {"frame_count": 0, "clips": {}, "errors": []}
    for name, expected in FRAME_COUNTS.items():
        paths = sorted((root / name).glob("frame_*.png"))
        if len(paths) != expected:
            report["errors"].append(f"{name}: expected {expected}, got {len(paths)}")
        frames[name] = [Image.open(path).convert("RGBA") for path in paths]
        bounds = []
        for index, frame in enumerate(frames[name]):
            box = frame.getchannel("A").getbbox()
            if frame.size != (192, 208) or box is None or box[0] <= 0 or box[1] <= 0 or box[2] >= 192 or box[3] >= 208:
                report["errors"].append(f"{name}[{index}]: empty, clipped, or wrong dimensions")
            bounds.append(box)
        report["clips"][name] = {"count": len(paths), "bounds": bounds,
                                  "distinct_frames": len({frame.tobytes() for frame in frames[name]})}
        report["frame_count"] += len(paths)
    frames["happy"] = [Image.open(path).convert("RGBA") for path in sorted((root / "happy").glob("frame_*.png"))]
    idle = Image.open(root / "idle" / "frame_001.png").convert("RGBA")
    examples = [(Action.PET, 2.0), (Action.RELEASE, 0.8), (Action.FEED, 5.4), (Action.FULL, 1.8),
                (Action.SLEEP, 5.0), (Action.WAKE, 1.6), (Action.HIGHFIVE, 2.0), (Action.CONTACT, 1.1),
                (Action.HAT, 1.8), (Action.PROTECT, 1.9), (Action.BAG, 1.6), (Action.WAVE, 1.2)]
    all_frames = []
    stills = Image.new("RGB", (192 * 4, 240 * len(examples)), "#eef1f4")
    for row, (action, duration) in enumerate(examples):
        state = begin(Companion.new(0.0), action, 0.0)
        if action == Action.PET:
            from dataclasses import replace
            state = replace(state, touching_head=True, strokes=4)
        rendered = []
        for tick in range(int(duration * 10)):
            timestamp = tick / 10
            pose = pose_for(state, timestamp)
            sprite = frames[pose.clip][pose.frame] if pose else idle
            canvas = Image.new("RGB", (192, 240), "#eef1f4")
            canvas.paste(sprite, (0, 26), sprite)
            ImageDraw.Draw(canvas).text((8, 8), f"{action.value}  {timestamp:.1f}s", fill="#303439")
            rendered.append(canvas)
        rendered[0].save(output / f"{action.value}-runtime.gif", save_all=True,
                         append_images=rendered[1:], duration=100, loop=0)
        fractions = (0.0, 0.2, 0.4, 0.95) if action == Action.FULL else (0.0, 0.3, 0.65, 0.95)
        for column, fraction in enumerate(fractions):
            stills.paste(rendered[min(len(rendered) - 1, int(len(rendered) * fraction))], (column * 192, row * 240))
        all_frames.extend(rendered)
    all_frames[0].save(output / "all-interactions.gif", save_all=True, append_images=all_frames[1:], duration=100, loop=0)
    stills.save(output / "runtime-stills.png")
    report["ok"] = not report["errors"]
    (output / "art-validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = render(args.assets, args.output)
    print(json.dumps({k: v for k, v in report.items() if k != "clips"}))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
