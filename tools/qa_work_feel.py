"""Production Tk animation with scripted clocks and gestures; not native input."""

from dataclasses import replace
import argparse
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import tkinter as tk
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageTk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from lulu_pet.pet_window import PetWindow
from lulu_pet.life_reminders import ReminderOptions


def replay(percent, output):
    output.mkdir(parents=True)
    root = tk.Tk()
    root.withdraw()
    root.attributes('-alpha', 0)
    pet = PetWindow(root, ROOT/'assets/lulu')
    pet._apply_desktop_options(percent, pet.display_id, True, False)
    root.deiconify()
    root.update_idletasks()
    for job in (pet.frame_job, pet.motion_job, pet.state_job):
        root.after_cancel(job)
    pet.life.model.configure(ReminderOptions(water_enabled=False, toilet_enabled=False), 100)
    frames, phases, errors = [], [], []
    root.report_callback_exception = lambda *items: errors.append(str(items))
    actor_width, actor_height = pet.display_frame.width(), pet.display_frame.height()
    scale = pet.render_scale
    pointer = None

    def event(x, y):
        return SimpleNamespace(x_root=pet.label.winfo_rootx()+x*scale,
                               y_root=pet.label.winfo_rooty()+y*scale)

    try:
        for tick in range(40*30):
            now = 100+tick/30
            with patch('time.monotonic', return_value=now), patch('time.time', return_value=1800000000+now):
                if tick == 0:
                    pet.work_var.set(True)
                    pet._toggle_work()
                if tick == 8*30:
                    pet._on_press(event(96, 75))
                if tick == 10*30:
                    pet._on_release(event(96, 75))
                if tick == 15*30:
                    pet._start_rest_now()
                if tick == 21*30:
                    pet._on_rest_choice('end')
                if tick == 25*30:
                    pet.work_var.set(False)
                    pet._toggle_work()
                if tick == 31*30:
                    pet._feed_from_menu()
                if tick == 32*30:
                    pointer = event(112, 160)
                    pet._on_press(pointer)
                if 32*30 < tick < 34*30:
                    moved = SimpleNamespace(x_root=pointer.x_root+35*scale,
                                            y_root=pointer.y_root+15*scale)
                    pet._on_drag(moved)
                if tick == 34*30:
                    pet._on_release(moved)
                pet._advance_state()
                root.after_cancel(pet.state_job)
                pet._show_current_frame()
            root.update_idletasks()
            actor = ImageTk.getimage(pet.display_frame).convert('RGBA')
            if not actor.getchannel('A').getbbox():
                errors.append('Blank actor')
            name = pet.companion.action.value
            if pet.drag_active:
                name = 'held-meal'
            cell = actor_width+55
            canvas = Image.new('RGB', (2*cell, actor_height+45), '#ffffff')
            canvas.paste(Image.new('RGB', (cell, actor_height+45), '#202326'), (cell, 0))
            for x in (0, cell):
                canvas.paste(actor, (x+25, 28), actor)
            ImageDraw.Draw(canvas).text((5, 5), f'{percent}% {tick/30:.2f}s {name}', fill='#415756')
            if not phases or phases[-1]['action'] != name:
                phases.append({'action': name, 'seconds': round(tick/30, 3)})
                canvas.save(output/f'{len(phases):02d}-{name}.png')
            if tick % 3 == 0:
                frames.append(canvas.convert('P', palette=Image.Palette.ADAPTIVE, colors=128))
        frames[0].save(output/'preview.gif', save_all=True, append_images=frames[1:], duration=100, loop=0)
        names = {phase['action'] for phase in phases}
        required = {'work_begin', 'work_breathe', 'cuddle', 'work_end', 'held-meal', 'feed'}
        return {'percent': percent, 'phases': phases, 'errors': errors,
                'ok': not errors and required <= names, 'missing': sorted(required-names)}
    finally:
        pet.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT/'runs/lulu-v3.7-20261024/work-replay')
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=False)
    cases = [replay(percent, output/str(percent)) for percent in (60, 100, 140)]
    report = {'boundary': __doc__, 'cases': cases, 'ok': all(case['ok'] for case in cases),
              'source_sha256': {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in (ROOT/'src').rglob('*.py')}}
    (output/'validation.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report['ok'] else 1)
