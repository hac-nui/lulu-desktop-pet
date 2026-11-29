"""Extract and preview the exact encoded native pet atlas without redrawing art."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw


STATES = (("idle", 6), ("running-right", 8), ("running-left", 8),
          ("waving", 4), ("jumping", 5), ("failed", 8),
          ("waiting", 6), ("running", 6), ("review", 6))


def save_gif(frames, path, duration=180):
    frames[0].save(path, save_all=True, append_images=frames[1:],
                   duration=duration, loop=0, disposal=2, optimize=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("atlas", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    atlas = Image.open(args.atlas).convert("RGBA")
    if atlas.size != (1536, 2288):
        raise ValueError("Expected a v2 atlas")
    args.output.mkdir(parents=True, exist_ok=True)
    rows = {}
    all_frames = []
    for row, (state, count) in enumerate(STATES):
        frames_dir = args.output / "frames" / state
        frames_dir.mkdir(parents=True, exist_ok=True)
        frames = [atlas.crop((col * 192, row * 208, (col + 1) * 192, (row + 1) * 208))
                  for col in range(count)]
        for col, frame in enumerate(frames):
            frame.save(frames_dir / f"{col:02d}.png")
            canvas = Image.new("RGB", (192, 232), "#f1f3f5")
            canvas.paste(frame, (0, 24), frame)
            ImageDraw.Draw(canvas).text((8, 6), state, fill="#202428")
            all_frames.append(canvas)
        rows[state] = frames
    look = [atlas.crop((col * 192, row * 208, (col + 1) * 192, (row + 1) * 208))
            for row in (9, 10) for col in range(8)]
    save_gif(look, args.output / "look-loop.gif", 160)
    jump = rows["idle"] + rows["jumping"] + rows["idle"]
    save_gif(jump, args.output / "idle-jump-idle.gif")
    save_gif(all_frames, args.output / "all-states.gif")
    stills = Image.new("RGB", (768, 232), "#f1f3f5")
    for col, (label, frame) in enumerate(zip(("UP", "RIGHT", "DOWN", "LEFT"), look[::4])):
        stills.paste(frame, (col * 192, 24), frame)
        ImageDraw.Draw(stills).text((col * 192 + 8, 6), label, fill="#202428")
    stills.save(args.output / "four-stills.png")
    print(f"Extracted 57 standard + 16 look frames from {args.atlas}")


if __name__ == "__main__":
    main()
