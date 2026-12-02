"""A click-through hoop and the compact, nonactivating game controls."""

import tkinter as tk

from lulu_pet.displays import Rect
from lulu_pet.minigames import Hoop
from lulu_pet.movement import Point
from lulu_pet.window_styles import (
    MACOS, UI_FONT, forward_overlay_close, overlay_background, own_overlay_window, repaint_overlay, set_noactivate,
    set_passthrough, sprite_label,
)


PANEL = "#24313b"
TEXT = "#fff4e5"
MUTED = "#d9e4eb"
ACCENT = "#ffd292"


class HoopWindow:
    def __init__(self, root: tk.Tk, hoop: Hoop, color: str):
        from PIL import Image, ImageDraw, ImageTk

        self.window = tk.Toplevel(root)
        forward_overlay_close(self.window, root)
        self.window.withdraw()
        self.window.title("噜噜的篮筐")
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        background = overlay_background(self.window, color)
        rim, padding = max(2, round(hoop.width * 0.055)), max(4, round(hoop.width * 0.06))
        width = hoop.width + 2 * padding
        height = max(22, round(hoop.width * 0.55))
        rim_y = padding + rim
        left, right = padding, padding + hoop.width
        image = Image.new("RGBA", (width, height)) if MACOS else Image.new("RGB", (width, height), color)
        draw = ImageDraw.Draw(image)
        net_left, net_right, net_y = round(width * 0.29), round(width * 0.71), height - padding
        for step in range(0, 6):
            dash = step / 5
            draw.line((left + dash * (right - left), rim_y, net_left + dash * (net_right - net_left), net_y),
                      fill="#ead6b7", width=max(1, rim // 3))
        for step in range(1, 4):
            progress = step / 4
            y = round(rim_y + progress * (net_y - rim_y))
            draw.line((left + (net_left - left) * progress, y, right + (net_right - right) * progress, y),
                      fill="#cfb597", width=max(1, rim // 3))
        draw.line((net_left, net_y, net_right, net_y), fill="#ead6b7", width=max(1, rim // 3))
        draw.rounded_rectangle((left - rim, rim_y - rim, right + rim, rim_y + rim),
                               radius=rim, fill="#f9a455", outline="#824222", width=max(1, rim // 3))
        self.photo = ImageTk.PhotoImage(image, master=root)
        sprite_label(self.window, image=self.photo, background=background, borderwidth=0, highlightthickness=0).pack()
        self.window.geometry(f"{width}x{height}+{hoop.x-width//2}+{hoop.y-rim_y}")
        try:
            own_overlay_window(self.window, root)
            set_passthrough(self.window, True)
        except (OSError, tk.TclError):
            self.window.destroy()
            raise
        if root.state() != "withdrawn":
            self.window.deiconify()

    def close(self) -> None:
        self.window.destroy()


class GameCard:
    def __init__(self, root: tk.Tk, work: Rect, actor: Rect, *, stable_layout: bool = False):
        self.root, self.work, self.actor = root, work, actor
        self.stable_layout = stable_layout
        self.window = tk.Toplevel(root)
        forward_overlay_close(self.window, root)
        self.window.withdraw()
        self.window.title("噜噜的游戏提示")
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.configure(background=PANEL)
        self.heading = tk.Label(self.window, bg=PANEL, fg=ACCENT,
                                font=(UI_FONT, 11, "bold"), anchor="w", justify="left")
        self.heading.pack(fill="x", padx=10, pady=(7, 1))
        self.detail = tk.Label(self.window, bg=PANEL, fg=MUTED, font=(UI_FONT, 9),
                               anchor="w", justify="left", wraplength=min(230, max(50, work.width - 22)))
        self.detail.pack(fill="x", padx=10, pady=(0, 7))
        self.controls = tk.Frame(self.window, background=PANEL)
        self.controls.pack(fill="x", padx=7)
        self.key = None
        self.passthrough = None

    def show(self, title: str, detail: str, buttons: tuple = ()) -> None:
        key = (title, detail, buttons)
        if self.key == key:
            return
        resize = self.key is None or not self.stable_layout
        self.heading.configure(text=title)
        self.detail.configure(text=detail)
        if self.key is None or self.key[2] != buttons:
            for child in self.controls.winfo_children():
                child.destroy()
            for text, action in buttons:
                tk.Button(self.controls, text=text, command=action, takefocus=False, cursor="hand2",
                          bg="#394956", fg=TEXT, activebackground="#506371", activeforeground=TEXT,
                          relief="flat", padx=9, pady=3).pack(side="left", padx=3, pady=(0, 7))
        self.key = key
        if resize:
            self.window.update_idletasks()
            width, height = self.window.winfo_reqwidth(), self.window.winfo_reqheight()
            top = self.actor.y - height - 10
            if top < self.work.y:
                top = self.actor.bottom + 10
            point = self.work.clamp(Point(self.actor.x + (self.actor.width - width) // 2, top), width, height)
            self.window.geometry(f"{width}x{height}+{point.x}+{point.y}")
        passthrough = not buttons
        if self.passthrough != passthrough:
            # Commit the new controls before changing the wrapper's hit testing.
            repaint_overlay(self.window)
            own_overlay_window(self.window, self.root)
            set_noactivate(self.window)
            set_passthrough(self.window, passthrough, stable_layer=self.stable_layout)
            self.passthrough = passthrough
        if self.root.state() != "withdrawn" and self.window.state() == "withdrawn":
            self.window.deiconify()
        repaint_overlay(self.window)

    def close(self) -> None:
        self.window.destroy()


class RollTargetWindow:
    """A narrow, click-through U marking both edges of the scoring zone."""

    def __init__(self, root: tk.Tk, color: str):
        self.root, self.color = root, color
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        forward_overlay_close(self.window, root)
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        background = overlay_background(self.window, color)
        self.label = sprite_label(self.window, bg=background, borderwidth=0, highlightthickness=0)
        self.label.pack()
        self.key = None
        try:
            set_noactivate(self.window)
            set_passthrough(self.window, True)
        except (OSError, tk.TclError):
            self.window.destroy()
            raise

    def show(self, center: float, half: float, y: int, radius: float, hit: bool) -> None:
        from PIL import Image, ImageDraw, ImageTk

        key = center, half, y, radius, hit
        if self.key == key:
            return
        self.key = key
        left, right = round(center - half), round(center + half)
        pad = max(4, round(radius * .20))
        base = round(radius * 1.2)
        width, height = right - left + 2 * pad, base + 2 * pad
        x1, x2, bottom = pad, width - pad, base + pad
        line = ((x1, pad), (x1, bottom), (x2, bottom), (x2, pad))
        image = Image.new("RGBA", (width, height)) if MACOS else Image.new("RGB", (width, height), self.color)
        draw = ImageDraw.Draw(image)
        draw.line(line, fill="#233039", width=pad + 2, joint="curve")
        draw.line(line, fill="#8ae39b" if hit else "#97e4f0", width=pad - 1, joint="curve")
        self.photo = ImageTk.PhotoImage(image, master=self.root)
        self.label.configure(image=self.photo)
        self.window.geometry(f"{width}x{height}+{left-pad}+{round(y+radius)-bottom}")
        if self.window.state() == "withdrawn":
            self.window.deiconify()

    def close(self) -> None:
        self.window.destroy()
