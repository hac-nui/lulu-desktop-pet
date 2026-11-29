"""Production Tk animation and input-callback replay; simulated time, not desktop video."""

import argparse
import json
import math
from pathlib import Path
import sys
import tkinter as tk
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageTk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lulu_pet.displays import Rect, Display, DesktopRegion
from lulu_pet.ground_game import GroundPhase
from lulu_pet.movement import Point
from lulu_pet.pet_window import PetWindow


def replay(output, mode, direction, percent=100, display_scale=1.0, offset_x=0, steady=False):
    output.mkdir(parents=True)
    root = tk.Tk()
    root.withdraw()
    area = Rect(offset_x, 0, 1400, 900)
    region = DesktopRegion((Display("test", area, area, display_scale, True),))
    window = PetWindow(root, ROOT / "assets/lulu", display_provider=lambda: region)
    window._apply_desktop_options(percent, "test", True, False)
    origin = Point(offset_x + (0 if direction > 0 else 1400 - round(192 * window.render_scale)), 240)
    window._place(origin)
    root.deiconify()
    root.update()
    for job in (window.frame_job, window.state_job, window.motion_job):
        root.after_cancel(job)
    errors, phases, frames, contacts = [], [], [], []
    root.report_callback_exception = lambda *items: errors.append(str(items))
    try:
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100), patch.object(window.director.rng, "random", return_value=0 if steady else 1):
            window._start_fetch(mode)
        game = window.fetch_game
        initial = game.ball_position
        left = min(origin.x - 30, game.contact_x - game.distance - 30)
        top = origin.y - 30
        width = max(origin.x + 192 * game.scale + 30, game.contact_x + game.distance + 30) - left
        height = round(208 * game.scale + 90)
        points = []
        last_angle, last_x = game.body.angle, game.body.position.x
        for tick in range(1300):
            now = 100 + tick / 30
            with patch("lulu_pet.pet_window.time.monotonic", return_value=now):
                if mode == "pass" and game.phase == GroundPhase.WAIT and now - game.phase_at >= 2.4 and game.round_index < 2:
                    toy = window.toy_window
                    point, side = game.ball_position, toy.image.width()
                    toy._press(SimpleNamespace(x=side // 2, y=side // 2, x_root=point.x, y_root=point.y))
                if window.fetch_game is not None:
                    window._advance_fetch(now, 1 / 30)
                window._show_current_frame()
            root.update_idletasks()
            image = ImageTk.getimage(window.display_frame).convert("RGBA")
            box = image.getchannel("A").getbbox()
            if not box:
                errors.append("Blank actor")
            if game.contact_at is None and game.ball_position != initial:
                errors.append("Ball moved before hand contact")
            expected = (game.body.position.x - last_x) / game.radius
            if abs(game.body.angle - last_angle - expected) > 1e-6:
                errors.append("Rotation does not match distance")
            last_angle, last_x = game.body.angle, game.body.position.x
            ball = game.ball_position
            if abs(ball.y + game.radius - game.floor) > 1:
                errors.append("Ball is off the shared floor")
            age = now - game.phase_at
            if game.phase == GroundPhase.PUSH and tick % 3 == 0:
                pixels = image.getchannel("A")
                scale = game.scale
                x0, x1 = (145, 192) if game.direction > 0 else (0, 45)
                local_ball = (ball.x - window.label.winfo_rootx(), ball.y - window.label.winfo_rooty())
                distances = [math.hypot(x - local_ball[0], y - local_ball[1])
                             for y in range(round(155 * scale), min(image.height, round(188 * scale)))
                             for x in range(round(x0 * scale), min(image.width, round(x1 * scale)))
                             if pixels.getpixel((x, y)) >= 96]
                gap = min(distances, default=1000) - game.radius
                contacts.append(round(gap / scale, 3))
                if gap > 4 * scale:
                    errors.append(f"Visible hand is {gap/scale:.2f}px away from ball during push")
            canvas = Image.new("RGB", (round(width), height), "#edf2f4")
            draw = ImageDraw.Draw(canvas)
            floor_y = round(game.floor - top + 28)
            draw.line((0, floor_y, width, floor_y), fill="#c0c9cd")
            px, py = window.label.winfo_rootx() - round(left), window.label.winfo_rooty() - top + 28
            if not (0 <= px and px + image.width <= width):
                errors.append("Actor outside replay viewport")
            canvas.paste(image, (px, py), image)
            if window.toy_window.visible:
                prop = ImageTk.getimage(window.toy_window.image).convert("RGBA")
                if window.toy_window.opacity < 1:
                    prop.putalpha(prop.getchannel("A").point(lambda a: round(a * window.toy_window.opacity)))
                canvas.paste(prop, (ball.x - round(left) - prop.width // 2,
                                    ball.y - top + 28 - prop.height // 2), prop)
            draw.text((8, 7), f"{mode} / {game.phase.value} / round={game.round_index} / {percent}% @ {display_scale}", fill="#26363b")
            if not phases or phases[-1]["phase"] != game.phase.value:
                phases.append({"phase": game.phase.value, "at": round(now - 100, 3),
                               "ball": [ball.x, ball.y], "pet": [root.winfo_x(), root.winfo_y()]})
                canvas.save(output / f"{len(phases):02d}-{game.phase.value}.png")
            if game.phase == GroundPhase.PUSH and 0.12 <= age < 0.17:
                canvas.save(output / f"contact-{game.round_index}.png")
            if game.phase == GroundPhase.STEADY and 0.7 <= age < 0.74:
                canvas.save(output / "steady-contact.png")
            if tick % 2 == 0:
                canvas.thumbnail((900, 420), Image.Resampling.LANCZOS)
                frames.append(canvas)
            if not game.active:
                break
        frames[0].save(output / "preview.gif", save_all=True, append_images=frames[1:], duration=67, loop=0, optimize=False)
        expected = {GroundPhase.LOOK.value, GroundPhase.REACH.value, GroundPhase.PUSH.value, GroundPhase.RETIRE.value}
        expected |= {GroundPhase.WAIT.value, GroundPhase.BACK.value, GroundPhase.CATCH.value} if mode == "pass" else {GroundPhase.FOLLOW.value, GroundPhase.WATCH.value}
        if mode == "pass":
            expected.add(GroundPhase.ACKNOWLEDGE.value)
            if steady:
                expected.add(GroundPhase.STEADY.value)
        missing = sorted(expected - {p["phase"] for p in phases})
        if not game.active and window.toy_window.opacity > 0.1:
            errors.append("Prop has not faded at the end of the round")
        report = {"mode": mode, "direction": game.direction, "scale": game.scale, "phases": phases,
                  "contact_gaps_logical_px": contacts, "errors": errors, "missing": missing,
                  "completed_returns": game.round_index, "awards": window.bond.games,
                  "frames": len(frames), "simulation_fps": 30, "gif_sample_fps": 15}
        report["ok"] = not errors and not missing and not game.active and game.success
        (output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return report
    finally:
        window.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--steady", action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    args.output.mkdir(parents=True)
    reports = {}
    for mode, direction, percent, dpi, x in (("roll", 1, 100, 1, 0), ("roll", -1, 60, 1, 0),
                                            ("pass", 1, 140, 1, 0), ("pass", -1, 100, 1.5, -1400)):
        name = f"{mode}-{direction}-{percent}-{dpi}"
        reports[name] = replay(args.output / name, mode, direction, percent, dpi, x, args.steady)
    report = {"boundary": __doc__, "cases": reports, "ok": all(item["ok"] for item in reports.values())}
    (args.output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": report["ok"], "cases": {key: {k: v for k, v in value.items() if k in {"ok", "errors", "missing", "awards", "completed_returns"}} for key, value in reports.items()}}, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
