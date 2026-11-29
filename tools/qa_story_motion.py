"""Production sprite/physics replay with simulated clocks, not native input."""

import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import tkinter as tk
from unittest.mock import patch
import sys

from PIL import Image, ImageDraw, ImageTk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lulu_pet.companion import Action
from lulu_pet.ground_game import GroundPhase
from lulu_pet.life_reminders import ReminderOptions
from lulu_pet.pet_window import PetWindow


def replay(output, percent, choice, direction):
    output.mkdir(parents=True)
    root = tk.Tk()
    root.withdraw()
    root.attributes("-alpha", 0)
    pet = PetWindow(root, ROOT / "assets/lulu")
    pet._apply_desktop_options(percent, pet.display_id, True, False)
    root.geometry("+600+360")
    root.deiconify()
    root.update_idletasks()
    for job in (pet.frame_job, pet.state_job, pet.motion_job):
        root.after_cancel(job)
    pet.life.model.configure(ReminderOptions(water_enabled=False, toilet_enabled=False), 100)
    pet.state = replace(pet.state, work_mode=False, quiet_mode=False)
    errors, phases, frames = [], [], []
    root.report_callback_exception = lambda *items: errors.append(str(items))
    outcome = None
    scale = pet.render_scale
    offset_x = round((190 if direction > 0 else 300)*scale)
    with patch.object(root, "winfo_pointerx", return_value=600+(300 if direction > 0 else -100)), \
         patch.object(root, "winfo_pointery", return_value=600):
        with patch("time.monotonic", return_value=100):
            pet._start_gift_story() if choice.startswith("gift") else pet._start_cup_story()
        try:
            for index in range(540):
                now = 100+index/30
                with patch("time.monotonic", return_value=now), patch("time.time", return_value=1800000000+now):
                    if choice == "cup-reply" and index == 120:
                        event = SimpleNamespace(x_root=pet.label.winfo_rootx()+108*scale,
                                                y_root=pet.label.winfo_rooty()+139*scale)
                        pet._on_press(event)
                        pet._on_release(event)
                    if choice == "cup-interrupt" and index == 66:
                        pet._pat_from_menu()
                    if pet.fetch_game is not None and pet.fetch_game.mode == "gift":
                        if choice == "gift-reply" and pet.fetch_game.phase == GroundPhase.WAIT:
                            pet._grab_toy(pet.fetch_game.ball_position)
                        if pet.fetch_game.phase == GroundPhase.RETIRE:
                            outcome = {"success": pet.fetch_game.success, "rounds": pet.fetch_game.round_index}
                    pet._advance_state()
                    root.after_cancel(pet.state_job)
                    pet._advance_motion()
                    root.after_cancel(pet.motion_job)
                    pet._show_current_frame()
                root.update_idletasks()
                frame = ImageTk.getimage(pet.display_frame).convert("RGBA")
                if not frame.getchannel("A").getbbox():
                    errors.append("Blank character")
                name = pet.animator.dense_token[0] if pet.animator.dense_token else pet.companion.action.value
                height = max(260, frame.height+45)
                canvas = Image.new("RGB", (1600, height), "white")
                canvas.paste(Image.new("RGB", (800, height), "#202326"), (800, 0))
                for base in (0, 800):
                    canvas.paste(frame, (base+offset_x, 30), frame)
                    game = pet.fetch_game
                    if game is not None:
                        ball = ImageTk.getimage(pet.toy_window.image).convert("RGBA")
                        if game.opacity < 1:
                            ball.putalpha(ball.getchannel("A").point(lambda alpha: round(alpha*game.opacity)))
                        x = base+offset_x+game.ball_position.x-pet.root.winfo_x()-ball.width//2
                        y = 30+game.ball_position.y-pet.root.winfo_y()-ball.height//2
                        canvas.paste(ball, (round(x), round(y)), ball)
                ImageDraw.Draw(canvas).text((5, 5), f"{choice} {percent}% {now-100:.2f}s {name}", fill="#34444c")
                if not phases or phases[-1]["clip"] != name:
                    phases.append({"clip": name, "seconds": round(now-100, 3)})
                    canvas.save(output / f"{len(phases):02d}-{name}.png")
                if index % 3 == 0:
                    frames.append(canvas.convert("P", palette=Image.Palette.ADAPTIVE, colors=128))
            frames[0].save(output / "preview.gif", save_all=True, append_images=frames[1:], duration=100, loop=0)
            names = {row["clip"] for row in phases}
            if choice.startswith("cup") and "story-cup-steady" not in names:
                errors.append("Cup clip was not used")
            if choice == "cup-reply" and "drink-thanks" not in names:
                errors.append("Cup response was not rendered")
            if choice.startswith("gift") and (outcome is None or outcome["success"] != (choice == "gift-reply")):
                errors.append("Wrong gift outcome")
            return {"choice": choice, "percent": percent, "direction": direction, "phases": phases,
                    "outcome": outcome, "errors": errors, "ok": not errors and pet.fetch_game is None}
        finally:
            pet.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    scenarios = ((60, "cup-reply", 1), (100, "cup-timeout", 1), (140, "cup-reply", 1),
                 (100, "cup-interrupt", 1), (60, "gift-reply", -1), (100, "gift-timeout", 1), (140, "gift-reply", 1))
    cases = [replay(args.output / f"{p}-{name}-{side}", p, name, side) for p, name, side in scenarios]
    report = {"boundary": __doc__, "cases": cases, "ok": all(case["ok"] for case in cases)}
    (args.output / "validation.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["ok"] else 1)
