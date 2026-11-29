"""One settings window; drafts are validated before any application callback."""

import tkinter as tk
from tkinter import ttk

from lulu_pet.behavior_options import ACTIVITY_LABELS, BehaviorOptions
from lulu_pet.interaction_frequency import LABELS
from lulu_pet.life_reminders import ReminderOptions
from lulu_pet.movement import Point
from lulu_pet.reminder_panel import DISPLAY_POSITIONS, DISPLAY_SIZES, ReminderPanel


class SettingsWindow:
    def __init__(self, root, region, percent, display_id, confined, throwable, on_apply,
                 frequency="occasional", on_frequency=None, quiet=False, work=False,
                 break_minutes=50, rest_minutes=2, on_rest_settings=None,
                 reminder_options=None, on_reminders=None, on_done=None, on_mute=None, on_back=None,
                 on_preview=None, behavior=None, on_behavior=None, modes=None, on_modes=None,
                 bond_label="", on_close=None, on_story=None):
        self.window = tk.Toplevel(root)
        self.window.transient(root)
        self.window.title("噜噜设置")
        self.window.attributes("-topmost", True)
        self.window.resizable(False, False)
        self.on_apply, self.on_frequency = on_apply, on_frequency
        self.on_rest_settings, self.on_reminders = on_rest_settings, on_reminders
        self.on_behavior, self.on_modes, self.on_close = on_behavior, on_modes, on_close
        self.current_desktop = (percent, display_id, confined, throwable)
        self.current_rest = (break_minutes, rest_minutes)
        self.frequency_value = frequency
        self.behavior = behavior or BehaviorOptions()
        self.current_modes = dict(modes or {"quiet": quiet, "work": work})
        self.current_reminders = (reminder_options or ReminderOptions(), break_minutes, rest_minutes)
        self.ids = [display.id for display in region.displays]
        self.error_var = tk.StringVar(self.window)
        self.feedback_var = tk.StringVar(self.window)
        self.size_var = tk.DoubleVar(self.window, percent)
        self.size_text = tk.StringVar(self.window, f"{percent}%")
        self.display_var = tk.StringVar(self.window)
        self.confine_var = tk.BooleanVar(self.window, confined)
        self.throw_var = tk.BooleanVar(self.window, throwable)
        frame = ttk.Frame(self.window, padding=12)
        frame.pack(fill="both", expand=True)
        self.notebook = ttk.Notebook(frame)
        self.notebook.pack(fill="both", expand=True)
        self.pages = {}
        for name, title in (("appearance", "外观与屏幕"), ("companion", "陪伴"), ("reminders", "提醒")):
            page = ttk.Frame(self.notebook, padding=12 if name != "reminders" else 0)
            self.pages[name] = page
            self.notebook.add(page, text=title)
        appearance = self.pages["appearance"]
        ttk.Label(appearance, text="大小").grid(row=0, column=0, sticky="w")
        ttk.Label(appearance, textvariable=self.size_text, width=6, anchor="e").grid(row=0, column=1, sticky="e")
        self.slider = ttk.Scale(appearance, from_=60, to=140, variable=self.size_var, length=300,
                                command=lambda value: self.size_text.set(f"{round(float(value))}%"))
        self.slider.grid(row=1, columnspan=2, pady=(8, 16), sticky="ew")
        ttk.Label(appearance, text="屏幕").grid(row=2, column=0, sticky="w")
        self.display_box = ttk.Combobox(appearance, textvariable=self.display_var, state="readonly", width=32)
        self.display_box.grid(row=3, columnspan=2, pady=(8, 12), sticky="ew")
        self.update_displays(region, display_id)
        ttk.Checkbutton(appearance, text="只待在当前屏幕", variable=self.confine_var).grid(row=4, columnspan=2, sticky="w", pady=4)
        ttk.Checkbutton(appearance, text="允许抛掷噜噜", variable=self.throw_var).grid(row=5, columnspan=2, sticky="w", pady=4)
        companion = self.pages["companion"]
        ttk.Label(companion, text="自主互动频率").grid(row=0, column=0, sticky="w", pady=5)
        self.frequency_keys = list(LABELS)
        self.frequency_box = ttk.Combobox(companion, values=list(LABELS.values()), state="readonly", width=14)
        self.frequency_box.current(self.frequency_keys.index(frequency))
        self.frequency_box.grid(row=0, column=1, sticky="e")
        self.preferred_labels = {"auto": "自然选择", **ACTIVITY_LABELS}
        self.less_labels = {"none": "不限制", **ACTIVITY_LABELS}
        self.preferred_var = tk.StringVar(self.window, self.preferred_labels[self.behavior.preferred])
        self.less_var = tk.StringVar(self.window, self.less_labels[self.behavior.less])
        for row, label, var, choices in ((1, "更喜欢", self.preferred_var, self.preferred_labels),
                                         (2, "少出现", self.less_var, self.less_labels)):
            ttk.Label(companion, text=label).grid(row=row, column=0, sticky="w", pady=5)
            ttk.Combobox(companion, textvariable=var, values=list(choices.values()), state="readonly", width=14).grid(row=row, column=1, sticky="e")
        self.reduced_var = tk.BooleanVar(self.window, self.behavior.reduced_motion)
        ttk.Checkbutton(companion, text="减少动效", variable=self.reduced_var).grid(row=3, columnspan=2, sticky="w", pady=(8, 10))
        self.speech_var = tk.BooleanVar(self.window, self.behavior.speech_enabled)
        ttk.Checkbutton(companion, text="互动短气泡", variable=self.speech_var).grid(row=4, columnspan=2, sticky="w", pady=4)
        ttk.Separator(companion).grid(row=5, columnspan=2, sticky="ew", pady=5)
        self.mode_vars = {name: tk.BooleanVar(self.window, value) for name, value in self.current_modes.items()}
        mode_labels = {"chase": "允许追鼠标", "quiet": "安静模式", "work": "陪我工作",
                       "paused": "暂停动作", "observation": "纯观赏"}
        for row, (name, var) in enumerate(self.mode_vars.items(), 6):
            ttk.Checkbutton(companion, text=mode_labels[name], variable=var,
                            state="normal" if on_modes else "disabled").grid(row=row, columnspan=2, sticky="w", pady=2)
        self.story_buttons = {}
        for column, (key, label) in enumerate((("cup", "扶稳小杯子"), ("gift", "给你小橘子"))):
            button = ttk.Button(companion, text=label, command=lambda name=key: on_story(name),
                                state="normal" if on_story else "disabled")
            button.grid(row=11, column=column, sticky="ew", padx=2, pady=(8, 2))
            self.story_buttons[key] = button
        self.mode_status = tk.StringVar(self.window)
        ttk.Label(companion, textvariable=self.mode_status, wraplength=330).grid(row=12, columnspan=2, sticky="w", pady=6)
        ttk.Label(companion, text=bond_label, wraplength=330).grid(row=13, columnspan=2, sticky="w", pady=5)
        self.mode_summary = tk.StringVar(self.window)
        ttk.Label(companion, textvariable=self.mode_summary, wraplength=360,
                  foreground="#176144").grid(row=14, columnspan=2, sticky="w", pady=5)
        noop = lambda *args: None
        self.reminders = ReminderPanel(root, self.current_reminders[0], break_minutes, rest_minutes,
                                       on_reminders or noop, on_done or noop, on_mute or noop, on_back or noop,
                                       region.display(display_id).work, parent=self.pages["reminders"], host=self.window,
                                       on_preview=on_preview)
        self.break_var, self.rest_var = self.reminders.rest_interval, self.reminders.rest_minutes
        ttk.Label(frame, textvariable=self.error_var, foreground="#a32828", wraplength=360).pack(fill="x", pady=(6, 0))
        ttk.Label(frame, textvariable=self.feedback_var, foreground="#176144", wraplength=360).pack(fill="x")
        self._watch_drafts()
        self._apply_readability(frame)
        self._refresh_mode_summary()
        controls = ttk.Frame(frame)
        controls.pack(fill="x", pady=(8, 0))
        ttk.Button(controls, text="应用", command=self.apply).pack(side="left")
        ttk.Button(controls, text="关闭", command=self.close).pack(side="right")
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.bind("<Escape>", lambda event: self.close())
        self.window.update_idletasks()
        area = region.display(display_id).work
        border = max(0, self.window.winfo_rootx()-self.window.winfo_x())
        caption = max(0, self.window.winfo_rooty()-self.window.winfo_y())
        width = self.window.winfo_reqwidth()+2*border
        height = self.window.winfo_reqheight()+caption+border
        point = area.clamp(Point(root.winfo_x()-width//2, root.winfo_y()-height//2), width, height)
        self.window.geometry(f"+{point.x}+{point.y}")

    def _watch_drafts(self):
        variables = [self.size_var, self.display_var, self.confine_var, self.throw_var,
                     self.preferred_var, self.less_var, self.reduced_var, self.speech_var,
                     *self.mode_vars.values()]
        names = ("water_enabled", "toilet_enabled", "water_minutes", "toilet_minutes",
                 "schedule", "weekdays", "private", "standard", "start", "end",
                 "rest_interval", "rest_minutes", "display_size", "display_position")
        variables.extend(getattr(self.reminders, name) for name in names)
        variables.extend(self.reminders.extra_draft_vars())
        for variable in variables:
            variable.trace_add("write", self._clear_feedback)
        for box in (self.display_box, self.frequency_box):
            box.bind("<<ComboboxSelected>>", self._clear_feedback)

    def _clear_feedback(self, *args):
        self.feedback_var.set("")

    def _apply_readability(self, container):
        style = ttk.Style(self.window)
        prefix = f"LuluSettings{id(self)}"
        style.configure(prefix + ".TButton", font=self.reminders.body_font, padding=(7, 5))
        style.configure(prefix + ".TCheckbutton", font=self.reminders.body_font)

        def apply(widget):
            for child in widget.winfo_children():
                if isinstance(child, ttk.Button):
                    child.configure(style=prefix + ".TButton")
                elif isinstance(child, ttk.Checkbutton):
                    child.configure(style=prefix + ".TCheckbutton")
                elif isinstance(child, (ttk.Label, ttk.Entry, ttk.Spinbox, ttk.Combobox)):
                    child.configure(font=self.reminders.body_font)
                apply(child)

        apply(container)
        for label in self.reminders.remaining_labels.values():
            label.configure(font=self.reminders.emphasis_font)
        style.configure(prefix + ".TNotebook.Tab", font=self.reminders.body_font, padding=(10, 6))
        self.notebook.configure(style=prefix + ".TNotebook")

    def _refresh_mode_summary(self):
        active = [label for name, label in (("quiet", "安静"), ("work", "工作"),
                                            ("paused", "暂停"), ("observation", "纯观赏"))
                  if self.current_modes.get(name)]
        details = [LABELS[self.frequency_value] + "频率"]
        if self.behavior.reduced_motion:
            details.append("减少动效")
        if self.current_modes.get("chase") is False:
            details.append("不追鼠标")
        self.mode_summary.set("当前：" + ("＋".join(active) if active else "日常陪伴")
                              + " · " + " · ".join(details))

    def select_page(self, name):
        self.notebook.select(self.pages[name])

    def update_displays(self, region, display_id):
        self.ids = [display.id for display in region.displays]
        names = [f"{index+1}  {display.work.width} x {display.work.height}" + ("  主屏" if display.primary else "")
                 for index, display in enumerate(region.displays)]
        self.display_box.configure(values=names)
        self.display_box.current(self.ids.index(display_id) if display_id in self.ids else 0)

    def sync_live(self, options, interval, minutes, frequency, modes, behavior):
        def sync(var, old, new):
            if var.get() == old and old != new:
                var.set(new)

        old_options, old_interval, old_minutes = self.current_reminders
        for name in ("water_enabled", "toilet_enabled"):
            sync(getattr(self.reminders, name), getattr(old_options, name), getattr(options, name))
        for name in ("water_minutes", "toilet_minutes"):
            sync(getattr(self.reminders, name), str(getattr(old_options, name)), str(getattr(options, name)))
        for variable, field in (("schedule", "schedule_enabled"), ("weekdays", "weekdays_only"),
                                ("private", "private_toilet"), ("standard", "standard_window")):
            sync(getattr(self.reminders, variable), getattr(old_options, field), getattr(options, field))
        sync(self.reminders.display_size, DISPLAY_SIZES[old_options.display_size], DISPLAY_SIZES[options.display_size])
        sync(self.reminders.display_position, DISPLAY_POSITIONS[old_options.display_position],
             DISPLAY_POSITIONS[options.display_position])
        for variable, field in (("start", "start_minute"), ("end", "end_minute")):
            old, new = getattr(old_options, field), getattr(options, field)
            sync(getattr(self.reminders, variable), f"{old//60:02d}:{old%60:02d}", f"{new//60:02d}:{new%60:02d}")
        self.reminders.sync_extra(sync, old_options, options)
        sync(self.break_var, str(old_interval), str(interval))
        sync(self.rest_var, str(old_minutes), str(minutes))
        if self.frequency_box.get() == LABELS[self.frequency_value] and frequency != self.frequency_value:
            self.frequency_box.current(self.frequency_keys.index(frequency))
        self.frequency_value = frequency
        for name, value in modes.items():
            if name in self.mode_vars:
                sync(self.mode_vars[name], self.current_modes[name], value)
        self.current_modes = dict(modes)
        sync(self.reduced_var, self.behavior.reduced_motion, behavior.reduced_motion)
        sync(self.speech_var, self.behavior.speech_enabled, behavior.speech_enabled)
        sync(self.preferred_var, self.preferred_labels[self.behavior.preferred], self.preferred_labels[behavior.preferred])
        sync(self.less_var, self.less_labels[self.behavior.less], self.less_labels[behavior.less])
        self.behavior = behavior
        self.current_reminders = (options, interval, minutes)
        self.current_rest = (interval, minutes)
        self.reminders.options = options
        self._refresh_mode_summary()

    def apply(self):
        try:
            reminders = self.reminders.values()
            desktop = (max(60, min(140, round(self.size_var.get()))), self.ids[self.display_box.current()],
                       bool(self.confine_var.get()), bool(self.throw_var.get()))
            frequency = self.frequency_keys[self.frequency_box.current()]
            behavior = BehaviorOptions(next(key for key, label in self.preferred_labels.items() if label == self.preferred_var.get()),
                                       next(key for key, label in self.less_labels.items() if label == self.less_var.get()),
                                       self.reduced_var.get(), self.speech_var.get())
            modes = {name: var.get() for name, var in self.mode_vars.items()}
        except (ValueError, tk.TclError, IndexError, StopIteration):
            self.feedback_var.set("")
            self.error_var.set("请检查时间和整数间隔；更喜欢与少出现不能选择同一项。")
            return
        self.error_var.set("")
        has_changes = (desktop != self.current_desktop or frequency != self.frequency_value
                       or behavior != self.behavior or modes != self.current_modes
                       or reminders != self.current_reminders)
        if desktop != self.current_desktop:
            self.on_apply(*desktop)
            self.current_desktop = desktop
        if frequency != self.frequency_value and self.on_frequency:
            self.on_frequency(frequency)
            self.frequency_value = frequency
        if behavior != self.behavior and self.on_behavior:
            self.on_behavior(behavior)
            self.behavior = behavior
        if modes != self.current_modes and self.on_modes:
            changed = {name: value for name, value in modes.items() if value != self.current_modes[name]}
            actual = self.on_modes(changed)
            self.current_modes = actual if isinstance(actual, dict) else modes
            for name, value in self.current_modes.items():
                self.mode_vars[name].set(value)
        if reminders != self.current_reminders:
            if self.on_reminders:
                self.on_reminders(*reminders)
            elif reminders[1:] != self.current_rest and self.on_rest_settings:
                self.on_rest_settings(*reminders[1:])
            self.current_reminders = reminders
            self.current_rest = reminders[1:]
            self.reminders.options = reminders[0]
        self._refresh_mode_summary()
        self.feedback_var.set("设置已应用" if has_changes else "没有待应用的修改")

    def close(self):
        if self.window.winfo_exists():
            if self.on_close:
                self.on_close()
            self.window.destroy()
