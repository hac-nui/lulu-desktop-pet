from dataclasses import replace
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import Mock, patch

from lulu_pet.displays import Rect
from lulu_pet.life_reminders import KINDS, ReminderOptions
from lulu_pet.reminder_surface import PAPER
from lulu_pet.reminder_window import ReminderWindow
from lulu_pet.reminder_panel import ReminderPanel


ASSETS = Path(__file__).resolve().parents[1]/"assets/lulu"


class ReminderUiTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.scaling = self.root.tk.call("tk", "scaling")
        self.root.geometry("192x208+200+200")
        self.root.update_idletasks()
        self.area = Rect(0, 0, 1200, 800)

    def tearDown(self):
        self.root.tk.call("tk", "scaling", self.scaling)
        self.root.update_idletasks()
        self.root.destroy()

    def test_combined_prompt_responses_are_per_row_and_token_bound(self):
        response = Mock()
        prompt = ReminderWindow(self.root, response)
        prompt.show(("water", "toilet", "rest"), 1, self.area, False)
        prompt.buttons["water", "done"].invoke()
        response.assert_called_once_with("water", "done", 1)
        prompt.show(("toilet", "rest"), 1, self.area, True)
        self.assertNotIn(("water", "done"), prompt.buttons)
        self.assertIn("起身", prompt.labels["toilet"].cget("text"))
        prompt.buttons["rest", "later"].invoke()
        self.assertEqual(response.call_args.args, ("rest", "later", 1))
        self.assertTrue(prompt.visible)
        prompt.hide()
        self.assertFalse(prompt.visible)
        prompt.close()

    def assert_in_canvas(self, prompt, widget):
        canvas = prompt.canvas
        self.assertGreaterEqual(widget.winfo_rooty(), canvas.winfo_rooty())
        self.assertLessEqual(widget.winfo_rooty()+widget.winfo_height(),
                             canvas.winfo_rooty()+canvas.winfo_height())
        self.assertGreaterEqual(widget.winfo_rootx(), canvas.winfo_rootx())
        self.assertLessEqual(widget.winfo_rootx()+widget.winfo_width(),
                             canvas.winfo_rootx()+canvas.winfo_width())

    def test_200_percent_decorated_window_shows_first_row_and_scrolls_to_focused_actions(self):
        self.root.tk.call("tk", "scaling", 2*96/72)
        area = Rect(0, 0, 450, 350)
        response = Mock()
        prompt = ReminderWindow(self.root, response, standard=True, display_size="large", asset_root=ASSETS)
        prompt.show(KINDS, 8, area, no_snooze=("work_end",))
        self.root.update()
        self.assertTrue(prompt.scrollbar.winfo_ismapped())
        border, caption = prompt.frame_padding
        window = prompt.window
        self.assertLessEqual(window.winfo_x()+window.winfo_width()+2*border, area.right)
        self.assertLessEqual(window.winfo_y()+window.winfo_height()+caption+border, area.bottom)
        self.assertEqual(prompt.canvas.yview()[0], 0)
        self.assert_in_canvas(prompt, prompt.titles["water"])
        self.assert_in_canvas(prompt, prompt.labels["water"])
        for action in ("done", "skip"):
            self.assert_in_canvas(prompt, prompt.buttons["water", action])
        self.assert_in_canvas(prompt, prompt.snooze_buttons["water"])
        for action in ("later5", "later", "later15"):
            self.assertFalse(prompt.buttons["water", action].winfo_viewable())
            self.assertNotIn(("work_end", action), prompt.buttons)
            self.assertIn(("meal", action), prompt.buttons)
        self.assertNotIn("work_end", prompt.snooze_buttons)
        prompt.snooze_buttons["water"].invoke()
        self.root.update()
        for action in ("later5", "later", "later15"):
            self.assert_in_canvas(prompt, prompt.buttons["water", action])
        prompt.snooze_buttons["water"].invoke()

        for kind in KINDS:
            button = prompt.buttons[kind, "done"]
            button.focus_force()
            self.root.update()
            self.assert_in_canvas(prompt, button)
            button.event_generate("<Return>")
        self.assertEqual([call.args for call in response.call_args_list], [(kind, "done", 8) for kind in KINDS])
        position = prompt.canvas.yview()
        prompt.show(KINDS, 8, area, no_snooze=("work_end",))
        self.assertEqual(prompt.canvas.yview(), position)
        prompt.show(KINDS[1:], 8, area, no_snooze=("work_end",))
        self.root.update()
        self.assertEqual(prompt.canvas.yview()[0], 0)
        self.assert_in_canvas(prompt, prompt.snooze_buttons["toilet"])
        prompt.close()

    def test_primary_button_and_snooze_choices_have_distinct_visual_hierarchy(self):
        prompt = ReminderWindow(self.root, Mock())
        prompt.show(("water",), 1, self.area)
        self.root.update_idletasks()
        done = prompt.buttons["water", "done"]
        skip = prompt.buttons["water", "skip"]
        choices = [prompt.buttons["water", action] for action in ("later5", "later", "later15")]
        self.assertEqual(str(done.cget("font")), str(prompt.done_font))
        self.assertEqual(done.role, "primary")
        self.assertEqual(done.cget("background"), PAPER)
        self.assertEqual(done.cget("foreground"), "#ffffff")
        self.assertEqual(skip.cget("background"), skip.master.cget("background"))
        self.assertTrue(all(not button.winfo_viewable() for button in choices))
        prompt.snooze_buttons["water"].invoke()
        self.root.update_idletasks()
        self.assertGreater(done.winfo_height(), choices[0].winfo_height())
        self.assertEqual([button.cget("text") for button in choices], ["5 分钟", "10 分钟", "15 分钟"])
        self.assertEqual(len({button.master for button in choices}), 1)
        self.assertGreater(choices[0].winfo_rooty(), done.winfo_rooty())
        prompt.close()

    def test_size_presets_have_distinct_footprints_and_full_width_banner_inset(self):
        self.root.tk.call("tk", "scaling", 1.5*96/72)
        area = Rect(0, 0, 2560, 1600)
        geometry = {}
        for size in ("compact", "prominent", "large"):
            prompt = ReminderWindow(self.root, Mock(), display_size=size, asset_root=ASSETS)
            prompt.show(("water",), 1, area)
            self.root.update_idletasks()
            window = prompt.window
            header = prompt.titles["water"]
            geometry[size] = (window.winfo_width(), window.winfo_height())
            self.assertAlmostEqual(window.winfo_x()+window.winfo_width()/2, area.width/2, delta=1)
            self.assertGreater(header.winfo_rootx(), prompt.cards["water"].winfo_rootx())
            if size == "large":
                card = prompt.cards["water"]
                left = card.winfo_rootx() - window.winfo_rootx()
                right = window.winfo_width() - left - card.winfo_width()
                self.assertTrue(0 < left < 48 and 0 < right < 48, (left, right))
            prompt.show(KINDS, 2, area)
            self.root.update_idletasks()
            self.assertTrue(prompt.scrollbar.winfo_ismapped())
            self.assert_in_canvas(prompt, prompt.titles["water"])
            self.assert_in_canvas(prompt, prompt.snooze_buttons["water"])
            prompt.close()
        small, middle, large = (geometry[size] for size in ("compact", "prominent", "large"))
        self.assertLess(small[0], middle[0])
        self.assertLess(middle[0], large[0])
        self.assertEqual(large[0], area.width)
        self.assertNotEqual(small[1], middle[1])
        self.assertGreater(large[1], 1.4*max(small[1], middle[1]))

    def test_display_position_presets(self):
        for position in ("center", "top_right", "pet"):
            if position == "pet":
                self.root.geometry("192x208+200+20")
                self.root.update_idletasks()
            prompt = ReminderWindow(self.root, Mock(), display_size="large", display_position=position)
            prompt.show(("water",), 1, self.area)
            self.root.update_idletasks()
            window = prompt.window
            self.assertLess(window.winfo_width(), self.area.width)
            if position == "center":
                self.assertAlmostEqual(window.winfo_x()+window.winfo_width()/2, self.area.width/2, delta=1)
                self.assertAlmostEqual(window.winfo_y()+window.winfo_height()/2, self.area.height/2, delta=1)
            elif position == "top_right":
                self.assertEqual(window.winfo_x()+window.winfo_width(), self.area.right-24)
            else:
                self.assertEqual(window.winfo_y(), self.root.winfo_y()+self.root.winfo_height()+8)
                self.root.geometry("192x208+200+500")
                self.root.update_idletasks()
                prompt.show(("water",), 1, self.area)
                self.root.update_idletasks()
                self.assertEqual(window.winfo_y()+window.winfo_height()+8,self.root.winfo_y())
            prompt.close()

    def test_kind_headers_have_distinct_text_and_colors(self):
        prompt = ReminderWindow(self.root, Mock())
        prompt.show(("water", "toilet", "rest"), 1, self.area)
        expected = {"water": ("喝水时间", "#166259"), "toilet": ("起身一下", "#8b4c27"),
                    "rest": ("工作休息", "#634797")}
        for kind, (title, accent) in expected.items():
            header = prompt.titles[kind]
            self.assertEqual(header.cget("background"), PAPER)
            self.assertEqual(header.cget("text"), title)
            self.assertEqual(header.cget("foreground"), accent)
        prompt.close()

    def test_kind_illustrations_use_existing_clips_and_fall_back_to_text(self):
        prompt = ReminderWindow(self.root, Mock(), asset_root=ASSETS)
        prompt.show(("water", "toilet", "rest"), 1, self.area)
        self.assertEqual(set(prompt.illustration_widgets), {"water", "toilet", "rest"})
        for kind in ("water", "toilet", "rest"):
            self.assertGreater(prompt.illustrations[kind].width(), 0)
            self.assertGreater(prompt.illustrations[kind].height(), 0)
            self.assertEqual(prompt.illustration_widgets[kind].cget("background"), PAPER)
        prompt.close()
        fallback = ReminderWindow(self.root, Mock())
        fallback.show(("water",), 1, self.area)
        self.assertEqual(fallback.illustration_widgets, {})
        fallback.close()
        compact = ReminderWindow(self.root, Mock(), display_size="compact", asset_root=ASSETS)
        compact.show(("meal",), 1, self.area)
        self.root.update_idletasks()
        self.assertIn("meal", compact.illustration_widgets)
        self.assert_in_canvas(compact, compact.labels["meal"])
        self.assert_in_canvas(compact, compact.snooze_buttons["meal"])
        compact.close()

    def test_snooze_expansion_is_local_and_clears_on_row_round_or_hide(self):
        response = Mock()
        prompt = ReminderWindow(self.root, response, standard=True)
        kinds = ("water", "toilet")
        prompt.show(kinds, 1, self.area)
        prompt.snooze_buttons["water"].invoke()
        prompt.show(kinds, 1, self.area)
        self.assertEqual(prompt.open_snooze, "water")
        prompt.snooze_buttons["toilet"].invoke()
        self.assertEqual(prompt.open_snooze, "toilet")
        prompt.show(("toilet",), 1, self.area)
        self.assertIsNone(prompt.open_snooze)
        prompt.snooze_buttons["toilet"].invoke()
        prompt.show(("toilet",), 2, self.area)
        self.assertIsNone(prompt.open_snooze)
        prompt.snooze_buttons["toilet"].invoke()
        keep = prompt.buttons["toilet", "later15"]
        prompt.hide()
        keep.invoke()
        response.assert_not_called()
        prompt.show(("toilet",), 2, self.area)
        self.assertFalse(keep.winfo_viewable())
        prompt.close()

    def test_standard_escape_cancels_snooze_and_returns_focus_before_dismiss(self):
        response = Mock()
        prompt = ReminderWindow(self.root, response, standard=True)
        prompt.show(("water",), 1, self.area)
        trigger = prompt.snooze_buttons["water"]
        trigger.focus_force()
        self.root.update()
        trigger.event_generate("<Return>")
        choice = prompt.buttons["water", "later5"]
        choice.focus_set()
        self.root.update()
        choice.event_generate("<Escape>")
        self.root.update()
        self.assertEqual(self.root.focus_get(), trigger)
        self.assertIsNone(prompt.open_snooze)
        self.assertTrue(prompt.visible)
        response.assert_not_called()
        trigger.event_generate("<Escape>")
        response.assert_called_once_with("water", "skip", 1)
        prompt.close()

    def test_panel_display_presets_are_part_of_validated_options(self):
        panel = ReminderPanel(self.root, ReminderOptions(), 25, 2, Mock(), Mock(), Mock(), Mock(), self.area)
        panel.display_size.set("大号")
        panel.display_position.set("右上角")
        options, _, _ = panel.values()
        self.assertEqual(options.display_size, "large")
        self.assertEqual(options.display_position, "top_right")
        panel.close()

    def test_panel_can_save_distinct_intervals_and_custom_time_weekdays(self):
        apply = Mock()
        panel = ReminderPanel(self.root, ReminderOptions(), 25, 2, apply, Mock(), Mock(), Mock(), self.area)
        panel.notebook.select(2)
        for kind, enabled in panel.extra_enabled.items():
            self.assertFalse(enabled.get())
            enabled.set(True)
        panel.extra_minutes["look_far"].set("45")
        panel.extra_minutes["move"].set("55")
        panel.calendar_times["meal"].set("12:30")
        panel.calendar_times["work_end"].set("18:15")
        for kind, variables in panel.calendar_days.items():
            days = (1, 3, 5) if kind == "meal" else (4,)
            for day, variable in enumerate(variables):
                variable.set(day in days)
        panel.apply()
        options, interval, duration = apply.call_args.args
        self.assertEqual((interval, duration), (25, 2))
        self.assertEqual((options.look_far_minutes, options.move_minutes), (45, 55))
        self.assertEqual((options.meal_minute, options.meal_days), (750, (1, 3, 5)))
        self.assertEqual((options.work_end_minute, options.work_end_days), (1095, (4,)))
        panel.calendar_days["work_end"][4].set(False)
        panel.apply()
        apply.assert_called_once()
        self.assertTrue(panel.error.get())
        panel.close()

    def test_panel_uses_larger_controls_and_emphasized_countdowns(self):
        panel = ReminderPanel(self.root, ReminderOptions(), 25, 2, Mock(), Mock(), Mock(), Mock(), self.area)
        self.assertEqual(panel.body_font.actual("size"), 11)
        self.assertEqual(str(panel.remaining_labels["water"].cget("font")), str(panel.emphasis_font))
        button_style = panel.done_buttons["water"].cget("style")
        self.assertEqual(ttk.Style(panel.window).lookup(button_style, "font"), str(panel.body_font))
        panel.close()

    def test_panel_validates_every_setting_before_callback(self):
        apply = Mock()
        panel = ReminderPanel(self.root, ReminderOptions(), 25, 2, apply, Mock(), Mock(), Mock(), self.area)
        panel.water_minutes.set("45")
        panel.start.set("25:00")
        panel.apply()
        apply.assert_not_called()
        self.assertTrue(panel.error.get())
        panel.start.set("22:00")
        panel.end.set("06:00")
        panel.schedule.set(True)
        panel.private.set(True)
        panel.apply()
        options, interval, duration = apply.call_args.args
        self.assertEqual(options, replace(ReminderOptions(), water_minutes=45, schedule_enabled=True,
                                         start_minute=1320, end_minute=360, private_toilet=True))
        self.assertEqual((interval, duration), (25, 2))
        self.assertFalse(panel.error.get())

    def test_panel_manual_actions_and_dnd_are_independent_controls(self):
        done, mute, back = Mock(), Mock(), Mock()
        panel = ReminderPanel(self.root, ReminderOptions(), 25, 2, Mock(), done, mute, back, self.area)
        panel.done_buttons["water"].invoke()
        done.assert_called_once_with("water")
        panel.mute_buttons[30].invoke()
        mute.assert_called_once_with(30)
        panel.update_status("暂时离开", {"water": "30:00", "toilet": "45:00", "rest": "关闭"}, True)
        self.assertEqual(str(panel.done_buttons["rest"].cget("state")), "disabled")
        self.assertEqual(str(panel.done_buttons["water"].cget("state")), "normal")
        panel.back_button.invoke()
        back.assert_called_once_with()

    def test_prompt_keeps_nonactivation_style_after_reopening(self):
        from lulu_pet.window_styles import NOACTIVATE
        from window_test_support import overlay_input_style
        prompt = ReminderWindow(self.root, Mock())
        prompt.show(("water",), 1, self.area)
        self.assertTrue(overlay_input_style(prompt.window) & NOACTIVATE)
        prompt.hide()
        prompt.show(("toilet",), 2, self.area)
        self.assertTrue(overlay_input_style(prompt.window) & NOACTIVATE)
        prompt.close()
        standard = ReminderWindow(self.root, Mock(), standard=True)
        standard.show(("water",), 1, self.area)
        self.assertFalse(overlay_input_style(standard.window) & NOACTIVATE)
        standard.close()

    def test_unchanged_status_does_not_rewrite_tk_variables(self):
        panel = ReminderPanel(self.root, ReminderOptions(), 25, 2, Mock(), Mock(), Mock(), Mock(), self.area)
        remaining = {"water": "30:00", "toilet": "45:00", "rest": "关闭"}
        panel.update_status("提醒已开启", remaining)
        with patch.object(panel.status, "set") as status, patch.object(panel.remaining["water"], "set") as water:
            panel.update_status("提醒已开启", remaining)
            status.assert_not_called()
            water.assert_not_called()

    def test_standard_window_close_skips_current_rows_with_current_token(self):
        response = Mock()
        prompt = ReminderWindow(self.root, response, standard=True)
        prompt.show(("water", "toilet"), 7, self.area)
        self.assertFalse(prompt.window.overrideredirect())
        prompt.dismiss()
        self.assertEqual([call.args for call in response.call_args_list],
                         [("water", "skip", 7), ("toilet", "skip", 7)])
        prompt.close()

    def test_standard_escape_matches_close_but_transparent_has_no_keyboard_binding(self):
        response = Mock()
        prompt = ReminderWindow(self.root, response, standard=True)
        prompt.show(("water", "toilet"), 7, self.area)
        prompt.window.focus_force()
        self.root.update()
        prompt.window.event_generate("<Escape>")
        self.assertEqual([call.args for call in response.call_args_list],
                         [("water", "skip", 7), ("toilet", "skip", 7)])
        self.assertFalse(prompt.visible)
        prompt.close()
        transparent = ReminderWindow(self.root, Mock())
        self.assertEqual(transparent.window.bind("<Escape>"), "")
        transparent.close()

    def test_standard_enter_accepts_first_item_and_snooze_buttons_call_their_preset(self):
        response = Mock()
        prompt = ReminderWindow(self.root, response, standard=True)
        prompt.show(("water", "toilet"), 7, self.area)
        prompt.window.focus_force()
        self.root.update()
        prompt.window.event_generate("<Return>")
        response.assert_called_once_with("water", "done", 7)
        prompt.buttons["toilet", "later5"].invoke()
        prompt.buttons["toilet", "later15"].invoke()
        self.assertEqual(response.call_args_list[1].args, ("toilet", "later5", 7))
        self.assertEqual(response.call_args_list[2].args, ("toilet", "later15", 7))
        prompt.close()
        transparent = ReminderWindow(self.root, Mock())
        self.assertEqual(transparent.window.bind("<Return>"), "")
        transparent.close()

    def test_standard_style_is_an_explicit_validated_option(self):
        self.assertFalse(ReminderOptions().standard_window)
        with self.assertRaises(ValueError):
            ReminderOptions(standard_window=1)
        panel = ReminderPanel(self.root, ReminderOptions(), 25, 2, Mock(), Mock(), Mock(), Mock(), self.area)
        panel.standard.set(True)
        self.assertTrue(panel.values()[0].standard_window)

    def test_standard_window_includes_caption_and_border_when_clamping(self):
        self.root.geometry("192x208+10+0")
        self.root.update_idletasks()
        area = Rect(0, 0, 450, 350)
        prompt = ReminderWindow(self.root, Mock(), standard=True)
        prompt.show(("water", "toilet", "rest"), 1, area)
        self.root.update_idletasks()
        window = prompt.window
        border = max(0, window.winfo_rootx()-window.winfo_x())
        caption = max(0, window.winfo_rooty()-window.winfo_y())
        self.assertLessEqual(window.winfo_x()+window.winfo_width()+2*border, area.right)
        self.assertLessEqual(window.winfo_y()+window.winfo_height()+caption+border, area.bottom)
        geometry = window.geometry()
        prompt.show(("water", "toilet", "rest"), 1, area)
        self.root.update_idletasks()
        self.assertEqual(window.geometry(), geometry)
        prompt.close()
