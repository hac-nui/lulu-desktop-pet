"""Bake a stretch, invitation and cup put-away with canonical join poses."""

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
        raise FileExistsError("Use fresh rest artwork directories")
    args.output.mkdir(parents=True)
    reference = Image.open(ROOT / "assets/lulu/idle/frame_001.png").convert("RGBA")
    poses, registration = normalize(args.source, 4, reference, anchor="pants")
    keys = [reference, *[planted(image) for image in poses]]
    specs = {"rest-stretch": ([0, 1, 2, 0], 90), "rest-look": ([0, 2, 0], 36),
             "rest-cup-enter": ([0, 4, 3], 36), "rest-cup-hold": ([3, 3], 24),
             "rest-cup-close": ([3, 4, 0], 27)}
    manifest = {"version": 1, "size": [192, 208], "fps": 30, "columns": 8, "clips": {}}
    report = {"source_sha256": hashlib.sha256(args.source.read_bytes()).hexdigest(),
              "registration": registration, "clips": {}, "errors": []}
    sheet = Image.new("RGB", (1536, 232 * len(specs)), "#edf2f4")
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
            sheet.paste(frames[index], (col * 192, row * 232 + 24), frames[index])
            ImageDraw.Draw(sheet).text((col * 192 + 4, row * 232 + 4), f"{name} {index}", fill="black")
    sheet.save(args.output / "contact.png")
    report["ok"] = not report["errors"]
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (args.output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
