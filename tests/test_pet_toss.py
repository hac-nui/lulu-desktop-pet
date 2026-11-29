import unittest

from lulu_pet.pet_toss import PointerTrail, PetToss
from lulu_pet.displays import Rect
from lulu_pet.movement import Point


class PetTossTests(unittest.TestCase):
    def test_fast_release_is_bounded_but_pausing_before_release_is_gentle(self):
        trail=PointerTrail()
        for now,x in ((0,0),(0.04,30),(0.08,110),(0.12,180)):
            trail.add(now,Point(x,0))
        velocity=trail.release(0.13,1)
        self.assertIsNotNone(velocity)
        self.assertLessEqual(abs(velocity[0]),1200)
        self.assertIsNone(trail.release(0.4,1))

    def test_jitter_and_too_short_samples_do_not_throw(self):
        trail=PointerTrail()
        for now,x in ((0,0),(0.04,1),(0.08,0),(0.12,1)):
            trail.add(now,Point(x,0))
        self.assertIsNone(trail.release(0.13,1))
        trail=PointerTrail()
        trail.add(0,Point(0,0))
        trail.add(0.001,Point(100,0))
        self.assertIsNone(trail.release(0.002,1))

    def test_fixed_step_bounces_and_eventually_stops_in_negative_work_area(self):
        area=Rect(-1200,0,1200,900)
        toss=PetToss(Point(-500,200),(1100,-200),area,(192,208),0,1)
        positions=[]
        for tick in range(200):
            toss.advance(tick/60)
            p=toss.position
            self.assertTrue(area.x<=p.x<=area.right-192)
            self.assertTrue(area.y<=p.y<=area.bottom-208)
            positions.append(p)
        self.assertFalse(toss.active)
        self.assertGreater(len(set(positions)),20)
        self.assertGreater(toss.physics_steps,100)

    def test_pause_shifts_time_and_cancel_is_immediate(self):
        toss=PetToss(Point(300,100),(700,0),Rect(0,0,1200,900),(192,208),0,1,lift_started_at=-.8)
        toss.advance(0.1)
        before=toss.position
        toss.shift_clock(100)
        self.assertAlmostEqual(toss.lift_started_at, 99.2)
        toss.advance(100.1)
        self.assertEqual(toss.position,before)
        toss.cancel()
        toss.advance(200)
        self.assertFalse(toss.active)
        self.assertEqual(toss.position,before)
