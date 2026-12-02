"""Bake the orange game's measured Seedance exposures into source atlas and paged assets."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np
from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parents[1] / 'assets/lulu'
CLIPS = ASSETS / 'clips'
SIZE = 384, 416
FLOOR = 374
CROP_LEFT = 210
RESAMPLE = Image.Resampling.LANCZOS


# Source-frame indices measured against the uninterrupted full-body shots.
# The left roll take turns the other way at frame 74. End its push before
# that cut and reverse the matching earlier descent to return to standing.
TRACKS = {
    'roll-left': {
        'look': (12, [(0, 0), (11, 14)]),
        'reach': (16, [(0, 14), (11, 32), (15, 44)]),
        'push': (10, [(0, 44), (9, 53)]),
        'rise': (20, [(0, 53), (1, 52), (2, 28), (19, 18)]),
    },
    'roll-right': {
        'look': (12, [(0, 0), (11, 23)]),
        'reach': (16, [(0, 23), (11, 42), (15, 54)]),
        'push': (10, [(0, 54), (9, 65)]),
        'rise': (20, [(0, 65), (12, 85), (19, 98)]),
    },
    'pass-left': {
        'look': (27, [(0, 0), (26, 14)]),
        'reach': (22, [(0, 14), (21, 24)]),
        'push': (18, [(0, 24), (17, 31)]),
        'rise': (27, [(0, 31), (26, 49)]),
        'wait': (54, [(0, 49), (26, 62), (53, 49)]),
        'receive': (34, [(0, 49), (7, 63), (33, 82)]),
        'catch': (6, [(0, 82), (5, 85)]),
        'steady': (48, [(0, 85), (16, 77), (25, 78), (47, 85)]),
        'ack': (40, [(0, 85), (13, 98), (23, 111), (24, 49), (30, 40), (39, 24)]),
        'stow': (17, [(0, 85), (16, 101)]),
        'retire': (17, [(0, 49), (16, 63)]),
    },
    'pass-right': {
        'look': (27, [(0, 0), (26, 12)]),
        'reach': (22, [(0, 12), (21, 19)]),
        'push': (18, [(0, 19), (10, 26), (17, 30)]),
        'rise': (27, [(0, 30), (26, 45)]),
        'wait': (54, [(0, 45), (26, 60), (53, 45)]),
        'receive': (34, [(0, 45), (7, 65), (33, 79)]),
        'catch': (6, [(0, 79), (5, 83)]),
        'steady': (48, [(0, 83), (16, 77), (25, 76), (47, 83)]),
        'ack': (40, [(0, 83), (13, 97), (23, 112), (24, 46), (31, 31), (39, 19)]),
        'stow': (17, [(0, 83), (16, 101)]),
        'retire': (17, [(0, 45), (16, 59)]),
    },
}

# Preserve the original paw above the source prop. Only the footprint of
# the baked fruit needs removing where the two silhouettes briefly touch.
FRUIT = {
    'roll-left': [([(26, 433), (32, 432), (44, 433), (50, 429), (55, 407)], 638, 23, 22)],
    'roll-right': [([(34, 847), (45, 847), (55, 846), (58, 850), (62, 870), (66, 902)], 628, 28, 23)],
    'pass-left': [([(23, 440), (32, 439)], 661, 17, 6), ([(79, 438), (85, 438)], 661, 17, 6)],
    'pass-right': [([(14, 846), (23, 850), (24, 865), (26, 905), (29, 968)], 627, 28, 23),
                   ([(76, 872), (79, 851), (82, 848), (86, 846)], 627, 28, 23)],
}


def remove_fruit(raw, background, source, index):
    columns = np.arange(raw.shape[1]) + CROP_LEFT
    rows = np.arange(raw.shape[0])
    for keys, y, width, height in FRUIT[source]:
        if keys[0][0] <= index <= keys[-1][0]:
            x = np.interp(index, *zip(*keys))
            footprint = ((columns[None, :] - x) / width) ** 2 + ((rows[:, None] - y) / height) ** 2 <= 1
            red, green, blue = raw.transpose(2, 0, 1)
            leaf_area = ((columns[None, :] - x) / (width + 4)) ** 2 + ((rows[:, None] - y + height) / 15) ** 2 <= 1
            leaf = leaf_area & (green > red) & (green > blue + 17)
            raw[footprint | leaf] = background


def foreground(bgr, source, index):
    """Unmix the slate background and keep the actor's component."""
    raw = cv2.cvtColor(bgr[:, CROP_LEFT:1070], cv2.COLOR_BGR2RGB).astype(np.float32)
    background = np.median(raw[:60, :150], axis=(0, 1))
    remove_fruit(raw, background, source, index)
    contrast = raw[:, :, 0] - raw[:, :, 2] - (background[0] - background[2])
    core = np.uint8(contrast > 50)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(core)
    mask = np.uint8(labels == 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    # The film's small ground prop is independent of the live fruit. If it
    # touches a paw, the narrow neck between its silhouette and hand breaks
    # under the same close-range opening used to clean the compression rim.
    opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    _, labels, stats, _ = cv2.connectedComponentsWithStats(opened)
    major = np.uint8(labels == 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    mask &= cv2.dilate(major, np.ones((7, 7), np.uint8))
    # Preserve the eye highlights, thin strap, and outline holes inside the
    # largest foreground silhouette. The outer matte respects the actual rim.
    _, labels, stats, _ = cv2.connectedComponentsWithStats(1 - mask)
    for index, (x, y, width, height, area) in enumerate(stats[1:], 1):
        if area < 1100 and x > 0 and y > 0 and x + width < mask.shape[1] and y + height < mask.shape[0]:
            mask[labels == index] = 1
    delta = np.abs(raw - background).max(axis=2)
    inner = cv2.erode(mask, np.ones((3, 3), np.uint8))
    outer = cv2.dilate(mask, np.ones((5, 5), np.uint8))
    alpha = np.maximum(inner, (outer - inner) * np.clip((delta - 13) / 52, 0, 1))
    premultiplied = np.clip(raw - (1 - alpha[:, :, None]) * background, 0, alpha[:, :, None] * 255)
    return np.uint8(np.rint(np.dstack((premultiplied, alpha * 255))))


def bounds(alpha):
    rows, columns = np.where(alpha >= 96)
    return int(columns.min()), int(rows.min()), int(columns.max()) + 1, int(rows.max()) + 1


def take(path, reference):
    movie = cv2.VideoCapture(str(path))
    if not movie.isOpened() or movie.get(cv2.CAP_PROP_FPS) != 24:
        raise ValueError(f'Expected a 24 fps source clip: {path.name}')
    ref_x0, ref_y0, ref_x1, ref_y1 = bounds(np.asarray(reference.getchannel('A')))
    grid_y, grid_x = np.indices((SIZE[1], SIZE[0]), dtype=np.float32)
    exposures = []
    try:
        while True:
            ok, raw = movie.read()
            if not ok:
                break
            pixels = foreground(raw, path.stem, len(exposures))
            x0, y0, x1, y1 = bounds(pixels[:, :, 3])
            if not exposures:
                scale = (y1 - y0) / (ref_y1 - ref_y0)
                origin = (x0 + x1 - (ref_x0 + ref_x1) * scale) / 2
            # Only register the complete exposure. No facial flow or local
            # warping is applied to the performance.
            image = cv2.remap(pixels, grid_x * scale + origin, grid_y * scale + y1 - FLOOR * scale,
                              cv2.INTER_AREA)
            _, _, _, bottom = bounds(image[:, :, 3])
            sprite = Image.frombytes('RGBa', SIZE, image.tobytes()).convert('RGBA')
            frame = Image.new('RGBA', SIZE)
            frame.paste(sprite, (0, FLOOR - bottom))
            exposures.append(frame)
    finally:
        movie.release()
    if len(exposures) not in {120, 121, 122}:
        raise ValueError(f'Incomplete source clip: {path.name}: {len(exposures)} frames')
    return exposures


def exposure_indices(count, keys):
    """Retime full exposures to runtime phases, keeping the actual shot poses."""
    frames, exposures = zip(*keys)
    return [int(index) for index in np.rint(np.interp(range(count), frames, exposures))]


def write_atlas(name, frames):
    spec = {'frames': len(frames)}
    for scale, size, suffix in ((1, (192, 208), ''), (2, SIZE, '-2x')):
        basename = f'{name}-motion23{suffix}'
        atlas = Image.new('RGBA', (size[0] * 8, size[1] * ((len(frames) + 7) // 8)))
        pages = CLIPS / (basename + '-pages.zip')
        with ZipFile(pages, 'w') as archive:
            for index, frame in enumerate(frames):
                if scale == 1:
                    frame = frame.resize(size, RESAMPLE)
                atlas.paste(frame, (index % 8 * size[0], index // 8 * size[1]))
                page = BytesIO()
                frame.save(page, format='WebP', lossless=True, exact=True, method=2)
                archive.writestr(f'{index}.webp', page.getvalue())
        file = basename + '.webp'
        atlas.save(CLIPS / file, lossless=True, exact=True, method=2)
        prefix = 'detail_' if scale == 2 else ''
        spec[prefix + 'file'] = file
        spec[prefix + 'pages'] = pages.name
    return spec


def contact_sheet(path, film, names):
    tile = 192, 226
    columns = 8
    sheet = Image.new('RGB', (tile[0] * columns, tile[1] * ((len(film) + columns - 1) // columns)), '#536b80')
    draw = ImageDraw.Draw(sheet)
    for row, (frame, name) in enumerate(zip(film, names)):
        x, y = row % columns * tile[0], row // columns * tile[1]
        frame = frame.resize((192, 208), RESAMPLE)
        sheet.paste(frame, (x, y), frame)
        draw.text((x + 4, y + 209), name, fill='white')
    sheet.save(path, quality=96)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('media', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--only', nargs='+', choices=TRACKS)
    parser.add_argument('--only-phases', nargs='+')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    reference = Image.open(ASSETS / 'daily-detail/idle-frame_001.png').convert('RGBA')
    manifest_path = CLIPS / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    map_path = args.output / 'source-map.json'
    source_map = json.loads(map_path.read_text(encoding='utf-8')) if args.only else {}
    for source, phases in TRACKS.items():
        if args.only and source not in args.only:
            continue
        path = args.media / f'{source}.mp4'
        film = take(path, reference)
        provenance = {'sha256': sha256(path.read_bytes()).hexdigest(), 'source_fps': 24, 'clips': {}}
        source_map[path.name] = provenance
        images = []
        labels = []
        for phase, (count, keys) in phases.items():
            name = f'ground-{source}-{phase}'
            indices = exposure_indices(count, keys)
            frames = [film[index] for index in indices]
            provenance['clips'][name] = indices
            images.extend(frames)
            labels.extend(f'{phase} {number:02d} / #{index:03d}' for number, index in enumerate(indices))
            if args.write and (not args.only_phases or phase in args.only_phases):
                manifest['clips'][name] = write_atlas(name, frames)
        contact_sheet(args.output / f'{source}-all-cells.jpg', images, labels)
    map_path.write_text(json.dumps(source_map, indent=2) + '\n', encoding='utf-8')
    if args.write:
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    cv2.setNumThreads(2)
    main()
