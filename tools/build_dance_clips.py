"""Register independent dance poses, preserving planted feet and an authored hop."""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw
from build_continuous_clips import normalize, bake_rife

ROOT = Path(__file__).resolve().parents[1]


def planted(image):
    box = image.getchannel("A").getbbox()
    result = Image.new("RGBA", image.size)
    result.alpha_composite(image, (0, 187 - box[3]))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--work", type=Path)
    parser.add_argument("--rife", type=Path)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--only", nargs="+")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    reference = Image.open(ROOT / "assets/lulu/idle/frame_001.png").convert("RGBA")
    feet, feet_meta = normalize(args.sources / "dance-feet.png", 6, reference, max_lift=12, anchor="pants")
    upper, upper_meta = normalize(args.sources / "dance-upper.png", 4, reference, anchor="pants")
    left, left_meta = normalize(args.sources / "dance-left.png", 1, reference, anchor="pants")
    feet = [planted(image) if index != 4 else image for index, image in enumerate(feet)]
    feet[0] = Image.open(ROOT / "assets/lulu/gaze/frame_005.png").convert("RGBA")
    upper = [planted(image) for image in upper]
    upper[0] = planted(left[0])
    keys = [reference, *feet, *upper]
    sheet = Image.new("RGB", (384 * 4, 440 * 3), "#edf2f4")
    for index, image in enumerate(keys):
        image.save(args.output / f"key-{index:02d}.png")
        x, y = index % 4 * 384, index // 4 * 440
        enlarged = image.resize((384, 416), Image.Resampling.NEAREST)
        sheet.paste(enlarged, (x, y + 24), enlarged)
        ImageDraw.Draw(sheet).text((x + 4, y + 4), f"key {index}", fill="black")
        ImageDraw.Draw(sheet).line((x, y + 398, x + 384, y + 398), fill="red")
    sheet.save(args.output / "keys.png")
    report = {"registration": {"feet": feet_meta, "upper": upper_meta, "left": left_meta},
              "sources": {name: hashlib.sha256((args.sources / name).read_bytes()).hexdigest()
                          for name in ("dance-feet.png", "dance-upper.png", "dance-left.png")},
              "hop_clearance": 187 - feet[4].getchannel("A").getbbox()[3], "errors": [], "clips": {}}
    if report["hop_clearance"] < 4:
        raise ValueError("Hop has no visible airborne clearance")
    if args.prepare_only:
        (args.output / "registration.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return
    if not all((args.work, args.rife, args.model)):
        parser.error("Baking requires work, rife and model")
    if args.work.exists():
        raise FileExistsError(args.work)
    specs = {
        "dance-ready": ([0, 1, 2, 3, 0], 24), "dance-step-left": ([0, 2, 0], 18),
        "dance-step-right": ([0, 3, 0], 18), "dance-sway-left": ([0, 7, 0], 24),
        "dance-sway-right": ([0, 8, 0], 24), "dance-hop": ([0, 4, 5, 6, 0], 42),
        "dance-cheer": ([0, 9, 0], 24), "dance-cheer-short": ([0, 9, 0], 18),
        "dance-outro": ([0, 10, 0], 24),
        "dance-sway-left-short": ([0, 7, 0], 18),
        "dance-sway-right-short": ([0, 8, 0], 18),
    }
    if args.only:
        if any(name not in specs for name in args.only):
            parser.error("Unknown selected dance clip")
        specs = {name: spec for name, spec in specs.items() if name in args.only}
    manifest = {"version": 1, "fps": 30, "size": [192, 208], "columns": 8, "clips": {}}
    contact = Image.new("RGB", (1536, 232 * len(specs)), "#edf2f4")
    for row, (name, (indices, count)) in enumerate(specs.items()):
        frames = bake_rife([keys[index] for index in indices], count, args.rife.resolve(), args.model.resolve(),
                           (args.work / name).resolve(), align=False, despill=True)
        atlas = Image.new("RGBA", (1536, 208 * ((count + 7) // 8)))
        faces = Image.new("RGB", (128 * 8, 150 * ((count + 7) // 8)), "#edf2f4")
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
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (args.output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
