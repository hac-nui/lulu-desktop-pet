"""Bind V3.4 drink artwork to reviewed keyframes and candidate hashes."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs/lulu-v3.4-20261023"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    candidate = RUN / "drink-candidate/validation.json"
    report = json.loads(candidate.read_text(encoding="utf-8"))
    installed = json.loads((ROOT / "assets/lulu/clips/manifest.json").read_text(encoding="utf-8"))
    if not report["ok"]:
        raise ValueError("Failed drink candidate")
    clips = {}
    for name, metadata in report["clips"].items():
        file = ROOT / "assets/lulu/clips" / installed["clips"][name]["file"]
        if digest(file) != metadata["sha256"] or installed["clips"][name]["frames"] != metadata["frames"]:
            raise ValueError(f"Installed drink clip differs: {name}")
        clips[name] = {**metadata, "file": file.relative_to(ROOT).as_posix()}
    result = {"version": 1, "generation": "built-in ImageGen", "interpolation": "local RIFE v4.6",
              "sources": {p.relative_to(ROOT).as_posix(): digest(p) for p in (RUN / "sources").iterdir() if p.is_file()},
              "reports": {candidate.relative_to(ROOT).as_posix(): digest(candidate)}, "clips": clips,
              "review": "132 face frames and both full-body contact rows reviewed; exact cup joins checked. Runtime replay separately required."}
    target = ROOT / "assets/lulu/life-reminders-art-manifest.json"
    target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return {"clips": len(clips), "sha256": digest(target)}


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
