"""Real mapped Tk performance; due dates and responses are scripted, not native input."""

import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import statistics
import sys
import time
import tkinter as tk

from PIL import ImageTk
from benchmark_lulu import memory_mib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lulu_pet.companion import Action, begin
from lulu_pet.displays import enable_dpi_awareness
from lulu_pet.pet_window import PetWindow


def measure(choice, percent):
    root = tk.Tk()
    pet = PetWindow(root, ROOT / "assets/lulu")
    pet._apply_desktop_options(percent, pet.display_id, True, False)
    root.update()
    stamps, costs, clips, hashes, errors = [], [], set(), set(), []
    report = {}
    root.report_callback_exception = lambda *values: errors.append(str(values))
    original = pet._show_current_frame

    def paint():
        start = time.perf_counter()
        original()
        costs.append((time.perf_counter()-start)*1000)
        stamps.append(start)
        if pet.animator.dense_token:
            clips.add(pet.animator.dense_token[0])
        if len(stamps) % 4 == 0:
            hashes.add(hashlib.sha256(ImageTk.getimage(pet.display_frame).tobytes()).hexdigest())

    pet._show_current_frame = paint
    now = time.monotonic()
    pet.state = replace(pet.state, work_mode=True, quiet_mode=False)
    pet.companion = begin(pet.companion, Action.NONE, now)
    pet.life.model.configure(replace(pet.life.model.options, toilet_enabled=False), now)
    pet.life.model._due["water"] = now
    pet.life.model._next_offer_at = now
    pet.life.water_replies = 2 if choice == "sip" else 0
    cpu, start = time.process_time(), time.perf_counter()
    duration = 18500 if choice == "timeout" else 8500
    if choice != "timeout":
        def respond():
            response = "later" if choice == "later" else "done"
            if not pet.life.respond("water", response, pet.life.model.offer_token):
                errors.append("Scripted response rejected")
        root.after(2000, respond)

    def finish():
        report["warm_working_set_mib"] = memory_mib()
        report["cpu_one_core_percent"] = 100*(time.process_time()-cpu)/(time.perf_counter()-start)
        pet.close()
    root.after(duration, finish)
    root.mainloop()
    intervals = [(b-a)*1000 for a, b in zip(stamps[3:], stamps[4:]) if b-a > 0.005]
    p95 = lambda values: sorted(values)[min(len(values)-1, int(len(values)*0.95))]
    report.update(choice=choice, percent=percent, render_scale=pet.render_scale, frames=len(stamps),
                  fps=1000/statistics.mean(intervals), interval_p95_ms=p95(intervals), render_p95_ms=p95(costs),
                  max_interval_ms=max(intervals), distinct_frames=len(hashes), clips=sorted(clips), errors=errors)
    required = {"rest-cup-enter", "rest-cup-hold", "rest-cup-close"}
    if choice in {"thanks", "sip"}:
        required.add("drink-" + choice)
    report["ok"] = not errors and required <= clips and len(hashes) >= 20 and report["fps"] >= 22 and report["interval_p95_ms"] <= 65
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    enable_dpi_awareness()
    cases = [measure(choice, percent) for choice, percent in
             (("thanks", 60), ("sip", 100), ("sip", 140), ("later", 100), ("timeout", 100))]
    report = {"boundary": __doc__, "cases": cases, "ok": all(case["ok"] for case in cases)}
    args.output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
