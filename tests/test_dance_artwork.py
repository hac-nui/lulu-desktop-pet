from pathlib import Path
import unittest
from lulu_pet.clip_library import ClipLibrary
from lulu_pet.dance import ROUTINE_LANDINGS, release_frame

CLIPS=Path(__file__).resolve().parents[1]/"assets/lulu/clips"

class DanceArtworkTests(unittest.TestCase):
    def test_interrupting_the_hop_selects_a_real_landing(self):
        library=ClipLibrary(CLIPS)
        clip="dance-outro"
        count=library.count(clip)
        track=library.specs[clip]["dance_shadow"]
        self.assertEqual(len(track),count)
        top=library.frame(clip,8/30).getchannel("A").point(lambda a:255 if a>=160 else 0)
        self.assertLess(top.getbbox()[3],183)
        self.assertLess(track[8][1],16)
        landing=release_frame(clip,8,count)
        self.assertGreater(landing,8)
        grounded=library.frame(clip,landing/30).getchannel("A").point(lambda a:255 if a>=160 else 0)
        self.assertIn(grounded.getbbox()[3],(186,187,188))
        self.assertEqual(track[-1],[0,16])

    def test_exposed_outer_pouch_eye_keeps_its_pupil_and_rim_at_full_size(self):
        library=ClipLibrary(CLIPS)
        # On this landing the forward arm reveals both eyes of the pufferfish bag.
        # A warm-colour-only extraction used to cut straight through its outer pupil.
        for clip in ("dance-routine","dance-routine-clap"):
            im=library.detail_frame((clip,21))
            pupil=im.getpixel((180,282))
            rim=im.getpixel((185,282))
            self.assertGreaterEqual(min(pupil[3],rim[3]),224)
            self.assertLess(max(pupil[:3]),85)
            self.assertGreater(min(rim[:3]),165)

    def test_cheer_uses_the_dancers_planted_foot_on_each_landing(self):
        library=ClipLibrary(CLIPS)
        for index in ROUTINE_LANDINGS:
            regular=library.frame("dance-routine",index/30)
            cheer=library.frame("dance-routine-clap",index/30)
            feet=(0,155,192,208)
            self.assertEqual(regular.crop(feet).convert("RGBa").tobytes(),
                             cheer.crop(feet).convert("RGBa").tobytes())
            floor=regular.getchannel("A").point(lambda a:255 if a>=160 else 0).getbbox()[3]
            self.assertIn(floor,(186,187,188))
