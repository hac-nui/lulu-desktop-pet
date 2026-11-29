"""Extract generated pose strips with one scale and a registered foot baseline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import median

from PIL import Image, ImageChops, ImageDraw, ImageFilter


COUNTS = {"petting": 6, "feeding": 8, "gaze": 8, "sleep": 8,
          "highfive": 6, "adjust_hat": 6, "protect_hat": 6, "full": 6, "attention": 4}


def split_bounds(source: Image.Image, count: int) -> list[tuple[int, int, int, int]]:
    alpha = source.getchannel("A")
    mask = alpha.point(lambda a: 255 if a >= 48 else 0)
    bounds = mask.getbbox()
    if bounds is None or alpha.getextrema()[0] != 0:
        raise ValueError("A nonempty transparent RGBA strip is required")
    left, top, right, bottom = bounds
    counts = [mask.crop((x, top, x + 1, bottom)).histogram()[255] for x in range(source.width)]
    width = (right - left) / count
    cuts = [left]
    for index in range(1, count):
        expected = left + index * width
        candidates = range(max(cuts[-1] + 10, int(expected - width * 0.25)),
                           min(right, int(expected + width * 0.25)))
        cut = min(candidates, key=lambda x: (counts[x], abs(x - expected)))
        if counts[cut] > 3:
            raise ValueError(f"No clear pose boundary at {index}: {counts[cut]} opaque pixels")
        cuts.append(cut)
    cuts.append(right)
    result = []
    for a, b in zip(cuts, cuts[1:]):
        local = mask.crop((a, 0, b, source.height)).getbbox()
        if local is None:
            raise ValueError("Empty pose")
        result.append((a + local[0], local[1], a + local[2], local[3]))
    return result


def extract(source_path: Path, count: int, reference: Image.Image) -> tuple[list[Image.Image], dict]:
    source = Image.open(source_path).convert("RGBA")
    boxes = split_bounds(source, count)
    ref_box = reference.getchannel("A").point(lambda a: 255 if a >= 48 else 0).getbbox()
    crops = []
    removed = []
    for box in boxes:
        crop = source.crop(box)
        alpha = crop.getchannel("A")
        component = alpha.point(lambda a: 255 if a >= 32 else 0)
        seed = (crop.width // 2, crop.height // 2)
        if component.getpixel(seed) != 255:
            raise ValueError("No connected body at the expected pose center")
        ImageDraw.floodfill(component, seed, 128)
        keep = component.point(lambda a: 255 if a == 128 else 0).filter(ImageFilter.MaxFilter(3))
        cleaned = ImageChops.multiply(alpha, keep)
        removed.append(sum(alpha.histogram()[1:]) - sum(cleaned.histogram()[1:]))
        crop.putalpha(cleaned)
        crops.append(crop.crop(cleaned.getbbox()))
    ref_height = ref_box[3] - ref_box[1]
    scale = ref_height / median(crop.height for crop in crops)
    # A shared scale prevents breathing, nodding or head lean becoming size changes.
    widest = max(crop.width for crop in crops)
    scale = min(scale, (reference.width - 16) / widest)
    baseline = ref_box[3]
    frames = []
    rendered_bounds = []
    for box, crop in zip(boxes, crops):
        alpha = crop.getchannel("A")
        feet = alpha.crop((0, max(0, crop.height - max(3, int(crop.height * 0.045))), crop.width, crop.height))
        projection = [sum(value * count for value, count in enumerate(
            feet.crop((x, 0, x + 1, feet.height)).histogram())) for x in range(feet.width)]
        foot_anchor = sum(x * mass for x, mass in enumerate(projection)) / max(1, sum(projection))
        resized = crop.resize((max(1, round(crop.width * scale)), max(1, round(crop.height * scale))), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", reference.size)
        x = round(reference.width / 2 - foot_anchor * scale)
        y = baseline - resized.height
        if x < 1 or y < 1 or x + resized.width >= reference.width - 1:
            raise ValueError(f"Pose would clip: {box}, destination {(x, y, resized.width, resized.height)}")
        canvas.alpha_composite(resized, (x, y))
        frames.append(canvas)
        rendered_bounds.append(canvas.getchannel("A").getbbox())
    return frames, {"source": str(source_path), "source_size": source.size, "source_bounds": boxes,
                    "scale": scale, "baseline": baseline, "rendered_bounds": rendered_bounds,
                    "detached_pixels_removed": removed}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--asset-root", type=Path, required=True)
    parser.add_argument("--qa", type=Path, required=True)
    args = parser.parse_args()
    reference = Image.open(args.asset_root / "idle" / "frame_001.png").convert("RGBA")
    args.qa.mkdir(parents=True, exist_ok=True)
    report = {}
    sheet = Image.new("RGB", (192 * 8, 232 * len(COUNTS)), "#eef1f4")
    draw = ImageDraw.Draw(sheet)
    for row, (name, count) in enumerate(COUNTS.items()):
        path = args.sources / (name + ".png")
        if not path.exists():
            continue
        frames, item = extract(path, count, reference)
        if name == "highfive":
            # The approved invitation/contact uses the viewer-left paw throughout.
            frames = [frames[5], *frames[1:]]
            item["playback_source_frames"] = [5, 1, 2, 3, 4, 5]
        destination = args.asset_root / name
        destination.mkdir(exist_ok=True)
        for index, frame in enumerate(frames):
            frame.save(destination / f"frame_{index + 1:03d}.png")
            sheet.paste(frame, (index * 192, row * 232 + 24), frame)
        draw.text((8, row * 232 + 5), name, fill="#24262a")
        rgb_frames = []
        for frame in frames:
            preview = Image.new("RGB", frame.size, "#eef1f4")
            preview.paste(frame, mask=frame.getchannel("A"))
            rgb_frames.append(preview)
        rgb_frames[0].save(args.qa / (name + ".gif"), save_all=True, append_images=rgb_frames[1:],
                           duration=220, loop=0)
        report[name] = item
    sheet.save(args.qa / "contact-sheet.png")
    (args.qa / "extraction.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"extracted": list(report), "expected": list(COUNTS), "qa": str(args.qa)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
