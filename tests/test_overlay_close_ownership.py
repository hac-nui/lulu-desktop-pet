import ctypes
from ctypes import wintypes
from pathlib import Path
import sys
import tkinter as tk
import unittest
from unittest.mock import Mock

from lulu_pet.displays import Rect
from lulu_pet.movement import Point
from lulu_pet.nest_window import NestWindow
from lulu_pet.reminder_window import ReminderWindow
from lulu_pet.rest_window import RestWindow
from lulu_pet.speech import SpeechBubble


@unittest.skipUnless(sys.platform=='win32','Windows window ownership')
class OverlayCloseOwnershipTests(unittest.TestCase):
    def setUp(self):
        self.root=tk.Tk()
        self.root.geometry('192x208+200+180')
        self.root.update()
        self.quit=Mock()
        self.root.protocol('WM_DELETE_WINDOW',self.quit)
        self.addCleanup(self.root.destroy)

    def test_borderless_windows_share_the_main_close_handler(self):
        root=self.root
        source=Path(__file__).resolve().parents[1]/'assets/lulu/nest/cushion.png'
        nest=NestWindow(root,source,'#f7fbff',on_bedside=Mock())
        nest.show(Point(300,300),1)
        nest.controls(True)
        rest=RestWindow(root,Mock())
        speech=SpeechBubble(root,Mock())
        windows=(nest.window,nest.control_window,rest.window,speech.window)
        for widget in windows:
            self.assertEqual(widget.protocol('WM_DELETE_WINDOW'),root.protocol('WM_DELETE_WINDOW'))
            root.tk.call(widget.protocol('WM_DELETE_WINDOW'))
        self.assertEqual(self.quit.call_count,len(windows))

    def test_standard_and_borderless_reminders_have_an_owner_and_dismiss_independently(self):
        user=ctypes.WinDLL('user32')
        user.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT]
        user.GetAncestor.restype=wintypes.HWND
        user.GetWindow.argtypes=[wintypes.HWND,wintypes.UINT]
        user.GetWindow.restype=wintypes.HWND
        owner=user.GetAncestor(self.root.winfo_id(),2)
        for decorated in (True,False):
            clicked=Mock()
            reminder=ReminderWindow(self.root,clicked,standard=decorated)
            reminder.show(('water',),1,Rect(0,0,1000,750))
            self.root.update_idletasks()
            hwnd=user.GetAncestor(reminder.window.winfo_id(),2)
            self.assertEqual(user.GetWindow(hwnd,4),owner)
            self.root.tk.call(reminder.window.protocol('WM_DELETE_WINDOW'))
            self.quit.assert_not_called()
            clicked.assert_called_once()
            reminder.close()
