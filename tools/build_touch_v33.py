"""Author subtle touch reactions from reviewed poses; omit the mouthless source pose."""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw
from build_continuous_clips import normalize, bake_rife
from build_dance_clips import planted

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--rife", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.work.exists():
        raise FileExistsError("Use new candidate directories")
    args.output.mkdir(parents=True)
    reference = Image.open(ROOT / "assets/lulu/idle/frame_001.png").convert("RGBA")
    poses, registration = normalize(args.source, 6, reference, anchor="pants")
    # Source pose 2 has an indistinct mouth and is intentionally never used.
    keys = [reference, *[planted(pose) for pose in poses]]
    specs = {
        "touch-relax-enter": ([0, 1, 2], 36),
        "touch-relax-hold": ([2, 2], 24),
        "touch-relax-exit": ([2, 1, 0], 24),
        "touch-nuzzle": ([2, 4, 2, 0], 36),
        "touch-boop": ([0, 5, 6, 0], 36),
    }
    manifest = {"version": 1, "size": [192, 208], "fps": 30, "columns": 8, "clips": {}}
    report = {"source_sha256": hashlib.sha256(args.source.read_bytes()).hexdigest(),
              "registration": registration, "rejected_source_indices": [2], "clips": {}, "errors": []}
    contact = Image.new("RGB", (1536, 232 * len(specs)), "#edf2f4")
    for row, (name, (indices, count)) in enumerate(specs.items()):
        frames = bake_rife([keys[index] for index in indices], count, args.rife.resolve(), args.model.resolve(),
                           (args.work / name).resolve(), align=False, despill=True)
        atlas = Image.new("RGBA", (1536, 208 * ((count + 7) // 8)))
        faces = Image.new("RGB", (1024, 150 * ((count + 7) // 8)), "#edf2f4")
        for index, frame in enumerate(frames):
            box = frame.getchannel("A").getbbox()
            if not box or box[0] < 1 or box[1] < 1 or box[2] > 191 or box[3] > 207:
                report["errors"].append([name, index, box])
            atlas.alpha_composite(frame, (index % 8 * 192, index // 8 * 208))
            face = frame.crop((32, 20, 160, 148))
            faces.paste(face, (index % 8 * 128, index // 8 * 150 + 20), face)
            ImageDraw.Draw(faces).text((index % 8 * 128 + 4, index // 8 * 150 + 3), str(index), fill="black")
        path = args.output / (name + ".webp")
        atlas.save(path, lossless=True, method=6)
        faces.save(args.output / (name + "-faces.png"))
        manifest["clips"][name] = {"file": path.name, "frames": count}
        report["clips"][name] = {"frames": count, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for col in range(8):
            index = round((count - 1) * col / 7)
            contact.paste(frames[index], (col * 192, row * 232 + 24), frames[index])
            ImageDraw.Draw(contact).text((col * 192 + 4, row * 232 + 4), f"{name} {index}", fill="black")
    contact.save(args.output / "contact.png")
    report["ok"] = not report["errors"]
    for name, data in (("manifest", manifest), ("validation", report)):
        (args.output / (name + ".json")).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
