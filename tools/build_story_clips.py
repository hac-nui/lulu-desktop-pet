"""Build one cup-straightening clip using the existing reviewed RIFE pipeline."""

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
    for key in ("source", "output", "work", "rife", "model"):
        parser.add_argument("--"+key, type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    reference = Image.open(ROOT / "assets/lulu/idle/frame_001.png").convert("RGBA")
    cup = Image.open(ROOT / "assets/lulu/clips/rest-cup-hold.webp").convert("RGBA").crop((0, 0, 192, 208))
    poses, registration = normalize(args.source, 4, reference, anchor="pants")
    frames = bake_rife([cup, *[planted(pose) for pose in poses], cup], 72,
                       args.rife.resolve(), args.model.resolve(), args.work.resolve(), align=False, despill=True)
    atlas = Image.new("RGBA", (1536, 208*9))
    faces = Image.new("RGB", (1024, 150*9), "#edf2f4")
    contact = Image.new("RGB", (1536, 464), "#edf2f4")
    bad = []
    for index, frame in enumerate(frames):
        box = frame.getchannel("A").getbbox()
        if not box or box[0] < 1 or box[1] < 1 or box[2] > 191 or box[3] > 207:
            bad.append(index)
        atlas.alpha_composite(frame, (index%8*192, index//8*208))
        face = frame.crop((32, 20, 160, 148))
        faces.paste(face, (index%8*128, index//8*150+20), face)
        ImageDraw.Draw(faces).text((index%8*128+4, index//8*150+3), str(index), fill="black")
    for i in range(16):
        frame = frames[round(i*71/15)]
        contact.paste(frame, (i%8*192, i//8*232+24), frame)
    path = args.output / "story-cup-steady.webp"
    atlas.save(path, lossless=True, method=6)
    faces.save(args.output / "faces.png")
    contact.save(args.output / "contact.png")
    report = {"source_sha256": hashlib.sha256(args.source.read_bytes()).hexdigest(), "registration": registration,
              "frames": 72, "bad_frames": bad, "clip_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
              "cup_join_exact": frames[0].tobytes() == cup.tobytes() == frames[-1].tobytes()}
    report["ok"] = not bad and report["cup_join_exact"]
    (args.output / "validation.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
