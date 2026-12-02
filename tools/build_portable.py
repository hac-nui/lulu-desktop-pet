"""Package only Lulu's runtime files and pet art for another Windows computer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def runtime_files(project_root: Path) -> list[Path]:
    required = [
        project_root / "README.md",
        project_root / "Start-Lulu.cmd",
        project_root / "Install-CodexLulu.cmd",
        project_root / "tools" / "Install-CodexLulu.ps1",
        project_root / "assets" / "codex" / "lulu" / "pet.json",
        project_root / "assets" / "codex" / "lulu" / "spritesheet.webp",
        project_root / "assets" / "lulu" / "asset-manifest.json",
        project_root / "assets" / "lulu" / "lively-art-manifest.json",
        project_root / "Setup-Lulu.cmd",
        project_root / "requirements.txt",
        project_root / "assets" / "lulu" / "playful-art-manifest.json",
        project_root / "assets" / "lulu" / "continuous-art-manifest.json",
        project_root / "assets" / "lulu" / "clips" / "manifest.json",
        project_root / "assets" / "lulu" / "behavior.json",
        project_root / "assets" / "lulu" / "continuous-review.json",
        project_root / "assets" / "lulu" / "responsive-art-manifest.json",
        project_root / "assets" / "lulu" / "nest" / "cushion.png",
        project_root / "assets" / "lulu" / "ground-art-manifest.json",
        project_root / "assets" / "lulu" / "soft-companion-art-manifest.json",
        project_root / "assets" / "lulu" / "life-reminders-art-manifest.json",
        project_root / "assets" / "lulu" / "story-art-manifest.json",
        project_root / "assets" / "lulu" / "nest" / "cushion-blue.png",
        project_root / "assets" / "lulu" / "nest" / "cushion-pink.png",
        project_root / "assets" / "lulu" / "nest" / "blanket.png",
        project_root / "tools" / "Show-LuluTask.ps1",
    ]
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(f"Required package file is missing: {path}")
    manifest = json.loads(required[4].read_text(encoding="utf-8"))
    if manifest.get("id") != "lulu" or manifest.get("spritesheetPath") != "spritesheet.webp":
        raise ValueError("Invalid Codex Lulu manifest")
    sprite = required[5].read_bytes()
    if sprite[:4] != b"RIFF" or sprite[8:12] != b"WEBP":
        raise ValueError("The packaged sprite must be WebP")
    asset_manifest = json.loads(required[6].read_text(encoding="utf-8"))
    frames = []
    for state in asset_manifest["states"]:
        state_frames = sorted((project_root / "assets" / "lulu" / state).glob("frame_*.png"))
        if not state_frames:
            raise FileNotFoundError(f"Animation frames are missing: {state}")
        expected = asset_manifest.get("frameCounts", {}).get(state)
        if expected is not None and len(state_frames) != expected:
            raise ValueError(f"{state}: expected {expected} frames, got {len(state_frames)}")
        frames.extend(state_frames)
    return sorted(required + list((project_root / "src").rglob("*.py")) + frames
                  + list((project_root/"assets/lulu/daily-detail").glob("*.png"))
                  + list((project_root/"assets/lulu/clips").glob("*.webp"))
                  + list((project_root/"assets/lulu/clips").glob("*.zip")))


def build_portable(project_root: Path, output: Path) -> int:
    files = runtime_files(project_root)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation preserves an earlier release if the same path is reused.
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, Path("Lulu-Windows") / path.relative_to(project_root))
    with ZipFile(output) as archive:
        bad_file = archive.testzip()
    if bad_file is not None:
        raise ValueError(f"Archive checksum failed: {bad_file}")
    return len(files)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the Lulu Windows portable package.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    count = build_portable(root, args.output)
    print(f"Packaged {count} files: {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
