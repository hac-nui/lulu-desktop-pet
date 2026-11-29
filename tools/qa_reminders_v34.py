"""Native UI target with isolated data; explicit QA buttons only accelerate due dates."""

import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys
import time
import tkinter as tk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from lulu_pet.companion import Action, begin
from lulu_pet.displays import enable_dpi_awareness
from lulu_pet.pet_state import PetMood
from lulu_pet.pet_window import PetWindow
from lulu_pet.work_buddy import WorkBuddy


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    enable_dpi_awareness()
    root = tk.Tk()
    pet = PetWindow(root, ROOT/"assets/lulu")
    root.overrideredirect(False)
    root.title("Lulu reminders QA")
    root.geometry("+500+450")
    report = {"boundary": __doc__, "events": [], "states": [], "errors": []}
    original_response = pet.life.respond

    def save():
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")

    def respond(kind, response, token):
        result = original_response(kind, response, token)
        report["events"].append({"kind": kind, "response": response, "accepted": result})
        save()
        return result
    pet.life.respond = respond

    def force_offer(kinds=("water", "toilet", "rest"), sip=False):
        if pet.life.panel:
            pet.life.panel.close()
        now = time.monotonic()
        pet._show_interaction(now)
        pet.state = replace(pet.state, work_mode=True, quiet_mode=False, mood=PetMood.IDLE)
        pet.work_buddy = WorkBuddy.new(now, 25)
        pet.life.sync_rest(now)
        pet.life.model.mute_until(None)
        pet.life.model._was_muted = False
        pet.life.model._due = {kind: now for kind in kinds}
        pet.life.model._next_offer_at = now
        pet.life.manual_until = now
        if sip:
            pet.life.water_replies = 2
        pet.companion = begin(pet.companion, Action.NONE, now)
        report["events"].append({"qa": "force due", "kinds": kinds, "sip": sip})
        save()

    controls = tk.Toplevel(root)
    controls.title("Reminder QA Controls")
    controls.geometry("+850+250")
    tk.Button(controls, text="Open reminder panel", command=pet.life.open_panel).pack(fill="x", padx=8, pady=8)
    tk.Button(controls, text="Trigger combined prompt", command=force_offer).pack(fill="x", padx=8, pady=8)
    tk.Button(controls, text="Trigger water sip", command=lambda: force_offer(("water",), True)).pack(fill="x", padx=8, pady=8)
    tk.Button(controls, text="Close QA", command=pet.close).pack(fill="x", padx=8, pady=8)
    pet.life.open_panel()

    def error(*values):
        report["errors"].append(str(values))
        save()
    root.report_callback_exception = error

    def record():
        if pet.closed:
            return
        state = {"action": pet.companion.action.value, "pending": pet.life.model.pending, "away": pet.life.away,
                 "prompt_visible": bool(pet.life.prompt and pet.life.prompt.visible),
                 "panel_visible": pet.life.panel_visible(), "rest": pet.rest_session.phase.value,
                 "muted": bool(pet.life.model.muted_until and time.time() < pet.life.model.muted_until)}
        if not report["states"] or state != report["states"][-1]:
            report["states"].append(state)
            save()
        root.after(200, record)
    root.after(200, record)
    root.after(240000, pet.close)
    root.mainloop()
    save()


if __name__ == "__main__":
    main()
