"""Bake reviewed Lulu keyframes with the project's existing offline RIFE pipeline."""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw

from build_continuous_clips import bake_rife, normalize


ROOT = Path(__file__).resolve().parents[1]


def review(output):
    from qa_v3 import dark_landmarks
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    sheet = Image.new("RGB", (192 * 8, 240 * len(manifest["clips"])), "#edf2f4")
    flags = []
    for row, (name, spec) in enumerate(manifest["clips"].items()):
        atlas = Image.open(output / spec["file"]).convert("RGBA")
        count = spec["frames"]
        faces = Image.new("RGB", (128 * 8, 150 * ((count + 7) // 8)), "#edf2f4")
        for index in range(count):
            x, y = index % 8 * 192, index // 8 * 208
            frame = atlas.crop((x, y, x + 192, y + 208))
            face = frame.crop((32, 20, 160, 148))
            faces.paste(face, (index % 8 * 128, index // 8 * 150 + 20), face)
            ImageDraw.Draw(faces).text((index % 8 * 128 + 4, index // 8 * 150 + 3), str(index), fill="#26363b")
            if dark_landmarks(frame) > 3:
                flags.append((name, index, frame))
        faces.save(output / (name + "-all-faces.png"))
        for col in range(8):
            index = round((count - 1) * col / 7)
            x, y = index % 8 * 192, index // 8 * 208
            frame = atlas.crop((x, y, x + 192, y + 208))
            sheet.paste(frame, (col * 192, row * 240 + 25), frame)
            ImageDraw.Draw(sheet).text((col * 192 + 4, row * 240 + 4), f"{name} {index}", fill="#26363b")
    sheet.save(output / "dense-contact.png")
    if flags:
        warnings = Image.new("RGB", (192 * 8, 240 * ((len(flags) + 7) // 8)), "#edf2f4")
        for cell, (name, index, frame) in enumerate(flags):
            x, y = cell % 8 * 192, cell // 8 * 240
            warnings.paste(frame, (x, y + 25), frame)
            ImageDraw.Draw(warnings).text((x + 4, y + 4), f"{name} {index}", fill="#26363b")
        warnings.save(output / "face-warnings.png")
    print(json.dumps({"unreviewed_flags": [{"clip": name, "frame": index} for name, index, _ in flags]}))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--chew", type=Path)
    parser.add_argument("--family", choices=("feed", "sleep", "highfive", "balance", "nest"), default="feed")
    parser.add_argument("--cushion", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--rife", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--review-only", action="store_true")
    parser.add_argument("--unaligned-clips", nargs="*", default=[])
    parser.add_argument("--despill", action="store_true")
    args = parser.parse_args()
    if args.review_only:
        review(args.output)
        return 0
    if args.work.exists() or args.output.exists():
        raise FileExistsError("Use fresh output and interpolation directories")
    args.output.mkdir(parents=True)
    reference = Image.open(ROOT / "assets/lulu/idle/frame_001.png").convert("RGBA")
    poses, registration = normalize(args.source, 4 if args.family in {"balance", "nest"} else 6, reference)
    keys = [reference, *poses, reference]
    specs = {
        "feed-open": ([0, 1, 2, 3], 48),
        "feed-eat": ([3, 4, 8, 9, 10, 9, 10, 11], 72),
        "feed-close": ([11, 6, 7], 42),
    }
    if args.family == "nest":
        specs = {"nest-enter": ([0, 1, 2], 24), "nest-loop": ([2, 2], 24),
                 "nest-wake": ([2, 3, 4, 0], 48)}
        if args.cushion:
            cushion = Image.open(args.cushion).convert("RGBA")
            box = cushion.getchannel("A").point(lambda a: 255 if a >= 96 else 0).getbbox()
            cushion.crop(box).resize((160, 24), Image.Resampling.LANCZOS).save(args.output / "cushion.png")
    elif args.family == "balance":
        specs = {"balance": ([0, 1, 2, 3, 4, 0], 90)}
    elif args.family == "sleep":
        specs = {"sleep-enter": ([0, 1, 2], 45), "sleep-loop": ([2, 2], 24),
                 "wake": ([2, 3, 4, 5, 6, 7], 48)}
    elif args.family == "highfive":
        specs = {"highfive-enter": ([0, 1, 2, 3], 24), "highfive-loop": ([3, 3], 24),
                 "highfive-look": ([3, 2, 3], 21), "highfive-close": ([3, 5, 6, 7], 18),
                 "contact": ([3, 4, 5, 6, 7], 33)}
    else:
        if args.chew is None:
            parser.error("--chew is required for feeding")
        chewing, chew_registration = normalize(args.chew, 4, reference)
        keys.extend(chewing)
    manifest = {"version": 1, "fps": 30, "size": [192, 208], "columns": 8, "clips": {}}
    report = {"source": str(args.source.resolve()),
              "source_sha256": hashlib.sha256(args.source.read_bytes()).hexdigest(),
              "family": args.family, "registration": registration,
              "unaligned_clips": args.unaligned_clips,
              "despill": args.despill,
              "clips": {}, "preview_only": True}
    if args.family == "feed":
        report.update(chew_source=str(args.chew.resolve()),
                      chew_sha256=hashlib.sha256(args.chew.read_bytes()).hexdigest(),
                      chew_registration=chew_registration)
    sheet = Image.new("RGB", (192 * 8, 232 * 2), "#edf2f4")
    for index, frame in enumerate(keys):
        sheet.paste(frame, (index % 8 * 192, index // 8 * 232 + 24), frame)
    sheet.save(args.output / "keyframes.png")
    preview = []
    for name, (indices, count) in specs.items():
        frames = bake_rife([keys[i] for i in indices], count, args.rife.resolve(),
                           args.model.resolve(), (args.work / name).resolve(),
                           align=name not in args.unaligned_clips, despill=args.despill)
        atlas = Image.new("RGBA", (1536, 208 * ((count + 7) // 8)))
        bad = []
        for index, frame in enumerate(frames):
            box = frame.getchannel("A").getbbox()
            if not box or box[0] < 1 or box[1] < 1 or box[2] > 191 or box[3] > 207:
                bad.append(index)
            atlas.alpha_composite(frame, (index % 8 * 192, index // 8 * 208))
            canvas = Image.new("RGB", (384, 240), "white")
            canvas.paste(Image.new("RGB", (192, 240), "#151719"), (192, 0))
            canvas.paste(frame, (0, 24), frame)
            canvas.paste(frame, (192, 24), frame)
            ImageDraw.Draw(canvas).text((4, 4), f"{name} {index}", fill="#26363b")
            preview.append(canvas)
        atlas.save(args.output / (name + ".webp"), lossless=True, method=6)
        manifest["clips"][name] = {"file": name + ".webp", "frames": count}
        report["clips"][name] = {"frames": count, "bad_frames": bad}
    preview[0].save(args.output / (args.family + ".gif"), save_all=True, append_images=preview[1:],
                    duration=33, loop=0, optimize=False)
    report["geometry_ok"] = all(not item["bad_frames"] for item in report["clips"].values())
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (args.output / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    review(args.output)
    print(json.dumps(report, indent=2))
    return 0 if report["geometry_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
