"""Real-clock mapped invisible Tk replay; not native mouse or focus evidence."""

import argparse
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys
import time
import tkinter as tk
from types import SimpleNamespace


parser = argparse.ArgumentParser()
parser.add_argument('--source', type=Path, required=True)
parser.add_argument('--assets', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--scenario', choices=('drag', 'stories'), required=True)
parser.add_argument('--seconds', type=int, default=65)
args = parser.parse_args()
project = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project / 'tools'))
sys.path.insert(0, str(args.source.resolve()))
from benchmark_lulu import memory_mib
from lulu_pet.displays import enable_dpi_awareness
from lulu_pet.pet_window import PetWindow
from lulu_pet.window_styles import set_noactivate

enable_dpi_awareness()
root = tk.Tk()
root.withdraw()
root.attributes('-alpha', 0)
window = PetWindow(root, args.assets.resolve())
root.attributes('-alpha', 0)
set_noactivate(root)
root.deiconify()
window.state = replace(window.state, work_mode=True)
root.update_idletasks()
stamps, costs, errors, samples = [], [], [], []
root.report_callback_exception = lambda *items: errors.append(str(items))
original = window._show_current_frame
actions = set()
drag_seen = False
start, cpu = time.perf_counter(), time.process_time()
origin = (window.label.winfo_rootx()+108*window.render_scale,
          window.label.winfo_rooty()+139*window.render_scale)
last = SimpleNamespace(x_root=origin[0], y_root=origin[1])


def paint():
    global drag_seen
    before = time.perf_counter()
    original()
    stamps.append(before)
    costs.append(1000*(time.perf_counter()-before))
    actions.add(window.companion.action.value)
    drag_seen |= window.drag_active


def move():
    global last
    elapsed = time.perf_counter()-start
    last = SimpleNamespace(x_root=origin[0]+75*math.sin(elapsed),
                           y_root=origin[1]+30*math.sin(elapsed*.7))
    window._on_drag(last)
    if not window.closed:
        root.after(33, move)


def story(index=0):
    window._start_cup_story() if index % 2 == 0 else window._start_gift_story()
    if not window.closed:
        root.after(16000, lambda: story(index+1))


def sample():
    samples.append({'seconds': time.perf_counter()-start, 'rss_mib': memory_mib()})


def finish():
    sample()
    if args.scenario == 'drag':
        window._on_release(last)
    window.close()


window._show_current_frame = paint
if args.scenario == 'drag':
    window._on_press(last)
    root.after(100, move)
else:
    root.after(100, story)
root.after(3000, sample)
root.after(args.seconds*1000, finish)
root.mainloop()
elapsed = time.perf_counter()-start
intervals = [1000*(b-a) for a,b in zip(stamps[10:], stamps[11:])]
report = {'boundary': __doc__, 'scenario': args.scenario, 'elapsed_seconds': elapsed,
          'fps': 1000/statistics.mean(intervals),
          'interval_p95_ms': sorted(intervals)[int(.95*len(intervals))],
          'render_p95_ms': sorted(costs)[int(.95*len(costs))],
          'cpu_one_core_percent': 100*(time.process_time()-cpu)/elapsed,
          'render_scale': window.render_scale, 'samples': samples, 'errors': errors,
          'actions': sorted(actions), 'drag_seen': drag_seen,
          'source_sha256': {p.relative_to(args.source).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in args.source.rglob('*.py')}}
report['ok'] = (not errors and report['fps'] >= 22 and report['interval_p95_ms'] <= 65
                and (drag_seen if args.scenario == 'drag' else 'story-cup-steady' in actions))
args.output.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
print(json.dumps({k:report[k] for k in ('scenario','fps','interval_p95_ms','errors','ok')}, indent=2))
raise SystemExit(0 if report['ok'] else 1)
