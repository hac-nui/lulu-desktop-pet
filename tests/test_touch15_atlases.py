import unittest
from pathlib import Path

from lulu_pet.clip_library import ClipLibrary
from PIL import Image


CLIPS = Path(__file__).resolve().parents[1] / 'assets/lulu/clips'
REPAIRS = {
    'act-body_tap': ('act-body_tap.webp', 45, {4, 5}),
    'touch-nuzzle': ('touch-nuzzle-motion4.webp', 36, set(range(24, 30))),
    'brush-exit': ('brush-exit-motion7.webp', 45, set(range(19, 31))),
}


class Touch15AtlasTests(unittest.TestCase):
    def test_selected_atlases_change_only_the_visible_repair_beats(self):
        library = ClipLibrary(CLIPS)
        for name, (previous, count, edits) in REPAIRS.items():
            with self.subTest(name=name), Image.open(CLIPS / previous) as image:
                original = image.convert('RGBA')
                spec = library.specs[name]
                motion15 = f'{name}-motion15.webp'
                # The old brush repair is still available for this historical
                # check. The current actor's brush joins are checked separately.
                if name != 'brush-exit':
                    self.assertEqual(spec['file'], motion15)
                self.assertEqual(library.count(name), count)
                previous_repair = library._decode(name, motion15, count)
                with Image.open(CLIPS / motion15) as preferred:
                    preferred = preferred.convert('RGBA')
                    touched = set()
                    for i in range(count):
                        x, y = i % 8 * 192, i // 8 * 208
                        box = (x, y, x + 192, y + 208)
                        before = original.crop(box)
                        after = previous_repair[i]
                        self.assertEqual(after.info['lulu_frame'], (name, i))
                        self.assertEqual(after.tobytes(), preferred.crop(box).tobytes())
                        if before.tobytes() != after.tobytes():
                            touched.add(i)
                        if name == 'brush-exit':
                            self.assertEqual(after.getchannel('A').tobytes(), before.getchannel('A').tobytes())
                        if name == 'touch-nuzzle':
                            planted = (0, 133, 192, 208)
                            self.assertEqual(after.crop(planted).tobytes(), before.crop(planted).tobytes())
                    self.assertEqual(touched, edits)

    def test_brush_join_keeps_the_existing_loop_endpoint(self):
        library = ClipLibrary(CLIPS)
        join = library.specs['brush-exit']['brush_join']
        self.assertEqual(join, 8)
        self.assertEqual(library.frame('brush-exit', 0).tobytes(), library.frame('brush', join/30).tobytes())


if __name__ == '__main__':
    unittest.main()
