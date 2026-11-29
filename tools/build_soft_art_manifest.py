"""Bind installed V3.3 art to reviewed candidate reports and reproducible sources."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs/lulu-v3.3-20261019"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    clips = {}
    reports = {}
    cushions = {}
    for name in ("dance-candidate", "dance-direction-candidate", "rest-candidate", "touch-candidate", "steady-candidate", "nest-details-candidate"):
        path = RUN / name / "validation.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        if not report.get("ok"):
            raise ValueError(f"Failed candidate: {name}")
        reports[path.relative_to(ROOT).as_posix()] = digest(path)
        for clip, metadata in report["clips"].items():
            clips[clip] = {**metadata, "candidate": name}
        for color, metadata in report.get("cushions", {}).items():
            file = ROOT / "assets/lulu/nest" / metadata["file"]
            if digest(file) != metadata["sha256"]:
                raise ValueError(f"Cushion differs from candidate: {color}")
            cushions[color] = {**metadata, "file": file.relative_to(ROOT).as_posix()}
    installed = json.loads((ROOT / "assets/lulu/clips/manifest.json").read_text(encoding="utf-8-sig"))
    for name, metadata in clips.items():
        entry = installed["clips"][name]
        file = ROOT / "assets/lulu/clips" / entry["file"]
        if metadata["sha256"] != digest(file) or metadata["frames"] != entry["frames"]:
            raise ValueError(f"Installed art differs from candidate: {name}")
        metadata["file"] = file.relative_to(ROOT).as_posix()
    sources = {("runs/lulu-v3.3-20261019/sources/" + name): digest(RUN / "sources" / name)
               for name in ("dance-feet.png", "dance-upper.png", "dance-left.png", "dance-generation-notes.md",
                            "rest-keyframes.png", "rest-generation-notes.md",
                            "touch-keyframes.png", "touch-generation-notes.md",
                            "orange-steady-keyframes.png", "orange-steady-left.png", "orange-steady-generation-notes.md",
                            "nest-details.png", "nest-details-generation-notes.md", "cushion-colors.png", "cushion-generation-notes.md")}
    result = {"version": 1, "generation": "built-in ImageGen", "interpolation": "local RIFE v4.6",
              "sources": sources, "reports": reports, "clips": clips, "cushions": cushions,
              "review_boundary": "Candidate images and production-clock replays checked; native release QA pending."}
    target = ROOT / "assets/lulu/soft-companion-art-manifest.json"
    target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return {"clips": len(clips), "sources": len(sources), "sha256": digest(target)}


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
