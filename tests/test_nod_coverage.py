from io import BytesIO
import json
from pathlib import Path
import unittest
from zipfile import ZipFile
from PIL import Image

class NodCoverage(unittest.TestCase):
    def test_all_nod_cells_keep_right_crown_in_atlas_and_pages(self):
        root = Path(__file__).resolve().parents[1] / 'assets/lulu/clips'
        spec = json.loads((root / 'manifest.json').read_bytes())['clips']['drink-thanks']
        self.assertEqual(spec['frames'], 42)
        for scale, prefix in ((1, ''), (2, 'detail_')):
            w, h = 192 * scale, 208 * scale
            with Image.open(root / spec[prefix+'file']) as atlas, ZipFile(root / spec[prefix+'pages']) as pages:
                for i in range(42):
                    with self.subTest(scale=scale, frame=i):
                        left, top = i % 8 * w, i // 8 * h
                        cell = atlas.crop((left, top, left+w, top+h)).convert('RGBA')
                        page = Image.open(BytesIO(pages.read(f'{i}.webp'))).convert('RGBA')
                        self.assertEqual(cell.tobytes(), page.tobytes())
                        alpha = page.getchannel('A').crop((96*scale, 0, w, 105*scale//2))
                        self.assertGreater(sum(alpha.histogram()[224:]), 370 * scale**2)
