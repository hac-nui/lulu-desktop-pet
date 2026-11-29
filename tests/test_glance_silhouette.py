from pathlib import Path
import unittest
from PIL import Image,ImageChops,ImageFilter
from lulu_pet.clip_library import ClipLibrary

ROOT=Path(__file__).resolve().parents[1]/'assets/lulu'
class GlanceSilhouetteTests(unittest.TestCase):
    def test_turns_keep_one_edge_and_a_stationary_pouch(self):
        lib=ClipLibrary(ROOT/'clips')
        with Image.open(ROOT/'idle/frame_001.png') as f:
            body=f.convert('RGBa').crop((0,130,192,208)).tobytes()
        for index in range(17):
            im=lib.frame('idle-look',index/30)
            a=im.getchannel('A')
            solid=a.point(lambda v:255 if v>=245 else 0).filter(ImageFilter.MaxFilter(3))
            band=a.point(lambda v:255 if 30<=v<230 else 0)
            far=ImageChops.subtract(band,solid)
            self.assertLess(far.histogram()[255],75,index)
            self.assertEqual(im.convert('RGBa').crop((0,130,192,208)).tobytes(),body,index)
            for lid in (0,4,8):
                b=lib.frame('scan-blink',(index*9+lid)/30)
                self.assertEqual(b.convert('RGBa').crop((0,130,192,208)).tobytes(),body)
                if lid==0:self.assertEqual(im.convert('RGBa').tobytes(),b.convert('RGBa').tobytes())
