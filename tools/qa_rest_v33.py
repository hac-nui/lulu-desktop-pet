"""Replay actual rest renderer on mapped Tk; simulated clock, not native input QA."""

import argparse
import json
from pathlib import Path
import sys
import tkinter as tk
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageTk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lulu_pet.companion import Action, begin
from lulu_pet.pet_window import PetWindow
from lulu_pet.rest_session import RestPhase


def replay(output, percent, choice):
    output.mkdir(parents=True)
    root = tk.Tk()
    window = PetWindow(root, ROOT / "assets/lulu")
    window._apply_desktop_options(percent, window.display_id, True, False)
    root.update()
    for job in (window.frame_job, window.state_job, window.motion_job):
        root.after_cancel(job)
    errors, phases, frames = [], [], []
    root.report_callback_exception = lambda *items: errors.append(str(items))
    window.rest_minutes = 1
    window.rest_session.invite(100)
    window.companion = begin(window.companion, Action.REST_OFFER, 100)
    try:
        # Keep real frame spacing at action transitions; skip the quiet middle of rest.
        times = [100 + i / 30 for i in range(390)]
        if choice == "start":
            times += [165 + i / 30 for i in range(120)]
        for index, now in enumerate(times):
            with patch("lulu_pet.pet_window.time.monotonic", return_value=now):
                if index == 180:
                    window._on_rest_choice(choice)
                window._advance_state()
                root.after_cancel(window.state_job)
                window._show_current_frame()
            root.update_idletasks()
            frame = ImageTk.getimage(window.display_frame).convert("RGBA")
            box = frame.getchannel("A").getbbox()
            if not box or min(box[:2]) <= 0 or box[2] >= frame.width or box[3] >= frame.height:
                errors.append(f"Blank/clipped at {now}: {box}")
            token = window.animator.dense_token
            name = token[0] if token else window.companion.action.value
            canvas = Image.new("RGB", (frame.width * 2, frame.height + 25), "white")
            canvas.paste(Image.new("RGB", (frame.width, frame.height + 25), "#202326"), (frame.width, 0))
            canvas.paste(frame, (0, 25), frame)
            canvas.paste(frame, (frame.width, 25), frame)
            ImageDraw.Draw(canvas).text((5, 5), f"{name} {now-100:.2f}s / {percent}%", fill="#29363c")
            if not phases or phases[-1]["clip"] != name:
                phases.append({"clip": name, "time": round(now-100, 3)})
                canvas.save(output / f"{len(phases):02d}-{name}.png")
            if index % 2 == 0:
                frames.append(canvas)
        frames[0].save(output / "preview.gif", save_all=True, append_images=frames[1:], duration=67, loop=0, optimize=False)
        names = {phase["clip"] for phase in phases}
        report = {"phases": phases, "errors": errors, "percent": percent, "choice": choice,
                  "finished": window.rest_session.phase == RestPhase.IDLE}
        report["ok"] = (not errors and report["finished"] and
                        {"rest-stretch", "rest-look", "rest-cup-enter", "rest-cup-hold", "rest-cup-close"} <= names)
        return report
    finally:
        window.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    reports = [replay(args.output / f"{percent}-{choice}", percent, choice)
               for percent, choice in ((60, "later"), (100, "start"), (140, "skip"))]
    report = {"boundary": __doc__, "cases": reports, "ok": all(item["ok"] for item in reports)}
    (args.output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
