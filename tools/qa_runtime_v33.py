"""Measure the real mapped Tk render loop for the V3.3 production actions."""

import argparse
import hashlib
import json
from pathlib import Path
import statistics
import sys
import time
import tkinter as tk
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from PIL import ImageTk
from lulu_pet.pet_window import PetWindow
from lulu_pet.companion import Action


def measure(action, percent):
    root = tk.Tk()
    window = PetWindow(root, ROOT/"assets/lulu")
    window._apply_desktop_options(percent, window.display_id, True, False)
    root.update()
    stamps, costs, hashes, clips, errors = [], [], set(), set(), []
    original = window._show_current_frame
    root.report_callback_exception = lambda *items: errors.append(str(items))

    def paint():
        start = time.perf_counter()
        original()
        costs.append((time.perf_counter()-start)*1000)
        stamps.append(start)
        if window.animator.dense_token:
            clips.add(window.animator.dense_token[0])
        if len(stamps) % 4 == 0:
            hashes.add(hashlib.sha256(ImageTk.getimage(window.display_frame).tobytes()).hexdigest())

    window._show_current_frame = paint
    if action == "dance":
        window._play_from_menu(Action.DANCE)
    elif action == "touch":
        def event(x):
            return SimpleNamespace(x_root=window.label.winfo_rootx()+round(x*window.render_scale),
                                   y_root=window.label.winfo_rooty()+round(75*window.render_scale))
        window._on_press(event(96))
        root.after(600, lambda: window._on_drag(event(103)))
        root.after(1000, lambda: window._on_drag(event(94)))
        root.after(2500, lambda: window._on_release(event(94)))
    else:
        window._set_nest()
        window._rest_from_menu()
    root.after(8500, window.close)
    root.mainloop()
    intervals = [(b-a)*1000 for a,b in zip(stamps[3:], stamps[4:]) if b-a > 0.005]
    p95 = lambda values: sorted(values)[min(len(values)-1, int(len(values)*0.95))]
    report = {"action": action, "percent": percent, "frames": len(stamps), "fps": 1000/statistics.mean(intervals),
              "interval_p95_ms": p95(intervals), "render_p95_ms": p95(costs),
              "max_interval_ms": max(intervals), "distinct_sampled_frames": len(hashes),
              "clips": sorted(clips), "errors": errors}
    required = {"dance": {"dance-hop", "dance-outro"}, "touch": {"touch-relax-hold", "touch-nuzzle"},
                "nest": {"nest-settle", "nest-loop"}}[action]
    report["ok"] = not errors and report["fps"] >= 22 and report["interval_p95_ms"] <= 65 and len(hashes) >= 10 and required <= clips
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cases = [measure(action, percent) for action, percent in (("dance", 100), ("dance", 140), ("touch", 100), ("nest", 140))]
    report = {"boundary": __doc__, "cases": cases, "ok": all(case["ok"] for case in cases)}
    args.output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
