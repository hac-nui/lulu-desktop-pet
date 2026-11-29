"""Bind the new story atlas to its keyframes, prompt and reviewed build report."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs/lulu-v3.6-20261024"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    report_path = RUN / "cup-candidate/validation.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    clip = ROOT / "assets/lulu/clips/story-cup-steady.webp"
    if not report["ok"] or digest(clip) != report["clip_sha256"]:
        raise ValueError("Story atlas differs from its approved candidate")
    result = {"version": 1, "generation": "built-in ImageGen", "interpolation": "local RIFE v4.6",
              "sources": {path.relative_to(ROOT).as_posix(): digest(path) for path in (RUN / "sources").iterdir() if path.is_file()},
              "reports": {report_path.relative_to(ROOT).as_posix(): digest(report_path)},
              "clips": {"story-cup-steady": {"file": clip.relative_to(ROOT).as_posix(), "frames": 72, "sha256": digest(clip)}},
              "review": "All 72 face frames and the full contact sheet inspected; exact cup anchors verified. Runtime replay is separate."}
    target = ROOT / "assets/lulu/story-art-manifest.json"
    target.write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"manifest": str(target), "sha256": digest(target)}))


if __name__ == "__main__":
    main()
