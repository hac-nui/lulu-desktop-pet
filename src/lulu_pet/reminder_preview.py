"""Disposable reminder view; never receives a pet owner or production scheduler."""

from lulu_pet.reminder_window import ReminderWindow
from lulu_pet.reminder_panel import DISPLAY_SIZES


class ReminderPreview:
    def __init__(self, root, area, private=False, display_size="prominent", display_position="top_center",
                 asset_root=None, kinds=("water", "toilet", "rest")):
        self.root, self.area, self.private = root, area, private
        self.token = 1
        self.pending = kinds
        self.closed = False
        self.prompt = ReminderWindow(root, self.respond, standard=True, title=f"噜噜提醒预览 · {DISPLAY_SIZES[display_size]}",
                                     display_size=display_size, display_position=display_position,
                                     asset_root=asset_root)
        self.prompt.window.protocol("WM_DELETE_WINDOW", self.close)
        self.prompt.window.bind("<Escape>", lambda event: self.close())
        self.prompt.show(self.pending, self.token, area, private)
        self.job = root.after(30000, self.close)

    def respond(self, kind, response, token):
        if self.closed or token != self.token or kind not in self.pending or response not in {"done", "later", "later5", "later15", "skip"}:
            return False
        self.pending = tuple(value for value in self.pending if value != kind)
        if self.pending:
            self.prompt.show(self.pending, self.token, self.area, self.private)
        else:
            self.close()
        return True

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.token += 1
        if self.job is not None:
            self.root.after_cancel(self.job)
            self.job = None
        self.prompt.close()
