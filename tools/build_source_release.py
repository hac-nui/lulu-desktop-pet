"""Archive the matching source and build inputs, with a strict inclusion list."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from build_portable import runtime_files

ROOT = Path(__file__).resolve().parents[1]


def build(output, build_report):
    report = json.loads(build_report.read_text(encoding="utf-8"))
    for name, expected in report["source_sha256"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"EXE and source differ: {name}")
    files = set(runtime_files(ROOT))
    files.update((ROOT / "tools").glob("*.py"))
    files.update((ROOT / "tests").glob("*.py"))
    files.update(p for p in (ROOT / "tests/fixtures").rglob("*") if p.is_file())
    files.update(ROOT / name for name in (
        "requirements-build.txt", "requirements-dev.txt", "requirements-macos.txt",
        "ARTWORK-RIGHTS.md", "LICENSE", "THIRD_PARTY_NOTICES.md", "Mac移植说明.md",
        "tools/Lulu-version.txt", "tools/Lulu.manifest", "docs/source-guide.zh-CN.md",
        "docs/portable-guide.zh-CN.txt", "docs/v312-interaction-clips.zh-CN.md", "docs/lulu-actions.gif",
        "docs/macos-guide.zh-CN.md", "docs/macos-verification.zh-CN.md",
        "docs/macos-build-receipt.json", "docs/macos-verification.json",
        f"docs/release-{report['versions']['Lulu']}.zh-CN.md",
        f"docs/verification-{report['versions']['Lulu']}.zh-CN.md",
        "docs/superpowers/plans/2026-10-19-lulu-ground-interaction.md",
        "docs/superpowers/plans/2026-10-19-lulu-soft-companion-v33.md",
        "docs/superpowers/plans/2026-10-23-lulu-life-reminders-v34.md",
        "docs/superpowers/plans/2026-10-24-lulu-companion-v35-proposal.md"))
    files.update(p for p in (ROOT / "docs/showcase").iterdir() if p.is_file())
    files.update(p for p in (ROOT / "licenses/macos").rglob("*") if p.is_file())
    files.update((ROOT / "docs").glob("release-3.12.0-motion.*.zh-CN.md"))
    files.update((ROOT / "docs").glob("verification-3.12.0-motion.*.zh-CN.md"))
    if report['versions']['Lulu'] in {'3.7.0', '3.9.0', '3.10.0', '3.10.1', '3.10.2', '3.10.3', '3.10.4', '3.10.5', '3.10.6', '3.10.7'}:
        files.add(ROOT/'docs/superpowers/plans/2026-10-24-lulu-work-feel-v37.md')
    art = json.loads((ROOT / "assets/lulu/ground-art-manifest.json").read_text(encoding="utf-8"))
    files.update(ROOT / art[key] for key in ("source", "prompt"))
    for manifest in ("soft-companion-art-manifest.json", "life-reminders-art-manifest.json", "story-art-manifest.json"):
        art = json.loads((ROOT / "assets/lulu" / manifest).read_text(encoding="utf-8"))
        for name, expected in {**art["sources"], **art["reports"]}.items():
            path = ROOT / name
            if not path.resolve().is_relative_to(ROOT) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError(f"Changed or invalid artwork source: {name}")
            files.add(path)
    files.update(p for p in (ROOT/"docs/motion22-art").iterdir() if p.is_file())
    orange_art = ROOT / "docs/motion23-art"
    files.update(orange_art.glob("*.mp4"))
    if (orange_art / "source-map.json").is_file():
        files.add(orange_art / "source-map.json")
    hashes = {}
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
        for path in sorted(files):
            if not path.resolve().is_relative_to(ROOT) or not path.is_file():
                raise ValueError(f"Invalid source path: {path}")
            name = path.relative_to(ROOT).as_posix()
            if any(part in {".venv", ".git", ".codex", "__pycache__"} for part in path.relative_to(ROOT).parts):
                raise ValueError(f"Development state in source list: {name}")
            data = path.read_bytes()
            hashes[name] = hashlib.sha256(data).hexdigest()
            archive.writestr("Lulu-Source/" + name, data)
        metadata = {"version": report["versions"]["Lulu"], "exe_zip_sha256": report["sha256"],
                    "runtime_source_sha256": report["source_sha256"], "files": hashes}
        archive.writestr("Lulu-Source/SOURCE-MANIFEST.json", json.dumps(metadata, indent=2) + "\n")
    with ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise ValueError("Source ZIP checksum failed")
    return {"archive": str(output.resolve()), "files": len(hashes) + 1, "bytes": output.stat().st_size,
            "sha256": hashlib.sha256(output.read_bytes()).hexdigest(), "exe_zip_sha256": report["sha256"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--build-report", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.output.resolve(), args.build_report.resolve()), indent=2))
