"""Opt-in local event speech. No queued chatter, inference, or saved history."""

from collections import deque
import tkinter as tk

from lulu_pet.movement import Point
from lulu_pet.window_styles import MACOS, UI_FONT, forward_overlay_close, set_noactivate, set_tool_window, show_noactivate


PHRASES = {
    "cup_ready": ("这下稳稳的。", "小杯子扶好啦。"),
    "cup_reply": ("收到你的鼓励啦。", "那我收好杯子啦。"),
    "gift_received": ("接到啦，谢谢你。", "这颗小橘子给你玩。"),
    "gift_timeout": ("先帮你收好啦。", "等你有空再玩。"),
    "feed_done": ("吃好啦，谢谢你。", "小包也收好啦。"),
    "highfive": ("击掌成功。", "这一下很默契。"),
    "dance_done": ("这一段跳完啦。", "和你跳舞真开心。"),
    "game_done": ("接得真好。", "小橘子收好啦。"),
    "water_done": ("收到，慢慢来。", "我也抱好小杯子啦。"),
}


class SpeechPolicy:
    def __init__(self):
        self.text = None
        self.expires_at = self.next_allowed = 0.0
        self.seen = deque(maxlen=32)
        self.variation = {}

    def emit(self, event, now, *, enabled, blocked=False, token=None):
        if event not in PHRASES or not enabled or blocked or now < self.next_allowed:
            return False
        identity = (event, token) if token is not None else None
        if identity is not None and identity in self.seen:
            return False
        if identity is not None:
            self.seen.append(identity)
        choices = PHRASES[event]
        index = self.variation.get(event, 0)
        self.text = choices[index]
        self.variation[event] = (index+1) % len(choices)
        self.expires_at, self.next_allowed = now+4, now+20
        return True

    def clear(self):
        self.text = None

    def tick(self, now, blocked=False):
        if blocked or now >= self.expires_at:
            self.clear()
        return self.text


class SpeechBubble:
    def __init__(self, root, on_dismiss):
        self.root = root
        self.window = tk.Toplevel(root)
        forward_overlay_close(self.window,root)
        self.window.withdraw()
        self.window.title("噜噜短气泡")
        self.window.overrideredirect(True)
        set_tool_window(self.window)
        self.window.attributes("-topmost", True)
        self.window.attributes("-alpha", 1.0)
        if not MACOS:
            self.window.wm_attributes("-transparentcolor", "")
        self.window.configure(background="#6f9c8c")
        self.label = tk.Label(self.window, padx=12, pady=8, wraplength=230, borderwidth=0,
                              foreground="#18352b", background="#ffffff", font=(UI_FONT, 10))
        self.label.pack(padx=1, pady=1)
        self.window.bind("<Button-1>", lambda event: on_dismiss())
        self.visible = self.closed = False
        self.last_text = None
        self.geometry = None

    def show(self, text, area, anchor=None):
        if self.closed:
            return
        if text != self.last_text:
            self.label.configure(text=text)
            self.last_text = text
        self.window.update_idletasks()
        width, height = self.window.winfo_reqwidth(), self.window.winfo_reqheight()
        from lulu_pet.displays import Rect
        anchor = anchor or Rect(self.root.winfo_rootx(), self.root.winfo_rooty(),
                                self.root.winfo_width(), self.root.winfo_height())
        gap = max(6, height//5)
        x, y = anchor.x+anchor.width+gap, anchor.y+round(anchor.height*.12)
        if x+width > area.x+area.width:
            x = anchor.x-width-gap
        if x < area.x:
            x = anchor.x+(anchor.width-width)//2
            y = anchor.y-height-gap
            if y < area.y:
                y = anchor.y+anchor.height+gap
        point = area.clamp(Point(x, y), width, height)
        geometry = f"{width}x{height}+{point.x}+{point.y}"
        if geometry != self.geometry:
            self.window.geometry(geometry)
            self.geometry = geometry
        if not self.visible:
            set_noactivate(self.window)
            self.window.deiconify()
            show_noactivate(self.window)
            self.visible = True

    def hide(self):
        if not self.closed:
            self.window.withdraw()
            self.visible = False

    def close(self):
        if not self.closed:
            self.window.destroy()
            self.closed = True
            self.visible = False
