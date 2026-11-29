import unittest
from pathlib import Path
from lulu_pet.clip_library import ClipLibrary

ROOT=Path(__file__).resolve().parents[1]/"assets/lulu/clips"

class HappyWristTests(unittest.TestCase):
    def test_greeting_is_a_continuous_lateral_reach_before_the_paw_rises(self):
        clips=ClipLibrary(ROOT)
        # The left paw passes through the space beside the belly before
        # reaching the cheek. Both extrema alone also passed in motion.6.
        edges=[]
        for idx in range(19):
            mask=clips.frame('expression-happy',idx/30).getchannel('A')
            box=mask.crop((0,99,68,146)).point(lambda a:255 if a>192 else 0).getbbox()
            self.assertIsNotNone(box)
            edges.append(box[0])
        self.assertGreater(min(edges[0],edges[-1])-min(edges),10)
        self.assertLessEqual(max(abs(a-b) for a,b in zip(edges,edges[1:])),7)

    def test_all_emotion_exits_start_from_their_actual_happy_anchor(self):
        clips=ClipLibrary(ROOT)
        for state in ('crying','angry','waiting','thinking','talking','failed'):
            for k in range(5):
                src=clips.frame('expression-happy',round(k*71/4)/30)
                join=clips.frame('join-happy-'+state,k*7/30)
                self.assertEqual(src.convert('RGBa').tobytes(),join.convert('RGBa').tobytes())
