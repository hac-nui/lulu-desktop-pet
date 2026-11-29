"""User-controlled reminder overview and settings; no tracking or health history."""

from dataclasses import replace
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from lulu_pet.window_styles import UI_FONT

from lulu_pet.life_reminders import CALENDAR_KINDS
from lulu_pet.movement import Point


def parse_time(value):
    parts = value.split(":")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise ValueError("时间请填写为 HH:MM")
    hour, minute = map(int, parts)
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        raise ValueError("时间范围是 00:00–23:59")
    return hour*60 + minute


DISPLAY_SIZES = {"compact": "小号", "prominent": "中号", "large": "大号"}
DISPLAY_POSITIONS = {"top_center": "顶部居中", "top_right": "右上角", "pet": "跟随噜噜", "center": "屏幕中央"}
EXTRA_INTERVALS = {"look_far": "远眺", "move": "起来活动"}
FIXED_TIMES = {"meal": "吃饭", "work_end": "收工"}
TIME_LABELS = ("一", "二", "三", "四", "五", "六", "日")


def format_time(minute):
    return f"{minute//60:02d}:{minute%60:02d}"


class ReminderPanel:
    def __init__(self, root, options, rest_interval, rest_minutes, on_apply, on_done, on_mute, on_back, area,
                 parent=None, host=None, on_preview=None):
        self.embedded = parent is not None
        self.window = host if self.embedded else tk.Toplevel(root)
        if not self.embedded:
            self.window.transient(root)
            self.window.title("噜噜生活提醒")
            self.window.attributes("-topmost", True)
            self.window.resizable(False, False)
        self.on_apply, self.options = on_apply, options
        self.water_enabled = tk.BooleanVar(self.window, options.water_enabled)
        self.toilet_enabled = tk.BooleanVar(self.window, options.toilet_enabled)
        self.water_minutes = tk.StringVar(self.window, str(options.water_minutes))
        self.toilet_minutes = tk.StringVar(self.window, str(options.toilet_minutes))
        self.schedule = tk.BooleanVar(self.window, options.schedule_enabled)
        self.weekdays = tk.BooleanVar(self.window, options.weekdays_only)
        self.private = tk.BooleanVar(self.window, options.private_toilet)
        self.standard = tk.BooleanVar(self.window, options.standard_window)
        self.display_size = tk.StringVar(self.window, DISPLAY_SIZES[options.display_size])
        self.display_position = tk.StringVar(self.window, DISPLAY_POSITIONS[options.display_position])
        self.start = tk.StringVar(self.window, f"{options.start_minute//60:02d}:{options.start_minute%60:02d}")
        self.end = tk.StringVar(self.window, f"{options.end_minute//60:02d}:{options.end_minute%60:02d}")
        self.rest_interval = tk.StringVar(self.window, str(rest_interval))
        self.rest_minutes = tk.StringVar(self.window, str(rest_minutes))
        self.extra_enabled = {
            kind: tk.BooleanVar(self.window, getattr(options, kind + "_enabled"))
            for kind in (*EXTRA_INTERVALS, *CALENDAR_KINDS)
        }
        self.extra_minutes = {
            kind: tk.StringVar(self.window, str(getattr(options, kind + "_minutes")))
            for kind in EXTRA_INTERVALS
        }
        self.calendar_times = {
            kind: tk.StringVar(self.window, format_time(getattr(options, kind + "_minute")))
            for kind in CALENDAR_KINDS
        }
        self.calendar_days = {
            kind: tuple(tk.BooleanVar(self.window, day in getattr(options, kind + "_days")) for day in range(7))
            for kind in CALENDAR_KINDS
        }
        self.error, self.status = tk.StringVar(self.window), tk.StringVar(self.window)
        container = ttk.Frame(parent if self.embedded else self.window, padding=12)
        container.pack(fill="both", expand=True)
        sizes = ttk.Frame(container)
        sizes.pack(fill="x", pady=(0, 6))
        ttk.Label(sizes, text="提醒样式").pack(side="left", padx=(0, 8))
        size_group = tk.Frame(sizes, background="#e6e8eb", padx=3, pady=3)
        size_group.pack(side="left")
        self.size_buttons = {}
        for key, text in DISPLAY_SIZES.items():
            choice = tk.Radiobutton(size_group, text=text, value=text, variable=self.display_size,
                                    command=on_preview, indicatoron=False, relief="flat", offrelief="flat",
                                    overrelief="flat", borderwidth=0, highlightthickness=1,
                                    highlightbackground="#e6e8eb", highlightcolor="#466583",
                                    background="#e6e8eb", activebackground="#f5f6f7",
                                    selectcolor="#ffffff", foreground="#23313d", activeforeground="#152b42",
                                    width=4, padx=4, pady=2, cursor="hand2", takefocus=True)
            choice.pack(side="left")
            self.size_buttons[key] = choice
        self.preview_button = ttk.Button(sizes, text="预览提醒", command=on_preview,
                                         state="normal" if on_preview else "disabled")
        self.preview_button.pack(side="right")
        self.preview_status = tk.StringVar(self.window)
        preview_message = ttk.Label(container, textvariable=self.preview_status, wraplength=360)
        def show_preview_status(*_):
            if self.preview_status.get():
                preview_message.pack(after=sizes, fill="x", pady=(0, 4))
            else:
                preview_message.pack_forget()
        self.preview_status.trace_add("write", show_preview_status)
        tabs = ttk.Notebook(container)
        self.notebook = tabs
        tabs.pack(fill="both", expand=True)
        overview, settings = ttk.Frame(tabs, padding=10), ttk.Frame(tabs, padding=10)
        tabs.add(overview, text="下一次提醒")
        tabs.add(settings, text="提醒设置")
        more = ttk.Frame(tabs, padding=10)
        tabs.add(more, text="更多提醒")
        self.body_font = tkfont.Font(self.window, family=UI_FONT, size=11)
        self.emphasis_font = tkfont.Font(self.window, family=UI_FONT, size=11, weight="bold")
        self.remaining = {kind: tk.StringVar(self.window) for kind in ("water", "toilet", "rest", *EXTRA_INTERVALS, *FIXED_TIMES)}
        self.remaining_labels = {}
        self.done_buttons = {}
        overview_items = (
            ("water", "喝水", "刚喝过水"), ("toilet", "如厕 / 起身", "刚休息过"), ("rest", "工作休息", "已休息过"),
            ("look_far", "远眺", "刚远眺过"), ("move", "起来活动", "刚活动过"),
            ("meal", "吃饭", None), ("work_end", "收工", None),
        )
        for row, (kind, label, done) in enumerate(overview_items):
            ttk.Label(overview, text=label).grid(row=row, column=0, sticky="w", pady=2)
            countdown = ttk.Label(overview, textvariable=self.remaining[kind], width=24, anchor="center")
            countdown.grid(row=row, column=1, padx=10)
            self.remaining_labels[kind] = countdown
            if done:
                button = ttk.Button(overview, text=done, command=lambda value=kind: on_done(value))
                button.grid(row=row, column=2, sticky="e")
                self.done_buttons[kind] = button
        bottom = len(overview_items)
        ttk.Separator(overview).grid(row=bottom, columnspan=3, sticky="ew", pady=8)
        ttk.Label(overview, text="免打扰").grid(row=bottom+1, column=0, sticky="w")
        self.mute_buttons = {}
        for column, (value, label) in enumerate(((30, "30分钟"), (60, "1小时"), ("today", "今天"))):
            button = ttk.Button(overview, text=label, command=lambda item=value: on_mute(item))
            button.grid(row=bottom+2, column=column, padx=2, pady=6, sticky="ew")
            self.mute_buttons[value] = button
        ttk.Button(overview, text="结束免打扰", command=lambda: on_mute(None)).grid(row=bottom+3, column=0, columnspan=2, sticky="w", pady=4)
        self.back_button = ttk.Button(overview, text="我回来啦", command=on_back)
        self.back_button.grid(row=bottom+3, column=2, sticky="e")
        ttk.Label(overview, textvariable=self.status, wraplength=360).grid(row=bottom+4, columnspan=3, sticky="w", pady=5)

        for row, (label, enabled, minutes) in enumerate((("喝水提醒", self.water_enabled, self.water_minutes),
                                                       ("如厕提醒", self.toilet_enabled, self.toilet_minutes))):
            ttk.Checkbutton(settings, text=label, variable=enabled).grid(row=row, column=0, sticky="w", pady=6)
            ttk.Spinbox(settings, from_=1, to=240, textvariable=minutes, width=7).grid(row=row, column=1, sticky="e")
            ttk.Label(settings, text="分钟").grid(row=row, column=2, padx=5)
        ttk.Checkbutton(settings, text="限定提醒时段", variable=self.schedule).grid(row=2, columnspan=3, sticky="w", pady=6)
        times = ttk.Frame(settings)
        times.grid(row=3, columnspan=3, sticky="w")
        ttk.Entry(times, textvariable=self.start, width=7).pack(side="left")
        ttk.Label(times, text=" 至 ").pack(side="left")
        ttk.Entry(times, textvariable=self.end, width=7).pack(side="left")
        ttk.Checkbutton(settings, text="仅周一至周五", variable=self.weekdays).grid(row=4, columnspan=3, sticky="w", pady=6)
        ttk.Checkbutton(settings, text="将如厕提示显示为起身休息", variable=self.private).grid(row=5, columnspan=3, sticky="w", pady=6)
        ttk.Separator(settings).grid(row=6, columnspan=3, sticky="ew", pady=8)
        ttk.Label(settings, text="工作休息间隔（0关闭）").grid(row=7, column=0, sticky="w", pady=6)
        ttk.Spinbox(settings, from_=0, to=180, textvariable=self.rest_interval, width=7).grid(row=7, column=1, sticky="e")
        ttk.Label(settings, text="每次休息时长").grid(row=8, column=0, sticky="w", pady=6)
        ttk.Spinbox(settings, from_=1, to=30, textvariable=self.rest_minutes, width=7).grid(row=8, column=1, sticky="e")
        for row in (7, 8):
            ttk.Label(settings, text="分钟").grid(row=row, column=2, padx=5)
        ttk.Label(settings, text="提醒位置").grid(row=10, column=0, sticky="w", pady=6)
        ttk.Combobox(settings, textvariable=self.display_position, values=list(DISPLAY_POSITIONS.values()),
                     state="readonly", width=12).grid(row=10, column=1, columnspan=2, sticky="w")
        ttk.Checkbutton(settings, text="标准窗口提醒", variable=self.standard).grid(row=11, columnspan=3, sticky="w", pady=6)
        ttk.Label(settings, textvariable=self.error, foreground="#a32828", wraplength=360).grid(row=12, columnspan=3, sticky="w", pady=5)
        self._build_extra_settings(more)
        if not self.embedded:
            controls = ttk.Frame(container)
            controls.pack(fill="x", pady=(10, 0))
            ttk.Button(controls, text="应用", command=self.apply).pack(side="left")
            ttk.Button(controls, text="关闭", command=self.close).pack(side="right")
            self.window.protocol("WM_DELETE_WINDOW", self.close)
            self.window.bind("<Escape>", lambda event: self.close())
        self._apply_readability(container)
        if not self.embedded:
            self.window.update_idletasks()
            width, height = self.window.winfo_reqwidth(), self.window.winfo_reqheight()
            point = area.clamp(Point(root.winfo_x()-width//2, root.winfo_y()-height//2), width, height)
            self.window.geometry(f"+{point.x}+{point.y}")

    def _build_extra_settings(self, parent):
        for row, (kind, label) in enumerate(EXTRA_INTERVALS.items()):
            ttk.Checkbutton(parent, text=label, variable=self.extra_enabled[kind]).grid(row=row, column=0, sticky="w", pady=6)
            ttk.Spinbox(parent, from_=1, to=240, textvariable=self.extra_minutes[kind], width=7).grid(row=row, column=1)
            ttk.Label(parent, text="分钟").grid(row=row, column=2, padx=5)
        ttk.Separator(parent).grid(row=2, columnspan=3, sticky="ew", pady=8)
        ttk.Label(parent, text="定点提醒（本地时间）").grid(row=3, columnspan=3, sticky="w", pady=(0, 6))
        for index, (kind, label) in enumerate(FIXED_TIMES.items()):
            row = 4+2*index
            ttk.Checkbutton(parent, text=label, variable=self.extra_enabled[kind]).grid(row=row, column=0, sticky="w")
            ttk.Entry(parent, textvariable=self.calendar_times[kind], width=7).grid(row=row, column=1)
            days = ttk.Frame(parent)
            days.grid(row=row+1, columnspan=3, sticky="w", pady=(2, 9))
            for weekday, variable in zip(TIME_LABELS, self.calendar_days[kind]):
                ttk.Checkbutton(days, text=weekday, variable=variable).pack(side="left")
        ttk.Label(parent, textvariable=self.error, foreground="#a32828", wraplength=360).grid(
            row=8, columnspan=3, sticky="w", pady=5)

    def extra_draft_vars(self):
        yield from self.extra_enabled.values()
        yield from self.extra_minutes.values()
        yield from self.calendar_times.values()
        for variables in self.calendar_days.values():
            yield from variables

    def sync_extra(self, sync, previous, current):
        for kind, variable in self.extra_enabled.items():
            sync(variable, getattr(previous, kind + "_enabled"), getattr(current, kind + "_enabled"))
        for kind, variable in self.extra_minutes.items():
            sync(variable, str(getattr(previous, kind + "_minutes")), str(getattr(current, kind + "_minutes")))
        for kind, variable in self.calendar_times.items():
            sync(variable, format_time(getattr(previous, kind + "_minute")), format_time(getattr(current, kind + "_minute")))
            before, after = getattr(previous, kind + "_days"), getattr(current, kind + "_days")
            for day, checked in enumerate(self.calendar_days[kind]):
                sync(checked, day in before, day in after)

    def _apply_readability(self, container):
        style = ttk.Style(self.window)
        button_style = f"LuluReminder{id(self)}.TButton"
        check_style = f"LuluReminder{id(self)}.TCheckbutton"
        style.configure(button_style, font=self.body_font, padding=(7, 5))
        style.configure(check_style, font=self.body_font)

        def apply(widget):
            for child in widget.winfo_children():
                if isinstance(child, ttk.Button):
                    child.configure(style=button_style)
                elif isinstance(child, ttk.Checkbutton):
                    child.configure(style=check_style)
                elif isinstance(child, tk.Radiobutton):
                    child.configure(font=self.body_font)
                elif isinstance(child, (ttk.Label, ttk.Entry, ttk.Spinbox)):
                    child.configure(font=self.body_font)
                apply(child)

        apply(container)
        for label in self.remaining_labels.values():
            label.configure(font=self.emphasis_font)
        style_name = f"LuluReminder{id(self)}.TNotebook"
        style.configure(style_name + ".Tab", font=self.body_font, padding=(10, 6))
        self.notebook.configure(style=style_name)

    def preview_options(self):
        # Preview the visible draft even while an unrelated interval is being typed.
        return replace(self.options,
                       display_size=next(k for k, label in DISPLAY_SIZES.items() if label == self.display_size.get()),
                       display_position=next(k for k, label in DISPLAY_POSITIONS.items() if label == self.display_position.get()),
                       private_toilet=self.private.get(),
                       **{kind+"_enabled": flag.get() for kind, flag in self.extra_enabled.items()})

    def values(self):
        extra = {kind+"_minutes": int(value.get()) for kind, value in self.extra_minutes.items()}
        for kind, value in self.calendar_times.items():
            extra[kind+"_minute"] = parse_time(value.get())
            extra[kind+"_days"] = tuple(day for day, selected in enumerate(self.calendar_days[kind]) if selected.get())
        options = replace(self.preview_options(), water_enabled=self.water_enabled.get(), toilet_enabled=self.toilet_enabled.get(),
                          water_minutes=int(self.water_minutes.get()), toilet_minutes=int(self.toilet_minutes.get()),
                          schedule_enabled=self.schedule.get(), start_minute=parse_time(self.start.get()), end_minute=parse_time(self.end.get()),
                          weekdays_only=self.weekdays.get(), standard_window=self.standard.get(), **extra)
        interval, minutes = int(self.rest_interval.get()), int(self.rest_minutes.get())
        if not 0 <= interval <= 180 or not 1 <= minutes <= 30:
            raise ValueError("工作间隔为0–180，休息时长为1–30分钟")
        return options, interval, minutes

    def apply(self):
        try:
            options, interval, minutes = self.values()
        except (ValueError, tk.TclError):
            self.error.set("请检查时间、间隔和星期。启用的定点提醒至少选择一天。")
            return
        self.on_apply(options, interval, minutes)
        self.options = options
        self.error.set("")

    def update_status(self, status, remaining, away=False):
        if not self.window.winfo_exists():
            return
        if self.status.get() != status:
            self.status.set(status)
        for kind, value in remaining.items():
            if self.remaining[kind].get() != value:
                self.remaining[kind].set(value)
            button = self.done_buttons.get(kind)
            state = "disabled" if value == "关闭" else "normal"
            if button is not None and str(button.cget("state")) != state:
                button.configure(state=state)
        state = "normal" if away else "disabled"
        if str(self.back_button.cget("state")) != state:
            self.back_button.configure(state=state)

    def close(self):
        if self.window.winfo_exists():
            self.window.destroy()
