"""Small nonmodal rest choices, owned by the pet and operated on Tk's thread."""

import tkinter as tk
from tkinter import ttk

from lulu_pet.movement import Point
from lulu_pet.window_styles import forward_overlay_close, set_noactivate, set_tool_window


class RestWindow:
    def __init__(self, root, on_choice):
        self.root = root
        self.on_choice = on_choice
        self.window = tk.Toplevel(root)
        forward_overlay_close(self.window,root)
        self.window.withdraw()
        self.window.title("噜噜休息陪伴")
        self.window.overrideredirect(True)
        self.window.wm_attributes("-topmost", True)
        set_tool_window(self.window)
        self.frame = ttk.Frame(self.window, padding=10, borderwidth=1, relief="solid")
        self.frame.pack(fill="both", expand=True)
        self.text = tk.StringVar(master=self.window)
        ttk.Label(self.frame, textvariable=self.text, anchor="center").grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        self.buttons = [ttk.Button(self.frame, width=9) for _ in range(3)]
        for index in range(3):
            self.frame.columnconfigure(index, weight=1)
        self.visible = False
        self.closed = False
        self.mode = None
        self.geometry = None
        self.width = 280

    def show(self, mode, text, area, suspended=False):
        if self.closed:
            return
        key = mode, suspended
        if key != self.mode:
            options = (("一起休息", "start"), ("10分钟后", "later"), ("这次跳过", "skip")) if mode == "offer" else (
                ("继续" if suspended else "暂停", "resume" if suspended else "pause"), ("结束休息", "end"))
            for index, button in enumerate(self.buttons):
                if index < len(options):
                    label, choice = options[index]
                    button.configure(text=label, command=lambda value=choice: self.on_choice(value))
                    button.grid(row=1, column=index, sticky="ew", padx=2)
                else:
                    button.grid_remove()
            self.mode = key
        if self.text.get() != text:
            self.text.set(text)
        self.window.update_idletasks()
        self.width = max(self.width, self.window.winfo_reqwidth())
        height = max(84, self.window.winfo_reqheight())
        x = self.root.winfo_x() + self.root.winfo_width() // 2 - self.width // 2
        y = self.root.winfo_y() - height - 8
        if y < area.y:
            y = self.root.winfo_y() + self.root.winfo_height() + 8
        position = area.clamp(Point(x, y), self.width, height)
        geometry = f"{self.width}x{height}+{position.x}+{position.y}"
        if geometry != self.geometry:
            self.window.geometry(geometry)
            self.geometry = geometry
        if not self.visible:
            set_noactivate(self.window)
            self.window.deiconify()
            self.visible = True

    def hide(self):
        if not self.closed and self.visible:
            self.window.withdraw()
            self.visible = False

    def close(self):
        if not self.closed:
            self.closed = True
            self.visible = False
            self.window.destroy()
