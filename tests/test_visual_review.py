import hashlib
import importlib.util
from pathlib import Path
import sys
import unittest

from PIL import Image


@unittest.skipUnless(importlib.util.find_spec("cv2"),"Visual tooling uses optional build requirements")
class VisualReviewTests(unittest.TestCase):
    def test_known_rejected_double_face_is_flagged(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
        from qa_v3 import dark_landmarks
        with Image.open(Path(__file__).parent/"fixtures/ghost-land.png") as frame:
            self.assertGreater(dark_landmarks(frame.convert("RGBA")),3)

    def test_approval_is_bound_to_exact_pixels_and_frame_not_just_a_name(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
        from qa_v3 import review_approved
        frame=Image.new("RGBA",(192,208),(255,200,0,255))
        data={"approvals":[{"clip":"test","frame":2,"rgba_sha256":hashlib.sha256(frame.tobytes()).hexdigest()}]}
        self.assertTrue(review_approved(data,"test",2,frame))
        self.assertFalse(review_approved(data,"test",3,frame))
        frame.putpixel((90,80),(0,0,0,255))
        self.assertFalse(review_approved(data,"test",2,frame))
