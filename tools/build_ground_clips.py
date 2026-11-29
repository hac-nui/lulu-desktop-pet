"""Prepare and bake the two independently authored hand-push directions."""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw
from build_continuous_clips import normalize, bake_rife

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--rife", type=Path)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    reference = Image.open(ROOT / "assets/lulu/idle/frame_001.png").convert("RGBA")
    poses, registration = normalize(args.source, 6, reference)
    sheet = Image.new("RGB", (384 * 3, 460 * 2), "#e6edf0")
    for index, pose in enumerate(poses):
        pose.save(args.output / f"key-{index}.png")
        x, y = index % 3 * 384, index // 3 * 460
        sheet.paste(pose.resize((384, 416)), (x, y + 30), pose.resize((384, 416)))
        draw = ImageDraw.Draw(sheet)
        draw.text((x + 5, y + 5), f"key {index}  ground=187", fill="black")
        draw.line((x, y + 30 + 374, x + 384, y + 30 + 374), fill="red")
        for px in (16, 32, 96, 160, 176):
            draw.text((x + px * 2, y + 425), str(px), fill="black")
    sheet.save(args.output / "keys.png")
    if args.prepare_only:
        return
    if not all((args.work, args.rife, args.model)):
        parser.error("Baking requires --work, --rife and --model")
    if args.work.exists():
        raise FileExistsError(args.work)
    manifest = {"version": 1, "fps": 30, "size": [192, 208], "columns": 8, "clips": {}}
    report = {"source_sha256": hashlib.sha256(args.source.read_bytes()).hexdigest(),
              "registration": registration, "clips": {}, "errors": []}
    contacts = Image.new("RGB", (192 * 8, 232 * 10), "#e6edf0")
    row = 0
    for direction, offset in (("right", 0), ("left", 3)):
        look, reach, push = poses[offset:offset + 3]
        specs = {"look": ([reference, look], 18), "reach": ([look, reach], 24),
                 "push": ([reach, push], 12), "rise": ([push, look, reference], 24),
                 "stow": ([reach, look, reference], 24)}
        for phase, (keys, count) in specs.items():
            name = f"ground-{direction}-{phase}"
            frames = bake_rife(keys, count, args.rife.resolve(), args.model.resolve(),
                               (args.work / name).resolve(), align=False, despill=True)
            atlas = Image.new("RGBA", (1536, 208 * ((count + 7) // 8)))
            for index, frame in enumerate(frames):
                box = frame.getchannel("A").getbbox()
                if not box or box[0] < 1 or box[2] > 191 or box[3] > 207:
                    report["errors"].append([name, index, box])
                atlas.alpha_composite(frame, (index % 8 * 192, index // 8 * 208))
            path = args.output / (name + ".webp")
            atlas.save(path, lossless=True, method=6)
            manifest["clips"][name] = {"file": path.name, "frames": count}
            report["clips"][name] = {"frames": count, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            faces = Image.new("RGB", (128 * 8, 150 * ((count + 7) // 8)), "#e6edf0")
            for index, frame in enumerate(frames):
                face = frame.crop((32, 20, 160, 148))
                faces.paste(face, (index % 8 * 128, index // 8 * 150 + 20), face)
                ImageDraw.Draw(faces).text((index % 8 * 128 + 4, index // 8 * 150 + 3), str(index), fill="black")
            faces.save(args.output / (name + "-faces.png"))
            for col in range(8):
                index = round((count - 1) * col / 7)
                contacts.paste(frames[index], (col * 192, row * 232 + 24), frames[index])
                ImageDraw.Draw(contacts).text((col * 192 + 4, row * 232 + 4), f"{name} {index}", fill="black")
            row += 1
    contacts.save(args.output / "contact.png")
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    report["ok"] = not report["errors"]
    (args.output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
