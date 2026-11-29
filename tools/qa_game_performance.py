"""Measure mapped Tk chase/carry rendering while the real physics round runs."""

import argparse
import json
from pathlib import Path
import statistics
import sys
import time
import tkinter as tk

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lulu_pet.fetch_game import FetchPhase
from lulu_pet.movement import Point
from lulu_pet.pet_window import PetWindow


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = tk.Tk()
    window = PetWindow(root, Path(__file__).resolve().parents[1] / "assets" / "lulu")
    root.geometry("+650+360")
    original = window._show_current_frame
    stamps = {"chase": [], "carry": []}
    costs = {"chase": [], "carry": []}
    round_ref = []

    def paint():
        phase = window.fetch_game.phase.value if window.fetch_game else "none"
        start = time.perf_counter()
        original()
        if phase in stamps:
            stamps[phase].append(start)
            costs[phase].append((time.perf_counter() - start) * 1000)

    def toss():
        game = window.fetch_game
        if game is None or game.phase != FetchPhase.READY:
            return
        round_ref.append(game)
        point = game.ball_position
        window._grab_toy(point)
        endpoint = Point(point.x - 100, point.y - 100)
        window._drag_toy(endpoint)
        window._release_toy(endpoint)

    window._show_current_frame = paint
    root.after(250, window._start_fetch)
    root.after(1800, toss)
    root.after(16000, window.close)
    root.mainloop()
    report = {}
    for phase, values in stamps.items():
        intervals = [(b - a) * 1000 for a, b in zip(values, values[1:])]
        ordered = sorted(intervals)
        report[phase] = {
            "frames": len(values),
            "fps": 1000 / statistics.mean(intervals) if intervals else 0,
            "interval_p95_ms": ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))] if ordered else 9999,
            "render_max_ms": max(costs[phase], default=9999),
        }
    report["delivered"] = bool(round_ref and round_ref[0].delivered)
    report["success"] = bool(round_ref and round_ref[0].success)
    report["ok"] = (report["success"] and all(report[p]["fps"] >= 22 and report[p]["interval_p95_ms"] <= 65
                                                 for p in ("chase", "carry")))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
