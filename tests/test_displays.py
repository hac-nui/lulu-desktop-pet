import unittest

from lulu_pet.displays import Display, DesktopRegion, Rect
from lulu_pet.movement import Point


class DisplayRegionTests(unittest.TestCase):
    def setUp(self):
        self.left=Display("left",Rect(-1280,100,1280,984),Rect(-1280,100,1280,1024),1.25)
        self.main=Display("main",Rect(0,0,1920,1040),Rect(0,0,1920,1080),1.5,True)
        self.upper=Display("upper",Rect(1920,-900,1600,860),Rect(1920,-900,1600,900),1)
        self.region=DesktopRegion((self.left,self.main,self.upper))

    def test_negative_coordinates_are_real_screen_positions(self):
        point=Point(-800,300)
        self.assertEqual(self.region.for_point(point).id,"left")
        self.assertEqual(self.region.clamp(point,192,208),point)

    def test_gap_is_not_a_screen_and_falls_back_to_nearest_work_area(self):
        self.assertFalse(self.region.contains_window(Point(2000,300),192,208))
        fixed=self.region.clamp(Point(2000,300),192,208)
        self.assertTrue(self.region.contains_window(fixed,192,208))

    def test_taskbar_and_confined_drag_are_excluded(self):
        fixed=self.region.clamp(Point(1870,1010),192,208,"main")
        self.assertEqual(fixed,Point(1728,832))
        self.assertEqual(self.region.clamp(Point(-500,500),192,208,"main").x,0)

    def test_removed_monitor_restores_into_a_remaining_screen(self):
        single=DesktopRegion((self.main,))
        fixed=single.clamp(Point(-900,400),192,208,"left")
        self.assertTrue(single.contains_window(fixed,192,208))
        self.assertEqual(single.display("left"),self.main)

    def test_size_is_scaled_once_and_remains_proportional(self):
        self.assertEqual(self.main.sprite_size(100),(288,312))
        self.assertEqual(self.left.sprite_size(60),(144,156))
        self.assertEqual(self.upper.sprite_size(140),(269,291))

    def test_identical_geometry_and_scale_have_a_stable_signature(self):
        self.assertEqual(self.region.signature,DesktopRegion((self.left,self.main,self.upper)).signature)
        with self.assertRaises(ValueError):DesktopRegion(())
