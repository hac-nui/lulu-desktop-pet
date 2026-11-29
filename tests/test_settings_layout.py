import tkinter as tk
from tkinter import ttk
import unittest

from lulu_pet.displays import Display, DesktopRegion, Rect
from lulu_pet.settings_window import SettingsWindow


class SettingsLayoutTests(unittest.TestCase):
    def test_all_pages_fit_at_100_150_and_200_percent_without_clipped_controls(self):
        for scale in (1, 1.5, 2):
            with self.subTest(scale=scale):
                root = tk.Tk()
                root.overrideredirect(True)
                root.geometry("192x208+1728+832")
                root.update_idletasks()
                root.tk.call("tk", "scaling", scale*96/72)
                area = Rect(0, 0, 1920, 1040)
                region = DesktopRegion((Display("main", area, area, scale, True),))
                settings = SettingsWindow(root, region, 100, "main", True, False, lambda *args: None,
                                          modes={"chase": True, "quiet": False, "work": True,
                                                 "paused": False, "observation": False})
                try:
                    for page in settings.pages:
                        settings.select_page(page)
                        for reminder_tab in settings.reminders.notebook.tabs() if page == "reminders" else (None,):
                            if reminder_tab:
                                settings.reminders.notebook.select(reminder_tab)
                            root.update_idletasks()
                            window = settings.window
                            self.assertLessEqual(window.winfo_reqwidth(), area.width)
                            self.assertLessEqual(window.winfo_reqheight(), area.height)
                            border = max(0, window.winfo_rootx()-window.winfo_x())
                            caption = max(0, window.winfo_rooty()-window.winfo_y())
                            self.assertLessEqual(window.winfo_x()+window.winfo_width()+2*border, area.right)
                            self.assertLessEqual(window.winfo_y()+window.winfo_height()+caption+border, area.bottom)
                            self.check_controls(window, window)
                finally:
                    settings.close()
                    root.update_idletasks()
                    root.destroy()

    def check_controls(self, parent, window):
        for widget in parent.winfo_children():
            if not widget.winfo_ismapped():
                continue
            x = widget.winfo_rootx()-window.winfo_rootx()
            y = widget.winfo_rooty()-window.winfo_rooty()
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(x+widget.winfo_width(), window.winfo_width()+1)
            self.assertLessEqual(y+widget.winfo_height(), window.winfo_height()+1)
            if isinstance(widget, (ttk.Button, ttk.Checkbutton, ttk.Label)):
                self.assertGreaterEqual(widget.winfo_width(), widget.winfo_reqwidth()-1)
                self.assertGreaterEqual(widget.winfo_height(), widget.winfo_reqheight()-1)
            self.check_controls(widget, window)
