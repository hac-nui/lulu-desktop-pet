"""Production Tk callback/render replays; not native input or desktop recordings."""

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
from lulu_pet.fetch_game import FetchPhase
from lulu_pet.pet_window import PetWindow


def replay(output, mode):
    root = tk.Tk()
    window = PetWindow(root, ROOT / "assets/lulu")
    root.geometry("+650+360")
    root.update()
    for job in (window.frame_job, window.state_job, window.motion_job):
        root.after_cancel(job)
    errors, phases, frames = [], [], []
    root.report_callback_exception = lambda *error: errors.append(str(error))
    try:
        with patch("lulu_pet.pet_window.time.monotonic", return_value=100):
            window._start_fetch(mode)
        game = window.fetch_game
        home = window.home_position
        left = min(game.bounds.left - 192, game.origin.x - 192)
        top = min(game.bounds.top - 70, game.origin.y - 70)
        width = max(game.bounds.right + 192, game.origin.x + 384) - left
        height = max(game.bounds.bottom + 230, game.origin.y + 438) - top
        drag = None
        done_at = None
        kick_peak_saved = False
        for tick in range(1500):
            now = 100 + tick / 30
            with patch("lulu_pet.pet_window.time.monotonic", return_value=now):
                if (game.phase == FetchPhase.READY and tick > 6 or game.phase == FetchPhase.DELIVER and window.bond.games == 1) and drag is None:
                    point = game.ball_position
                    side = window.toy_window.image.width()
                    window.toy_window._press(SimpleNamespace(x=side // 2, y=side // 2,
                                                            x_root=point.x, y_root=point.y))
                    drag = (tick, point)
                if drag is not None:
                    began, point = drag
                    moved = SimpleNamespace(x_root=point.x - 120, y_root=point.y - (0 if mode == "roll" else 80))
                    if tick == began + 3:
                        window.toy_window._drag(moved)
                    if tick == began + 6:
                        window.toy_window._release(moved)
                        drag = None
                if window.fetch_game is not None:
                    window._advance_fetch(now, 1 / 30)
                window._show_current_frame()
            root.update_idletasks()
            phase = game.phase.value
            canvas = Image.new("RGB", (width, height), "#edf2f4")
            image = ImageTk.getimage(window.display_frame).convert("RGBA")
            box = image.getchannel("A").point(lambda a: 255 if a >= 48 else 0).getbbox()
            if not box or box[0] <= 0 or box[1] <= 0 or box[2] >= image.width or box[3] >= image.height:
                errors.append(f"{phase}@{now}: blank or clipped pet")
            pet_x, pet_y = root.winfo_x() - left, root.winfo_y() - top + 25
            if not (0 <= pet_x and pet_x + image.width <= width and 0 <= pet_y and pet_y + image.height <= height):
                errors.append(f"{phase}@{now}: pet outside replay viewport")
            canvas.paste(image, (pet_x, pet_y), image)
            toy = window.toy_window
            if toy.visible:
                prop = ImageTk.getimage(toy.image).convert("RGBA")
                center = game.ball_position
                canvas.paste(prop, (center.x - left - prop.width // 2,
                                    center.y - top + 25 - prop.height // 2), prop)
            ImageDraw.Draw(canvas).text((10, 6), f"{mode} {phase} round={game.round_index + 1} games={window.bond.games}", fill="#26363b")
            if not phases or phases[-1]["phase"] != phase:
                phases.append({"phase": phase, "at": round(now - 100, 3), "games": window.bond.games,
                               "pet": [root.winfo_x(), root.winfo_y()], "ball": [game.ball_position.x, game.ball_position.y]})
                canvas.save(output / f"{len(phases):02d}-{phase}.png")
            if phase == "kick" and not kick_peak_saved and now - game.phase_at >= 0.25:
                canvas.save(output / "kick-peak.png")
                x, y = root.winfo_x() - left, root.winfo_y() - top + 25
                canvas.crop((x - 35, y - 15, x + 227, y + 225)).save(output / "kick-detail.png")
                kick_peak_saved = True
            if tick % 3 == 0:
                canvas.thumbnail((720, 460), Image.Resampling.LANCZOS)
                frames.append(canvas)
            if not game.active:
                done_at = now if done_at is None else done_at
                if now - done_at >= 0.6:
                    break
        frames[0].save(output / (mode + "-relay.gif"), save_all=True, append_images=frames[1:],
                       duration=100, loop=0, optimize=False)
        expected = {"ready", "dragging", "flight", "chase", "deliver", "done"}
        expected |= {"trap", "kick", "roll_return"} if mode == "roll" else {"pickup", "carry"}
        missing = sorted(expected - {item["phase"] for item in phases})
        return {"ok": not errors and not missing and game.success and window.bond.games == 2 and home == window.home_position,
                "phases": phases, "errors": errors, "missing_phases": missing,
                "games_awarded": window.bond.games, "round_index": game.round_index,
                "home_unchanged": home == window.home_position, "success": game.success,
                "gif_sample_fps": 10, "simulation_fps": 30}
    finally:
        window.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Use a fresh replay directory")
    args.output.mkdir(parents=True)
    report = {"boundary": __doc__, "cases": {}}
    for mode in ("fetch", "roll"):
        output = args.output / mode
        output.mkdir()
        report["cases"][mode] = replay(output, mode)
    report["ok"] = all(case["ok"] for case in report["cases"].values())
    (args.output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
