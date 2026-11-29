"""Prepare two-hand poses against the existing reach contact, then bake only after review."""

import argparse
import json
import hashlib
from pathlib import Path

from PIL import Image, ImageDraw
from build_continuous_clips import normalize, bake_rife
from lulu_pet.clip_library import ClipLibrary

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--right", type=Path, required=True)
    parser.add_argument("--left", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--rife", type=Path)
    parser.add_argument("--model", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    library = ClipLibrary(ROOT / "assets/lulu/clips")
    sheet = Image.new("RGB", (960, 896), "#edf2f4")
    metadata = {}
    manifest = {"version": 1, "size": [192, 208], "fps": 30, "columns": 8, "clips": {}}
    report = {"clips": {}, "errors": []}
    for row, side in enumerate(("right", "left")):
        reference = library.frame("ground-" + side + "-reach", 23/30)
        source = args.right if side == "right" else args.left
        poses, registration = normalize(source, 2 if side == "right" else 1, reference)
        pose = poses[0]
        pose.save(args.output / (side + "-key.png"))
        metadata[side] = registration
        for col, frame in enumerate((reference, pose)):
            canvas = Image.new("RGBA", (240, 208))
            canvas.alpha_composite(frame, (24, 0))
            x = 24 + ((180 if side == "right" else 16) if col == 0 else (158 if side == "right" else 53))
            draw = ImageDraw.Draw(canvas)
            draw.ellipse((x-18, 151, x+18, 187), outline="#159060", width=2)
            draw.line((0, 187, 240, 187), fill="#c94b42")
            enlarged = canvas.resize((480, 416), Image.Resampling.NEAREST)
            sheet.paste(enlarged, (col*480, row*448+32), enlarged)
            ImageDraw.Draw(sheet).text((col*480+5, row*448+5), side + (" existing reach" if col == 0 else " proposed steady"), fill="black")
        if args.work:
            if not args.rife or not args.model:
                parser.error("Baking requires --rife and --model")
            name = "ground-" + side + "-steady"
            frames = bake_rife([reference, pose, pose, reference], 48, args.rife.resolve(), args.model.resolve(),
                               (args.work / side).resolve(), align=False, despill=True)
            atlas = Image.new("RGBA", (1536, 1248))
            faces = Image.new("RGB", (1024, 900), "#edf2f4")
            for index, frame in enumerate(frames):
                box = frame.getchannel("A").getbbox()
                if not box or min(box[:2]) <= 0 or box[2] >= 192 or box[3] >= 208:
                    report["errors"].append([name, index, box])
                atlas.alpha_composite(frame, (index%8*192, index//8*208))
                face = frame.crop((32, 20, 160, 148))
                faces.paste(face, (index%8*128, index//8*150+20), face)
                ImageDraw.Draw(faces).text((index%8*128+3, index//8*150+3), str(index), fill="black")
            path = args.output / (name + ".webp")
            atlas.save(path, lossless=True, method=6)
            faces.save(args.output / (name + "-faces.png"))
            manifest["clips"][name] = {"file": path.name, "frames": 48}
            report["clips"][name] = {"frames": 48, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    sheet.save(args.output / "contact-check.png")
    (args.output / "registration.json").write_text(json.dumps(metadata, indent=2)+"\n", encoding="utf-8")
    if args.work:
        report["ok"] = not report["errors"]
        (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf-8")
        (args.output / "validation.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
        if not report["ok"]:
            raise ValueError(report["errors"])


if __name__ == "__main__":
    main()
