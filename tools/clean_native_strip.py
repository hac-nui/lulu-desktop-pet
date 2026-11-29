"""Remove detached source noise using the pet skill's component extractor."""

import argparse
from pathlib import Path
import sys

from PIL import Image


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--scripts", required=True)
    parser.add_argument("--count", type=int, required=True)
    args = parser.parse_args()
    sys.path.insert(0, args.scripts)
    from extract_strip_frames import component_frame_groups

    source = Image.open(args.source).convert("RGBA")
    groups = component_frame_groups(source, args.count)
    if groups is None or len(groups) != args.count:
        raise ValueError("Cannot resolve the requested complete pose groups")
    output = Image.new("RGBA", source.size)
    src, dst = source.load(), output.load()
    for group in groups:
        for component in group:
            for index in component["pixels"]:
                x, y = index % source.width, index // source.width
                dst[x, y] = src[x, y]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    output.save(args.output)
    print(f"Saved {len(groups)} unchanged source poses: {args.output}")


if __name__ == "__main__":
    main()
