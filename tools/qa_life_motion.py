"""Production Tk reminder replay with controlled clocks, not native input QA."""

import argparse
from dataclasses import replace
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
import tkinter as tk
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageTk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lulu_pet.companion import Action, begin
from lulu_pet.life_controller import LifeReminderController
from lulu_pet.life_reminders import ReminderOptions
from lulu_pet.pet_window import PetWindow
from lulu_pet.session_presence import SessionPresence
from lulu_pet.work_buddy import WorkBuddy


def replay(output, percent, choice):
    output.mkdir(parents=True)
    root = tk.Tk()
    pet = PetWindow(root, ROOT / "assets/lulu")
    pet._apply_desktop_options(percent, pet.display_id, True, False)
    root.update()
    for job in (pet.frame_job, pet.state_job, pet.motion_job):
        root.after_cancel(job)
    errors, phases, frames, hashes = [], [], [], set()
    root.report_callback_exception = lambda *items: errors.append(str(items))
    pet.life.close()
    pet.preferences = replace(pet.preferences, life_reminders=ReminderOptions(toilet_enabled=choice == "toilet"))
    pet.state = replace(pet.state, work_mode=True, quiet_mode=False)
    pet.work_buddy = WorkBuddy.new(100, 0)
    pet.life = LifeReminderController(pet, 100, 1800000000, SessionPresence(lambda: True))
    pet.life.model._due = {"toilet" if choice == "toilet" else "water": 130}
    pet.life.water_replies = 2 if choice in {"sip", "interrupt"} else 0
    pet.companion = begin(pet.companion, Action.NONE, 100)
    try:
        for index in range(300):
            now = 130 + index / 30
            with patch("time.monotonic", return_value=now), patch("time.time", return_value=1800000000+now-100):
                if index == (100 if choice == "toilet" else 45):
                    response = "later" if choice == "later" else "done"
                    kind = "toilet" if choice == "toilet" else "water"
                    if not pet.life.respond(kind, response, pet.life.model.offer_token):
                        errors.append("Response was rejected")
                if choice == "interrupt" and index == 75:
                    pet._show_interaction(now)
                    pet.companion = begin(pet.companion, Action.WAVE, now)
                if choice == "toilet" and index == 210:
                    pet.life.return_from_away()
                pet._advance_state()
                root.after_cancel(pet.state_job)
                pet._show_current_frame()
            root.update_idletasks()
            frame = ImageTk.getimage(pet.display_frame).convert("RGBA")
            box = frame.getchannel("A").getbbox()
            if not box or min(box[:2]) <= 0 or box[2] >= frame.width or box[3] >= frame.height:
                errors.append(f"Blank/clipped at {now}: {box}")
            hashes.add(hashlib.sha256(frame.tobytes()).hexdigest())
            token = pet.animator.dense_token
            name = token[0] if token else pet.companion.action.value
            canvas = Image.new("RGB", (frame.width*2, frame.height+25), "white")
            canvas.paste(Image.new("RGB", (frame.width, frame.height+25), "#202326"), (frame.width, 0))
            canvas.paste(frame, (0, 25), frame)
            canvas.paste(frame, (frame.width, 25), frame)
            ImageDraw.Draw(canvas).text((5, 5), f"{name} {now-130:.2f}s / {percent}%", fill="#29363c")
            if not phases or phases[-1]["clip"] != name:
                phases.append({"clip": name, "time": round(now-130, 3)})
                canvas.save(output / f"{len(phases):02d}-{name}.png")
            if index % 2 == 0:
                frames.append(canvas)
        frames[0].save(output / "preview.gif", save_all=True, append_images=frames[1:], duration=67, loop=0, optimize=False)
        names = {phase["clip"] for phase in phases}
        required = {"thanks": {"drink-thanks", "rest-cup-close"}, "sip": {"drink-sip", "rest-cup-close"},
                    "later": {"rest-cup-close"}, "interrupt": {"drink-sip", "rest-cup-close"},
                    "toilet": {"rest-stretch", "wave", "sleep-enter", "wake"}}[choice]
        return {"percent": percent, "choice": choice, "phases": phases, "errors": errors,
                "distinct_frames": len(hashes), "away": pet.life.away,
                "ok": not errors and required <= names and len(hashes) > 30 and not pet.life.away}
    finally:
        pet.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    cases = [replay(args.output / f"{percent}-{choice}", percent, choice)
             for percent, choice in ((60, "thanks"), (100, "sip"), (140, "sip"), (100, "later"),
                                     (100, "interrupt"), (100, "toilet"))]
    report = {"boundary": __doc__, "cases": cases, "ok": all(case["ok"] for case in cases)}
    (args.output / "validation.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
