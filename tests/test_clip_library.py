from pathlib import Path
import tempfile
import unittest
from io import BytesIO
from zipfile import ZipFile

from PIL import Image

from lulu_pet.clip_library import PAGE_ARCHIVE_LIMIT, ClipLibrary


ROOT=Path(__file__).resolve().parents[1]


class ClipLibraryTests(unittest.TestCase):
    def test_three_families_have_dense_nonblank_clips(self):
        library=ClipLibrary(ROOT/"assets/lulu/clips")
        for name in ("pet-enter","pet-loop","pet-exit","lift-enter","land","pickup","carry","deliver"):
            with self.subTest(name=name):
                count=library.count(name)
                self.assertGreaterEqual(count,12)
                for index in range(count):
                    frame=library.frame(name,index/30)
                    self.assertEqual(frame.size,(192,208))
                    box=frame.getchannel("A").getbbox()
                    self.assertIsNotNone(box)
                    self.assertTrue(0<box[0]<box[2]<192 and 0<box[1]<box[3]<208)

    def test_clamp_loop_and_cache_are_bounded(self):
        library=ClipLibrary(ROOT/"assets/lulu/clips",cache_limit=2)
        first=library.frame("pet-loop",0)
        repeated=library.frame("pet-loop",0.8,loop=True)
        self.assertEqual(first.tobytes(),repeated.tobytes())
        last=library.frame("pet-enter",100)
        self.assertEqual(last.tobytes(),library.frame("pet-enter",29/30).tobytes())
        library.frame("pickup",0)
        library.frame("carry",0)
        self.assertLessEqual(len(library.cache),2)

    def test_missing_or_corrupt_data_fails_once_and_allows_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            library=ClipLibrary(Path(folder))
            self.assertIsNone(library.frame("missing",1))
            self.assertEqual(library.count("missing"),0)
        library=ClipLibrary(ROOT/"assets/lulu/clips")
        library.specs["bad"]={"file":"../outside.webp","frames":24}
        self.assertIsNone(library.frame("bad",0))
        self.assertIn("bad",library.failed)

    def test_frame_tokens_remain_stable_after_decoded_atlas_eviction(self):
        library=ClipLibrary(ROOT/"assets/lulu/clips",cache_limit=1)
        first=library.frame("pet-loop",0.1)
        token=first.info["lulu_frame"]
        library.frame("carry",0)
        reloaded=library.frame("pet-loop",0.1)
        self.assertIsNot(first,reloaded)
        self.assertEqual(token,reloaded.info["lulu_frame"])
        self.assertEqual(first.tobytes(),reloaded.tobytes())

    def test_page_archives_are_reused_bounded_and_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            library = ClipLibrary(Path(folder))
            self.addCleanup(library.close)
            image = Image.new("RGBA", (192, 208), (72, 54, 40, 255))
            data = BytesIO()
            image.save(data, lossless=True, format="WebP")
            for index in range(PAGE_ARCHIVE_LIMIT + 1):
                filename = f"page{index}.zip"
                with ZipFile(library.root / filename, "w") as archive:
                    for frame in (0, 1):
                        archive.writestr(f"{frame}.webp", data.getvalue())
                library.specs[str(index)] = {"pages": filename, "frames": 2}

            try:
                first = library.frame("0", 0)
                archive = library._page_archives["page0.zip"]
                second = library.frame("0", 1 / 30)
                self.assertIs(library._page_archives["page0.zip"], archive)
                self.assertEqual(first.tobytes(), second.tobytes())
                self.assertEqual(second.info["lulu_frame"], ("0", 1))
                for index in range(1, PAGE_ARCHIVE_LIMIT + 1):
                    self.assertIsNotNone(library.frame(str(index), 0))
                self.assertEqual(len(library._page_archives), PAGE_ARCHIVE_LIMIT)
                self.assertIsNone(archive.fp)
                active = tuple(library._page_archives.values())
            finally:
                library.close()
            self.assertTrue(all(archive.fp is None for archive in active))
            self.assertFalse(library.pages)
            library.close()

    def test_invalid_page_access_releases_the_archive_and_uses_atlas(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            with ZipFile(path / "missing.zip", "w"):
                pass
            atlas = Image.new("RGBA", (192 * 8, 208), (100, 25, 3, 255))
            atlas.save(path / "fallback.webp", lossless=True)
            library = ClipLibrary(path)
            library.specs["clip"] = {"file": "fallback.webp", "frames": 1, "pages": "missing.zip"}
            try:
                self.assertEqual(library.frame("clip", 0).tobytes(), atlas.crop((0, 0, 192, 208)).tobytes())
                self.assertIn("missing.zip", library.unavailable_pages)
                self.assertNotIn("missing.zip", library._page_archives)
                (path / "missing.zip").unlink()
            finally:
                library.close()
