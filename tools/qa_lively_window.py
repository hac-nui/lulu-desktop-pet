"""Expose the actual pet renderer in a framed window for desktop UI inspection."""

from __future__ import annotations

import sys
import json
import argparse
import tkinter as tk
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from lulu_pet.pet_window import PetWindow


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--log-dir", type=Path)
    args = parser.parse_args()
    root = tk.Tk()
    window = PetWindow(root, Path(__file__).resolve().parents[1] / "assets" / "lulu")
    root.overrideredirect(False)
    root.title("Lulu Interaction QA")
    root.geometry("+600+300")
    log_dir = args.log_dir or Path(__file__).resolve().parents[1] / "runs" / "lulu-lively-2026-10-16"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "qa-input.jsonl"
    original_show = window._show_current_frame
    last_action = None

    def show_and_trace() -> None:
        nonlocal last_action
        original_show()
        if last_action != window.companion.action:
            last_action = window.companion.action
            with log_path.open("a", encoding="utf-8") as output:
                output.write(json.dumps({"kind": "action", "action": last_action.value,
                                         "at": time.monotonic()}) + "\n")

    window._show_current_frame = show_and_trace

    def trace(event: tk.Event) -> None:
        data = {"kind": str(event.type), "event": [event.x, event.y, event.x_root, event.y_root],
                "root_xy": [root.winfo_x(), root.winfo_y()],
                "label_root": [window.label.winfo_rootx(), window.label.winfo_rooty()],
                "size": [root.winfo_width(), root.winfo_height()],
                "action": window.companion.action.value, "dragging": window.drag_active,
                "feed_available_at": window.companion.feed_available_at}
        with log_path.open("a", encoding="utf-8") as output:
            output.write(json.dumps(data) + "\n")

    window.label.bind("<ButtonPress-1>", trace, add="+")
    window.label.bind("<ButtonRelease-1>", trace, add="+")
    root.after(180000, window.close)
    root.mainloop()


if __name__ == "__main__":
    main()
