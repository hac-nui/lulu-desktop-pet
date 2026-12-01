import unittest
from pathlib import Path
from threading import Event
from lulu_pet.clip_library import ClipLibrary

from PIL import Image, ImageDraw

from lulu_pet.desktop_image import DetailLookahead, color_key_image, contact_shadow, prepare_actor_frame, resize_sprite


class DesktopImageTests(unittest.TestCase):
    def test_sparse_resize_preserves_lanczos_rgba_at_both_axes_and_borders(self):
        source = Image.new("RGBA", (192, 208), (11, 244, 76, 0))
        patch = Image.new("RGBA", (68, 117))
        patch.putdata([((i * 113) % 256, (i * 173) % 256, (i * 197) % 256, (i * 79) % 256)
                       for i in range(patch.width * patch.height)])
        source.paste(patch, (124, 91))
        for size in ((117, 103), (377, 409), (384, 208), (192, 409), (235, 475)):
            with self.subTest(size=size):
                expected = source.resize(size, Image.Resampling.LANCZOS)
                self.assertEqual(resize_sprite(source, size).tobytes(), expected.tobytes())

    def test_lookahead_crosses_meal_clips_with_matching_mask_and_pixels(self):
        clips = ClipLibrary(Path(__file__).resolve().parents[1] / "assets/lulu/clips")
        self.addCleanup(clips.close)
        ahead = DetailLookahead(clips, ("feed-open", "feed-eat", "feed-close"))
        self.addCleanup(ahead.close)
        token, size = ("feed-eat", 0), (377, 409)
        ahead.request_after(("feed-open", clips.count("feed-open") - 1), size)
        self.assertEqual(len(ahead._pending), ahead.LIMIT)
        ahead._pending[(token, size)].result(timeout=5)
        mask, prepared = ahead.take(token, size)
        ref = color_key_image(clips.detail_frame(token).resize(size, Image.Resampling.LANCZOS))
        self.assertEqual(mask.tobytes(), ref.getchannel("A").tobytes())
        self.assertEqual(prepared.tobytes(), contact_shadow(ref).tobytes())
        ahead.close()
        self.assertFalse(ahead._clips._page_archives)
        self.assertTrue(all(not thread.is_alive() for thread in ahead._executor._threads))

    def test_lookahead_preserves_translucent_edges_for_native_overlays(self):
        clips = ClipLibrary(Path(__file__).resolve().parents[1] / "assets/lulu/clips")
        self.addCleanup(clips.close)
        ahead = DetailLookahead(clips, ("feed-open",), color_key=False)
        self.addCleanup(ahead.close)
        token, size = ("feed-open", 1), (288, 312)
        ahead.request_after(("feed-open", 0), size)
        ahead._pending[token, size].result(timeout=5)
        mask, frame = ahead.take(token, size)

        source = resize_sprite(clips.detail_frame(token), size)
        self.assertEqual(frame.getchannel("A").tobytes(), contact_shadow(source).getchannel("A").tobytes())
        self.assertEqual(mask.tobytes(), color_key_image(source).getchannel("A").tobytes())

    def test_native_click_frame_corrects_dark_matte_without_changing_coverage(self):
        clips = ClipLibrary(Path(__file__).resolve().parents[1] / "assets/lulu/clips")
        self.addCleanup(clips.close)
        source = clips.frame("act-body_tap", 11 / clips.fps)
        _, frame = prepare_actor_frame(source, color_key=False, contact=0)
        edge = (161, 129)

        self.assertLess(source.getpixel(edge)[0], 110)
        self.assertGreater(frame.getpixel(edge)[0], 180)
        self.assertEqual(frame.getchannel("A").tobytes(), source.getchannel("A").tobytes())
        self.assertEqual(frame.crop((75, 60, 117, 104)).tobytes(),
                         source.crop((75, 60, 117, 104)).tobytes())

    def test_a_late_lookahead_is_discarded_and_window_close_joins_worker(self):
        clips = ClipLibrary(Path(__file__).resolve().parents[1] / "assets/lulu/clips")
        self.addCleanup(clips.close)
        ahead = DetailLookahead(clips, ("feed-open",))
        started = Event()
        finish = Event()

        def block(*args):
            started.set()
            finish.wait(3)

        ahead._prepare = block
        size = (377, 409)
        try:
            ahead.request_after(("feed-open", 0), size)
            self.assertTrue(started.wait(2))
            self.assertIsNone(ahead.take(("feed-open", 1), size))
            ahead.clear()
            self.assertFalse(ahead._pending)
        finally:
            finish.set()
            ahead.close()
        self.assertTrue(all(not thread.is_alive() for thread in ahead._executor._threads))

    def test_cup_uses_its_own_sequence_and_matches_foreground_detail(self):
        clips = ClipLibrary(Path(__file__).resolve().parents[1] / "assets/lulu/clips")
        self.addCleanup(clips.close)
        ahead = DetailLookahead(clips, ("feed-open", "feed-eat", "feed-close"))
        self.addCleanup(ahead.close)
        size = (377, 409)
        for name in ("rest-cup-enter", "rest-cup-close"):
            token = (name, clips.count(name) - 1)
            ahead.request_after((name, token[1] - 1), size, (name,))
            self.assertEqual(set(ahead._pending), {(token, size)})
            ahead._pending[(token, size)].result(timeout=5)
            mask, frame = ahead.take(token, size)
            ref = color_key_image(resize_sprite(clips.detail_frame(token), size))
            self.assertEqual(mask.tobytes(), ref.getchannel("A").tobytes())
            self.assertEqual(frame.tobytes(), contact_shadow(ref).tobytes())

    def test_color_key_output_has_no_partly_blended_edge_and_keeps_source_intact(self):
        source = Image.new("RGBA", (256, 1))
        source.putdata([(239, 168, 42, alpha) for alpha in range(256)])
        before = source.tobytes()
        output = color_key_image(source)
        self.assertEqual(set(output.getchannel("A").getdata()), {0, 255})
        self.assertEqual(output.getpixel((95, 0)), (239, 168, 42, 0))
        self.assertEqual(output.getpixel((96, 0)), (239, 168, 42, 255))
        self.assertEqual(source.tobytes(), before)

    def test_removes_exterior_matte_without_erasing_white_art_or_silhouette(self):
        sprite = Image.new("RGBA", (24, 24))
        draw = ImageDraw.Draw(sprite)
        draw.rectangle((2, 2, 21, 21), fill=(223, 217, 199, 170))
        draw.rectangle((3, 3, 20, 20), fill=(128, 83, 41, 255))
        draw.rectangle((9, 9, 13, 13), fill=(255, 251, 246, 255))
        result = color_key_image(sprite)
        self.assertLess(result.getpixel((2, 10))[2], 90)
        self.assertEqual(result.getpixel((11, 11)), sprite.getpixel((11, 11)))
        self.assertEqual(result.getchannel("A").tobytes(),
                         sprite.getchannel("A").point(lambda v: 255 if v >= 96 else 0).tobytes())

    def test_high_dpi_pickup_reads_native_detail_for_the_same_authored_frame(self):
        library = ClipLibrary(Path(__file__).resolve().parents[1] / "assets/lulu/clips")
        frame = library.frame("recovery-pickup", 13 / 30)
        detail = library.detail_frame(frame.info["lulu_frame"])
        self.assertEqual(detail.size, (384, 416))
        self.assertEqual(detail.getchannel("A").tobytes(),
                         frame.convert("RGBa").resize(detail.size, Image.Resampling.LANCZOS).getchannel("a").tobytes())
        self.assertIsNone(library.detail_frame(("recovery-pickup", -1)))
        self.assertIsNone(library.detail_frame(("unavailable", 0)))

    def test_contact_shadow_is_optional_and_leaves_source_unchanged(self):
        source = Image.new("RGBA", (192, 208), (0, 0, 0, 0))
        before = source.tobytes()
        output = contact_shadow(source)
        self.assertEqual(output.getpixel((96, 187))[3], 255)
        self.assertEqual(output.getpixel((0, 0))[3], 0)
        self.assertEqual(source.tobytes(), before)
        lifted = contact_shadow(source, lifted=True)
        self.assertEqual(lifted.tobytes(), before)
