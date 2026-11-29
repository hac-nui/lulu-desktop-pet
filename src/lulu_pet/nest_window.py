"""A passive cushion with small, opt-in bedside controls while Lulu sleeps."""

import tkinter as tk

from PIL import Image, ImageDraw, ImageTk

from lulu_pet.window_styles import forward_overlay_close, overlay_background, set_noactivate, set_passthrough, sprite_label
from lulu_pet.ground_geometry import cushion_origin


BEDDING_RISE = 0.28
BEDDING_LOWER = 0.24
BLINK_SECONDS = 0.32
CONTROL_LIFT = 11


def _fallback_blanket():
    image = Image.new("RGBA", (216, 96))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((4, 3, 211, 92), 27, fill="#f2e2cb")
    for y in range(9, 87):
        shade = round(13 * (y - 9) / 78)
        color = (168 - shade, 185 - shade, 231 - shade)
        inset = max(0, 16 - min(y - 9, 86 - y))
        draw.line((10 + inset, y, 205 - inset, y), fill=color, width=1)
    for x in range(23, 200, 10):
        draw.line((x, 12, x + 4, 12), fill="#e9ecfd", width=2)
    return image


class NestWindow:
    def __init__(self, root, path, color, on_bedside=None):
        self.root = root
        self.path = path
        self.color = "mint"
        self.transparent_color = color
        self.on_bedside = on_bedside
        self.window = tk.Toplevel(root)
        forward_overlay_close(self.window,root)
        self.window.title("噜噜的小窝")
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.wm_attributes("-topmost", True)
        background = overlay_background(self.window, color)
        with Image.open(path) as source:
            self.source = source.convert("RGBA")
        self.label = sprite_label(self.window, bg=background, bd=0, highlightthickness=0)
        self.label.pack()
        self.scale = None
        self.image = None
        self.visible = False
        self.closed = False
        self.geometry = None
        self.top_left = None
        self.control_window = self.control_label = self.control_image = self.control_alpha = None
        self.control_key = self.control_press = None
        self.controls_visible = False
        self.covered_at = self.lower_at = self.knock_at = None
        self.lower_from = 0.0
        self.lower_blink_from = 0
        self.blanket = None

    def _blanket(self):
        if self.blanket is None:
            try:
                with Image.open(self.path.with_name("blanket.png")) as source:
                    self.blanket = source.convert("RGBA")
            except OSError:
                self.blanket = _fallback_blanket()
        return self.blanket

    def show(self, point, scale, color="mint"):
        if self.closed:
            return
        if color not in {"mint", "blue", "pink"}:
            raise ValueError("Unknown cushion color")
        if color != self.color:
            path = self.path if color == "mint" else self.path.with_name("cushion-" + color + ".png")
            with Image.open(path) as source:
                self.source = source.convert("RGBA")
            self.color = color
            self.scale = None
        if scale != self.scale:
            self.scale = scale
            image = self.source.resize((max(1, round(160 * scale)), max(1, round(24 * scale))), Image.Resampling.LANCZOS)
            image.putalpha(image.getchannel("A").point(lambda a: 255 if a >= 96 else 0))
            self.image = ImageTk.PhotoImage(image, master=self.window)
            self.label.configure(image=self.image)
        self.top_left = cushion_origin(point, scale)
        geometry = f"{self.image.width()}x{self.image.height()}+{self.top_left.x}+{self.top_left.y}"
        if geometry != self.geometry:
            self.window.geometry(geometry)
            self.geometry = geometry
        if not self.visible and self.root.state() != "withdrawn":
            set_passthrough(self.window, True)
            self.window.deiconify()
            self.window.lower(self.root)
            self.visible = True

    def controls(self, active):
        if not active or not self.visible or self.on_bedside is None:
            if self.controls_visible:
                self.control_window.withdraw()
                self.controls_visible = False
            self.control_press = None
            return
        if self.control_window is None:
            self.control_window = tk.Toplevel(self.root)
            forward_overlay_close(self.control_window,self.root)
            self.control_window.withdraw()
            self.control_window.overrideredirect(True)
            self.control_window.wm_attributes("-topmost", True)
            background = overlay_background(self.control_window, self.transparent_color)
            self.control_label = sprite_label(self.control_window, bg=background, bd=0,
                                          highlightthickness=0, cursor="hand2")
            self.control_label.pack()
            self.control_label.bind("<ButtonPress-1>", self._press_edge)
            self.control_label.bind("<ButtonRelease-1>", self._release_edge)
        key = self.scale, self.color, self.covered_at is None, self.top_left
        if key != self.control_key:
            canvas = Image.new("RGBA", (160, 24 + CONTROL_LIFT))
            rim = self.source.resize((160, 24), Image.Resampling.LANCZOS)
            canvas.paste(rim.crop((0, 0, 39, 24)), (0, CONTROL_LIFT))
            canvas.paste(rim.crop((121, 0, 160, 24)), (121, CONTROL_LIFT))
            if self.covered_at is None:
                folded = self._blanket().resize((32, 15), Image.Resampling.LANCZOS)
                canvas.alpha_composite(folded, (121, 2))
                canvas.alpha_composite(folded, (122, 6))
            canvas = canvas.resize((round(160 * self.scale), round((24 + CONTROL_LIFT) * self.scale)),
                                   Image.Resampling.LANCZOS)
            canvas.putalpha(canvas.getchannel("A").point(lambda a: 255 if a >= 96 else 0))
            self.control_alpha = canvas.getchannel("A")
            self.control_image = ImageTk.PhotoImage(canvas, master=self.control_window)
            self.control_label.configure(image=self.control_image)
            y = self.top_left.y - round(CONTROL_LIFT * self.scale)
            self.control_window.geometry(f"{canvas.width}x{canvas.height}+{self.top_left.x}+{y}")
            self.control_key = key
        if not self.controls_visible:
            set_noactivate(self.control_window)
            self.control_window.update_idletasks()
            self.control_window.deiconify()
            self.control_window.update_idletasks()
            self.control_window.lower(self.root)
            self.controls_visible = True

    def _edge_action(self, event):
        if not self.controls_visible:
            return None
        x, y = event.x, event.y
        if not (0 <= x < self.control_alpha.width and 0 <= y < self.control_alpha.height
                and self.control_alpha.getpixel((x, y))):
            return None
        if self.covered_at is None and x >= 121 * self.scale and y < 21 * self.scale:
            return "cover"
        return "knock"

    def _press_edge(self, event):
        self.control_press = self._edge_action(event), event.x_root, event.y_root

    def _release_edge(self, event):
        press, self.control_press = self.control_press, None
        if (press is not None and press[0] is not None and self._edge_action(event) == press[0]
                and abs(event.x_root - press[1]) <= 5 * self.scale
                and abs(event.y_root - press[2]) <= 5 * self.scale):
            self.on_bedside(press[0])

    def tap(self, action, now):
        if action == "cover" and self.covered_at is None:
            self.covered_at = now
        elif action == "knock" and (self.knock_at is None or now - self.knock_at > BLINK_SECONDS + .1):
            self.knock_at = now

    def blink_frame(self, now):
        if self.knock_at is None:
            return None
        if self.lower_at is not None:
            remaining = max(0.0, 1 - (now - self.lower_at) / BEDDING_LOWER)
            return round(self.lower_blink_from * remaining)
        progress = (now - self.knock_at) / BLINK_SECONDS
        if not 0 <= progress < 1:
            return None
        return round(7 * 4 * progress * (1 - progress))

    def lower(self, now, *, instant=False):
        self.controls(False)
        if instant:
            self.clear_bedding()
        elif self.covered_at is not None and self.lower_at is None:
            self.lower_blink_from = self.blink_frame(now) or 0
            self.lower_from = self._blanket_level(now, instant=False)
            self.lower_at = now
        if self.lower_at is None:
            return None
        until = self.lower_at + BEDDING_LOWER
        if now >= until:
            self.clear_bedding()
            return None
        return until

    def _blanket_level(self, now, *, instant):
        if self.covered_at is None:
            return 0.0
        if self.lower_at is not None:
            return self.lower_from * max(0.0, 1 - (now - self.lower_at) / BEDDING_LOWER)
        return 1.0 if instant else max(0.0, min(1.0, (now - self.covered_at) / BEDDING_RISE))

    def composite_blanket(self, image, now, *, instant=False):
        level = self._blanket_level(now, instant=instant)
        if level <= 0:
            return image
        level = level * level * (3 - 2 * level)
        # Keep the front of the blanket on the same seam. Its moving edge
        # reveals the toes while the fabric itself stays opaque.
        height = max(1, round(45 * level))
        cloth = self._blanket().resize((104, height), Image.Resampling.LANCZOS)
        result = image.copy()
        result.alpha_composite(cloth, (44, 188 - height))
        return result

    def clear_bedding(self):
        self.controls(False)
        self.covered_at = self.lower_at = self.knock_at = None

    def shift_clock(self, delta):
        if self.covered_at is not None:
            self.covered_at += delta
        if self.lower_at is not None:
            self.lower_at += delta
        if self.knock_at is not None:
            self.knock_at += delta

    def hide(self):
        if not self.closed:
            self.clear_bedding()
            self.window.withdraw()
            self.visible = False

    def close(self):
        if not self.closed:
            self.hide()
            self.closed = True
            if self.control_window is not None:
                self.control_window.destroy()
            self.window.destroy()
