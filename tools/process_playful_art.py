"""Normalize generated fetch/social strips and isolated props without drawing art."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from process_lively_art import extract, split_bounds


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--assets", required=True, type=Path)
    args = parser.parse_args()
    sources = args.run / "sources"
    qa = args.run / "art-qa"
    qa.mkdir(parents=True, exist_ok=True)
    reference = Image.open(args.assets / "idle" / "frame_001.png").convert("RGBA")
    fetch, fetch_report = extract(sources / "fetch.png", 8, reference)
    social_a, report_a = extract(sources / "social-a.png", 4, reference)
    social_b, report_b = extract(sources / "social-b.png", 4, reference)
    clips = {"fetch": fetch, "social": social_a + social_b}
    props_source = Image.open(sources / "props.png").convert("RGBA")
    props = []
    for box in split_bounds(props_source, 2):
        crop = props_source.crop(box)
        alpha = crop.getchannel("A")
        mask = alpha.point(lambda a: 255 if a >= 32 else 0)
        seed = crop.width // 2, crop.height // 2
        if mask.getpixel(seed) != 255:
            raise ValueError("Prop has no connected center")
        ImageDraw.floodfill(mask, seed, 128)
        keep = mask.point(lambda p: 255 if p == 128 else 0).filter(ImageFilter.MaxFilter(3))
        crop.putalpha(ImageChops.multiply(alpha, keep))
        crop = crop.crop(crop.getbbox())
        crop.thumbnail((36, 36), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (48, 48))
        canvas.alpha_composite(crop, ((48 - crop.width) // 2, (48 - crop.height) // 2))
        # Colorkey Tk windows cannot retain per-pixel edge alpha without a light halo.
        canvas.putalpha(canvas.getchannel("A").point(lambda p: 255 if p >= 96 else 0))
        props.append(canvas)
    clips["props"] = props
    sheet = Image.new("RGB", (1536, 232 * 3), "#eef1f4")
    draw = ImageDraw.Draw(sheet)
    errors = []
    for row, (clip, frames) in enumerate(clips.items()):
        folder = args.assets / clip
        folder.mkdir(parents=True, exist_ok=True)
        for index, frame in enumerate(frames):
            bounds = frame.getchannel("A").point(lambda p: 255 if p >= 48 else 0).getbbox()
            if bounds is None or bounds[0] <= 0 or bounds[1] <= 0 or bounds[2] >= frame.width or bounds[3] >= frame.height:
                errors.append(f"{clip}[{index}]: empty or clipped")
            frame.save(folder / f"frame_{index + 1:03d}.png")
            sheet.paste(frame, (index * 192, row * 232 + 24), frame)
        draw.text((8, row * 232 + 6), clip, fill="#27343b")
    sheet.save(qa / "contact-sheet.png")
    report = {"ok": not errors, "errors": errors, "fetch": fetch_report,
              "social_a": report_a, "social_b": report_b, "props_source_bounds": split_bounds(props_source, 2)}
    (qa / "extraction.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": not errors, "errors": errors, "new_frames": 18}))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
