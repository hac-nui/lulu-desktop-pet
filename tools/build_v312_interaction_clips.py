"""Build candidate sprite atlases from the approved local sources."""

import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

import cv2
import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
CLIPS = ROOT / "assets" / "lulu" / "clips"
MANIFEST = CLIPS / "manifest.json"
TILE = (192, 208)
COLUMNS = 8


def cells(path, count):
    with Image.open(path) as saved:
        atlas = saved.convert("RGBA")
    expected = (TILE[0] * COLUMNS, TILE[1] * ((count + COLUMNS - 1) // COLUMNS))
    if atlas.size != expected:
        raise ValueError(f"Unexpected atlas geometry for {path}")
    result = []
    for i in range(count):
        x, y = i % COLUMNS * TILE[0], i // COLUMNS * TILE[1]
        result.append(atlas.crop((x, y, x + TILE[0], y + TILE[1])))
    return result


def bake(name, frames, manifest):
    output = CLIPS / f"{name}.webp"
    size = (TILE[0] * COLUMNS, TILE[1] * ((len(frames) + COLUMNS - 1) // COLUMNS))
    atlas = Image.new("RGBA", size)
    for i, frame in enumerate(frames):
        if frame.size != TILE or frame.mode != "RGBA" or not frame.getchannel("A").getbbox():
            raise ValueError(f"Invalid {name} frame {i}")
        atlas.paste(frame, (i % COLUMNS * TILE[0], i // COLUMNS * TILE[1]))
    atlas.save(output, lossless=True, exact=True, method=5)
    if any(f.tobytes() != b.tobytes() for f, b in zip(frames, cells(output, len(frames)))):
        raise ValueError(f"Atlas altered visible data: {name}")
    manifest["clips"][name] = {"file": output.name, "frames": len(frames)}


def select_baked(name, baked_name, manifest):
    current = manifest["clips"][name]
    baked = manifest["clips"].pop(baked_name)
    if current["frames"] != baked["frames"]:
        raise ValueError(f"{name} must retain its published duration")
    baked["fallback_file"] = current.get("fallback_file", current["file"])
    manifest["clips"][name] = baked


def decode(path):
    data = subprocess.check_output([
        "ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-map", "0:v:0",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
    ])
    return np.frombuffer(data, dtype=np.uint8).reshape(-1, 496, 864, 3)


def warm_region(image):
    rgb = image.astype(np.int16)
    return (rgb[:, :, 0] - rgb[:, :, 2] > 96) & (rgb[:, :, 1] - rgb[:, :, 2] > 28)


def measure_land(frames, native):
    # The first contact and both endpoints are the frozen transparent poses.
    # Only the recovery's timing is taken from the real shot after contact.
    top = []
    for image in frames[40:77]:
        y, _ = np.nonzero(warm_region(image[:300, 265:612]))
        top.append(float(np.quantile(y, .003)))
    change = np.maximum.accumulate(top[0] - np.array(top))
    if change[-1] < 6:
        raise ValueError("The landing recovery is no longer measurable")
    lane = change / change[-1]
    samples = np.interp(np.linspace(0, len(lane) - 1, 11), np.arange(len(lane)), lane)
    picks = [*range(7), *(7 + np.rint(10 * samples).astype(int))]
    return [native[i] for i in picks], picks


def mouth_ink(frame, box):
    x, y, right, bottom = box
    pixels = np.asarray(frame)[y:bottom, x:right, :3]
    weight = np.clip((112 - pixels[:, :, 1].astype(np.float32)) / 81, 0, 1)
    footprint = (weight > .32).astype(np.uint8)
    n, labels, stats, points = cv2.connectedComponentsWithStats(footprint, connectivity=8)
    if n < 2:
        raise ValueError("No small smile in the approved keyed source")
    i = 1 + int(np.argmax(stats[1:, 4]))
    a, b, w, h = stats[i, :4]
    edge = cv2.dilate((labels == i).astype(np.uint8), np.ones((3, 3), np.uint8))
    weight *= edge
    return weight[max(0, b-2):b+h+2, max(0, a-2):a+w+2], (x + points[i, 0], y + points[i, 1])


def use_sampled_smile(native, donor):
    ink, _ = mouth_ink(donor, (81, 86, 112, 111))
    target_mask, (x, y) = mouth_ink(native, (85, 87, 106, 105))
    arr = np.asarray(native).copy()
    rgb = arr[:, :, :3].copy()
    mask = np.zeros((208, 192), dtype=np.uint8)
    old_height, old_width = target_mask.shape
    old_left, old_top = round(x - old_width / 2), round(y - old_height / 2)
    mask[old_top:old_top+old_height, old_left:old_left+old_width] = 1
    rgb = cv2.inpaint(rgb, mask, 2, cv2.INPAINT_TELEA)
    width = min(15, max(9, target_mask.shape[1]))
    height = max(4, round(ink.shape[0] * width / ink.shape[1]))
    ink = cv2.resize(ink, (width, height), interpolation=cv2.INTER_AREA)
    left, top = round(x - width / 2), round(y - height / 2)
    paint = rgb[top:top+height, left:left+width].astype(np.float32)
    rgb[top:top+height, left:left+width] = np.rint(
        paint * (1 - ink[:, :, None]) + np.array((58, 31, 12)) * ink[:, :, None]
    ).astype(np.uint8)
    arr[:, :, :3] = rgb
    return Image.fromarray(arr)


def bake_close(native, donor):
    frames = native.copy()
    # Preserve the bag face and the outgoing feed-eat / incoming idle seams.
    # Use real late smile shapes after the hand has passed the bag.
    for dest, source in enumerate(range(37, 64, 2), start=9):
        frames[dest] = use_sampled_smile(native[dest], donor[source])
    return frames


def sample_nuzzle(path):
    raw = decode(path)
    sampled = []
    for frame in raw:
        mask = warm_region(frame[:227, 250:645])
        rows, _ = np.nonzero(mask)
        top = int(np.quantile(rows, .001))
        _, cap = np.nonzero(mask[top:top+25])
        sampled.append(cap.mean())
    if len(sampled) != 45 or not np.all(np.isfinite(sampled)):
        raise ValueError("Expected 45 readable frames in the approved 1.5s sample")
    stride = np.array(sampled) - np.linspace(sampled[0], sampled[-1], len(sampled))
    stride = np.maximum(0, stride)
    stride[1:-1] = (stride[:-2] + 2 * stride[1:-1] + stride[2:]) / 4
    if stride.max() < 5:
        raise ValueError("Expected a visible rightward head movement")
    peak = int(stride.argmax())
    stride[:peak] = np.maximum.accumulate(stride[:peak])
    stride[peak:] = np.minimum.accumulate(stride[peak:])
    return np.round(stride / stride.max(), 4)


def write_touch_track(sampled):
    data = (
        '"""Rightward silhouette sampled from the approved 1.5-second nuzzle preview."""\n\n'
        "RIGHT_NUZZLE = (\n"
    )
    for begin in range(0, len(sampled), 9):
        data += "    " + ", ".join(f"{value:.4f}" for value in sampled[begin:begin+9]) + ",\n"
    data += ")\n"
    (ROOT / "src" / "lulu_pet" / "touch_nuzzle_track.py").write_text(data, encoding="utf-8")


def main(workspace):
    cv2.setNumThreads(1)
    batch = workspace / "runs" / "lulu-action-batch-20261127"
    generated = batch / "jobs"
    prior = workspace / "runs" / "lulu-seedance-nuzzle-20261126"
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    def native(name):
        spec = manifest["clips"][name]
        return cells(CLIPS / spec.get("fallback_file", spec["file"]), spec["frames"])

    sample = prior / "nuzzle-1p5s.mp4"
    write_touch_track(sample_nuzzle(sample))
    raw_land = generated / "01-land-steady" / "raw.mp4"
    landing, landing_map = measure_land(decode(raw_land), native("land"))
    bake("land-settle", landing, manifest)
    select_baked("land", "land-settle", manifest)
    sample_close = batch / "desktop-check" / "02-pouch-smile.webp"
    bake("feed-close-smile", bake_close(native("feed-close"), cells(sample_close, 71)), manifest)
    select_baked("feed-close", "feed-close-smile", manifest)
    local = runpy.run_path(str(generated / "05-brush-shake" / "build_desktop_repair.py"))
    _, brush_exit = local["render"]()
    manifest["clips"]["brush"] = dict(manifest["clips"]["pet-loop"])
    bake("brush-exit", brush_exit, manifest)
    sample_look = batch / "desktop-check" / "06-look-distance.webp"
    look = cells(sample_look, 48)
    bake("look-far", [look[min(47, round(i * 24 / 30))] for i in range(60)], manifest)

    raw_drink = generated / "08-drink-sip" / "raw.mp4"
    if len(decode(raw_drink)) < 94:
        raise ValueError("The reference sip video is incomplete")
    # Source reference: cup starts rising by 18, mouth contact 32–55, stable chest by 86.
    # Adopt that rhythm with the frozen cup/hand geometry to match both native seams.
    sip = native("drink-sip")
    pace = np.rint(np.interp(np.linspace(0, 93, len(sip)), (0, 18, 32, 55, 86, 93),
                             (0, 8, 25, 38, 73, len(sip)-1))).astype(int)
    bake("drink-sip-sampled", [sip[i] for i in pace], manifest)
    select_baked("drink-sip", "drink-sip-sampled", manifest)

    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "landing_native_indices": list(map(int, landing_map)),
        "assets": {str(file.relative_to(workspace)): hashlib.sha256(file.read_bytes()).hexdigest()
                   for file in (sample, raw_land, sample_close, sample_look, raw_drink)},
    }, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True,
                        help="Workspace that contains the authenticated local source clips")
    main(parser.parse_args().workspace.resolve())
