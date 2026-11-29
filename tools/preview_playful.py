"""Preview production reactions and replay a complete mapped Tk toy round."""

from __future__ import annotations

import argparse
from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lulu_pet.animation import SpriteAnimator
from lulu_pet.companion import Action, Companion, advance, begin, greet, pose_for
from lulu_pet.fetch_game import FetchPhase
from lulu_pet.pet_window import PetWindow


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets" / "lulu"


def save_gif(frames: list[Image.Image], path: Path, duration: int = 33) -> None:
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=duration, loop=0, optimize=False)


def reactions(output: Path) -> dict:
    paths = {p.name: sorted(p.glob("frame_*.png")) for p in ASSETS.iterdir()
             if p.is_dir() and any(p.glob("frame_*.png"))}
    examples = [
        ("nuzzle", begin(Companion.new(0), Action.RELEASE, 0, (Action.NUZZLE,)), 2.7),
        ("tickle-guard-peek", replace(begin(Companion.new(0), Action.TICKLE, 0), tickle_requests=3), 5.5),
        ("palm-invitation", begin(Companion.new(0), Action.HIGHFIVE, 0), 5.8),
        ("hat-story", begin(Companion.new(0), Action.HAT_TILT, 0), 4.5),
        ("bag-story", begin(Companion.new(0), Action.BAG_SEARCH, 0), 4.6),
        ("greeting-pet", greet(Companion.new(0), 0, "pet"), 3.2),
        ("greeting-fetch", greet(Companion.new(0), 0, "fetch"), 7.8),
    ]
    stills = Image.new("RGB", (768, 240 * len(examples)), "#edf2f4")
    errors, traces = [], {}
    for row, (name, state, duration) in enumerate(examples):
        animator = SpriteAnimator(paths, 0)
        animator.render(("idle", 0), 0, "none")
        frames, trace = [], []
        for tick in range(round(duration * 30)):
            now = tick / 30
            state = advance(state, now)
            pose = pose_for(state, now)
            key = (pose.clip, pose.frame) if pose else ("idle", 0)
            prop = 0 if state.action == Action.INVITE_PLAY else 1 if state.action == Action.WRONG_ITEM else None
            if state.action == Action.STOW and now - state.started_at < 0.65:
                prop = 1
            image = animator.render(key, now, state.action.value, max(0, now - state.started_at), prop=prop)
            box = image.getchannel("A").point(lambda p: 255 if p >= 48 else 0).getbbox()
            if box is None or box[0] <= 0 or box[1] <= 0 or box[2] >= 192 or box[3] >= 208:
                errors.append(f"{name}@{now:.3f}: clipping or blank")
            canvas = Image.new("RGB", (192, 240), "#edf2f4")
            canvas.paste(image, (0, 26), image)
            ImageDraw.Draw(canvas).text((6, 6), f"{state.action.value} {now:.2f}s", fill="#28373e")
            frames.append(canvas)
            if not trace or trace[-1] != state.action.value:
                trace.append(state.action.value)
        moments = {"nuzzle":(0.2,0.95,1.6,2.3), "tickle-guard-peek":(0.5,2.8,3.8,4.7),
                   "palm-invitation":(0.5,2,3.4,4.8), "hat-story":(0.4,1.5,3.2,4),
                   "bag-story":(0.4,1.6,2.6,3.5), "greeting-pet":(0.3,1,1.8,2.8),
                   "greeting-fetch":(0.4,1.5,4,7.5)}[name]
        for col, moment in enumerate(moments):
            stills.paste(frames[min(len(frames)-1, round(moment*30))], (col * 192, row * 240))
        save_gif(frames, output / f"{name}.gif")
        traces[name] = trace
    stills.save(output / "social-stills.png")
    return {"ok": not errors, "errors": errors, "action_traces": traces}


def game_replay(output: Path, variant: str = "plain") -> dict:
    root = tk.Tk()
    window = PetWindow(root, ASSETS)
    root.geometry("+650+360")
    root.update()
    for job in (window.frame_job, window.motion_job, window.state_job):
        root.after_cancel(job)
    with patch("lulu_pet.pet_window.time.monotonic", return_value=100.0), \
            patch("lulu_pet.pet_window.choose_variant", return_value=variant):
        window._start_fetch()
    game = window.fetch_game
    home = window.home_position
    left, top = game.bounds.left - 100, game.bounds.top - 50
    width = (game.bounds.right - game.bounds.left + 201) // 2 * 2
    height = (game.bounds.bottom - game.bounds.top + 129) // 2 * 2
    video = subprocess.Popen([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-n", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{width}x{height}", "-r", "30", "-i", "pipe:0", "-c:v", "libx264", "-preset", "fast",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output / "orange-round.mp4"),
    ], stdin=subprocess.PIPE)
    phases, frames = [], []
    done_ticks = 0
    stages = output / "stages"
    stages.mkdir(exist_ok=True)
    event_center = None
    try:
        for tick in range(700):
            now = 100 + tick / 30
            with patch("lulu_pet.pet_window.time.monotonic", return_value=now):
                toy = window.toy_window
                if tick == 45:
                    event_center = game.ball_position
                    toy._press(SimpleNamespace(x=24, y=28, x_root=event_center.x, y_root=event_center.y))
                elif tick == 50 and event_center is not None:
                    toy._drag(SimpleNamespace(x_root=event_center.x - 120, y_root=event_center.y - 100))
                elif tick == 54 and event_center is not None:
                    toy._release(SimpleNamespace(x_root=event_center.x - 120, y_root=event_center.y - 100))
                window._advance_motion()
                root.after_cancel(window.motion_job)
                if tick % 3 == 0:
                    window._advance_state()
                    root.after_cancel(window.state_job)
                window._advance_frame()
                root.after_cancel(window.frame_job)
            root.update_idletasks()
            phase = game.phase.value
            encoded = root.tk.call(str(window.display_frame), "data", "-format", "png")
            if isinstance(encoded, str):
                encoded = encoded.encode("ascii")
            sprite = Image.open(BytesIO(encoded)).convert("RGBA")
            canvas = Image.new("RGB", (width, height), "#edf2f4")
            x, y = root.winfo_x(), root.winfo_y()
            canvas.paste(sprite, (x - left, y - top + 28), sprite)
            if toy.visible:
                prop = Image.open(ASSETS / "props" / "frame_001.png").convert("RGBA")
                center = game.ball_position
                canvas.paste(prop, (center.x - left - 24, center.y - top + 4), prop)
            ImageDraw.Draw(canvas).text((12, 10), f"{phase}  {now - 100:.2f}s", fill="#28373e")
            video.stdin.write(canvas.tobytes())
            if tick % 3 == 0:
                preview = canvas.copy()
                preview.thumbnail((500, 300), Image.Resampling.LANCZOS)
                frames.append(preview)
            if not phases or phases[-1]["phase"] != phase:
                phases.append({"phase": phase, "at": now - 100, "pet": [x, y]})
                canvas.save(stages / f"{len(phases):02d}-{phase}.png")
            if window.fetch_game is None:
                done_ticks += 1
                if done_ticks >= 35:
                    break
        video.stdin.close()
        if video.wait(timeout=45) != 0:
            raise RuntimeError("Runtime replay video encoding failed")
        save_gif(frames, output / "orange-round.gif", 100)
        expected = {"offer", "ready", "dragging", "flight", "chase", "pickup", "carry", "deliver", "done"}
        if variant != "plain":
            expected.add(variant)
        observed = {entry["phase"] for entry in phases}
        return {"ok": expected <= observed and game.success and window.bond.games == 1 and window.home_position == home,
                "phases": phases, "success": game.success, "games_awarded": window.bond.games,
                "home_unchanged": window.home_position == home, "missing_phases": sorted(expected - observed),
                "variant": variant,
                "input": "Mapped production ToyWindow callback replay; native SendInput binding evidence is separate in live-native"}
    finally:
        window.close()
        if video.poll() is None:
            if video.stdin is not None and not video.stdin.closed:
                video.stdin.close()
            video.terminate()
            video.wait(timeout=10)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--reactions-only", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    game = (json.loads((args.output / "validation.json").read_text(encoding="utf-8"))["game"]
            if args.reactions_only else game_replay(args.output))
    report = {"reactions": reactions(args.output), "game": game}
    report["ok"] = report["reactions"]["ok"] and report["game"]["ok"]
    (args.output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
