"""Apply one idle-matched transform while preserving generated airborne offsets."""

import argparse
from pathlib import Path

from PIL import Image


def bounds(image):
    return image.getchannel("A").point(lambda a: 255 if a > 16 else 0).getbbox()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("frames", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    files = sorted(args.frames.glob("*.png"))
    frames = [Image.open(path).convert("RGBA") for path in files]
    if len(frames) != 5:
        raise ValueError("Expected five generated jump frames")
    ref = bounds(Image.open(args.reference).convert("RGBA"))
    first = bounds(frames[0])
    scale = (ref[3] - ref[1]) / (first[3] - first[1])
    size = (round(192 * scale), round(208 * scale))
    x = round((ref[0] + ref[2]) / 2 - (first[0] + first[2]) / 2 * scale)
    y = round(ref[3] - first[3] * scale)
    for frame in frames:
        box = bounds(frame)
        if (box[0] * scale + x < 1 or box[1] * scale + y < 1 or
                box[2] * scale + x > 191 or box[3] * scale + y > 207):
            raise ValueError("The shared registration would clip a pose")
    args.output.mkdir(parents=True, exist_ok=True)
    for file, frame in zip(files, frames):
        canvas = Image.new("RGBA", (192, 208))
        canvas.alpha_composite(frame.resize(size, Image.Resampling.LANCZOS), (x, y))
        canvas.save(args.output / file.name)
    print(f"Shared scale={scale:.6f}, offset=({x},{y}); airborne offsets preserved")


if __name__ == "__main__":
    main()
