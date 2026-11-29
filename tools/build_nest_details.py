"""Register seated detail clips to the existing nest and prepare generated cushion variants."""

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw
from build_continuous_clips import normalize, bake_rife
from lulu_pet.clip_library import ClipLibrary

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "cushions", "output", "work", "rife", "model"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    library = ClipLibrary(ROOT / "assets/lulu/clips")
    reference = library.frame("nest-loop", 0)
    poses, registration = normalize(args.source, 3, reference)
    specs = {"nest-settle": ([reference, poses[0], poses[1], reference], 90),
             "nest-doze": ([reference, poses[2], reference], 54)}
    manifest = {"version": 1, "size": [192, 208], "fps": 30, "columns": 8, "clips": {}}
    report = {"registration": registration, "clips": {}, "cushions": {}, "errors": []}
    contact = Image.new("RGB", (1536, 464), "#edf2f4")
    for row, (name, (keys, count)) in enumerate(specs.items()):
        frames = bake_rife(keys, count, args.rife.resolve(), args.model.resolve(),
                           (args.work / name).resolve(), align=False, despill=True)
        atlas = Image.new("RGBA", (1536, 208*((count+7)//8)))
        faces = Image.new("RGB", (1024, 170*((count+7)//8)), "#edf2f4")
        for index, frame in enumerate(frames):
            box = frame.getchannel("A").getbbox()
            if not box or min(box[:2]) <= 0 or box[2] >= 192 or box[3] >= 208:
                report["errors"].append([name, index, box])
            atlas.alpha_composite(frame, (index%8*192, index//8*208))
            face = frame.crop((32, 48, 160, 198))
            faces.paste(face, (index%8*128, index//8*170+20), face)
            ImageDraw.Draw(faces).text((index%8*128+3, index//8*170+3), str(index), fill="black")
        path = args.output / (name + ".webp")
        atlas.save(path, lossless=True, method=6)
        faces.save(args.output / (name + "-faces.png"))
        manifest["clips"][name] = {"file": path.name, "frames": count}
        report["clips"][name] = {"frames": count, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for col in range(8):
            index = round((count-1)*col/7)
            contact.paste(frames[index], (col*192, row*232+24), frames[index])
            ImageDraw.Draw(contact).text((col*192+4, row*232+4), f"{name} {index}", fill="black")
    contact.save(args.output / "contact.png")
    source = Image.open(args.cushions).convert("RGBA")
    binary = (np.asarray(source.getchannel("A")) >= 96).astype("uint8")
    total, labels, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
    ids = sorted(range(1, total), key=lambda index: stats[index, 4], reverse=True)[:2]
    if len(ids) != 2 or min(stats[index, 4] for index in ids) < source.width*source.height*0.05:
        raise ValueError("Expected two separate cushion bodies")
    ids.sort(key=lambda index: stats[index, 1])
    for name, component in zip(("blue", "pink"), ids):
        x, y, width, height = [int(value) for value in stats[component, :4]]
        cushion = source.copy()
        cushion.putalpha(Image.fromarray(((labels == component)*255).astype("uint8")))
        cushion = cushion.crop((x, y, x+width, y+height)).resize((160, 24), Image.Resampling.LANCZOS)
        cushion.putalpha(cushion.getchannel("A").point(lambda a: 255 if a >= 96 else 0))
        path = args.output / ("cushion-" + name + ".png")
        cushion.save(path)
        report["cushions"][name] = {"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    report["ok"] = not report["errors"]
    for name, value in (("manifest", manifest), ("validation", report)):
        (args.output / (name + ".json")).write_text(json.dumps(value, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
