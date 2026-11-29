"""Replay the production companion and animator, not native mouse input or a desktop recording."""

import argparse
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lulu_pet.animation import SpriteAnimator
from lulu_pet.companion import Action, Companion, advance, begin, feed, highfive, meet_palm, pose_for, sleep, balance_hat, guard_hat


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Use a fresh preview output directory")
    args.output.mkdir(parents=True)
    assets = ROOT / "assets/lulu"
    paths = {p.name: sorted(p.glob("frame_*.png")) for p in assets.iterdir()
             if p.is_dir() and any(p.glob("frame_*.png"))}
    cases = {"sleep-wake": (5.3, {"sleep", "wake", "wave", "none"}),
             "early-feed": (8.2, {"sleep", "wake", "feed", "none"}),
             "highfive-contact": (3.1, {"highfive", "contact", "none"}),
             "highfive-look-contact": (4.2, {"highfive", "contact", "none"}),
             "highfive-timeout": (5.5, {"highfive", "none"}),
             "balance": (4.2, {"balance", "nod", "none"}),
             "cap-guard": (2.3, {"cap_guard", "peek", "none"}),
             "break-reminder": (5.6, {"break_stretch", "greet", "wave", "none"})}
    report = {"boundary": __doc__, "cases": {}}
    sheet = Image.new("RGB", (192 * 6, 240 * len(cases)), "#edf2f4")
    for row, (name, (duration, expected)) in enumerate(cases.items()):
        animator = SpriteAnimator(paths, 0)
        state = (sleep(Companion.new(0), 0, seconds=2 if name == "sleep-wake" else 20)
                 if name in {"sleep-wake", "early-feed"} else highfive(Companion.new(0), 0))
        if name in {"balance", "cap-guard"}:
            state = balance_hat(Companion.new(0), 0) if name == "balance" else guard_hat(Companion.new(0), 0)
        if name == "break-reminder":
            state = begin(Companion.new(0), Action.BREAK_STRETCH, 0)
        frames, errors, phases = [], [], set()
        for tick in range(round(duration * 30)):
            now = tick / 30
            if name == "early-feed" and tick == 15:
                state = feed(state, now)
            if name in {"highfive-contact", "highfive-look-contact"} and tick == (30 if name == "highfive-contact" else 63):
                state = meet_palm(state, now, 0.28, 0.4)
            state = advance(state, now)
            phases.add(state.action.value)
            pose = pose_for(state, now)
            key = (pose.clip, pose.frame) if pose else ("idle", 0)
            image = animator.render(key, now, state.action.value, now - state.started_at)
            box = image.getchannel("A").point(lambda a: 255 if a >= 48 else 0).getbbox()
            if not box or box[0] <= 0 or box[1] <= 0 or box[2] >= 192 or box[3] >= 208:
                errors.append({"tick": tick, "bounds": box})
            canvas = Image.new("RGB", (192, 240), "#edf2f4")
            canvas.paste(image, (0, 26), image)
            ImageDraw.Draw(canvas).text((4, 4), f"{state.action.value} {now:.2f}s", fill="#26363b")
            frames.append(canvas)
        frames[0].save(args.output / (name + ".gif"), save_all=True, append_images=frames[1:],
                       duration=33, loop=0, optimize=False)
        for col in range(6):
            sheet.paste(frames[round((len(frames) - 1) * col / 5)], (192 * col, row * 240))
        missing = sorted(expected - phases)
        report["cases"][name] = {"ok": not errors and not missing, "frames": len(frames),
                                 "errors": errors, "phases": sorted(phases), "missing_phases": missing}
    sheet.save(args.output / "stills.png")
    report["ok"] = all(case["ok"] for case in report["cases"].values())
    (args.output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
