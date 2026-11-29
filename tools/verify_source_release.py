"""Verify source archive hashes, match frozen resources, and run the extracted source."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile


def verify(source, executable, output):
    extraction = output.parent/(output.stem+"-files")
    extraction.mkdir(parents=True, exist_ok=False)
    with ZipFile(source) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate source archive members")
        metadata = json.loads(archive.read("Lulu-Source/SOURCE-MANIFEST.json"))
        expected = {"Lulu-Source/"+name for name in metadata["files"]} | {"Lulu-Source/SOURCE-MANIFEST.json"}
        if set(names) != expected:
            raise ValueError("Source manifest membership differs")
        for name in names:
            target = (extraction/name).resolve()
            if not target.is_relative_to(extraction.resolve()):
                raise ValueError("Unsafe source member")
            if any(part in {".venv", ".git", ".codex", "__pycache__"} for part in Path(name).parts):
                raise ValueError("Development state leaked")
            if Path(name).name in {"settings.json", ".env", "PROJECT_MEMORY.md", "PITFALLS.md"}:
                raise ValueError("Private state leaked")
        for name, expected_hash in metadata["files"].items():
            if hashlib.sha256(archive.read("Lulu-Source/"+name)).hexdigest() != expected_hash:
                raise ValueError(f"Source checksum differs: {name}")
        archive.extractall(extraction)
    root = (extraction/"Lulu-Source").resolve()
    if hashlib.sha256(executable.read_bytes()).hexdigest() != metadata["exe_zip_sha256"]:
        raise ValueError("Source is bound to a different executable ZIP")
    for name, expected_hash in metadata["runtime_source_sha256"].items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest() != expected_hash:
            raise ValueError(f"Frozen source checksum differs: {name}")
    assets_checked = 0
    with ZipFile(executable) as archive:
        for name in archive.namelist():
            prefix = "Lulu/_internal/assets/lulu/"
            if name.startswith(prefix):
                relative = "assets/lulu/"+name[len(prefix):]
                if archive.read(name) != (root/relative).read_bytes():
                    raise ValueError(f"Frozen artwork differs: {relative}")
                assets_checked += 1
    diagnostic = output.with_name(output.stem+"-runtime.json").resolve()
    environment = dict(os.environ, PYTHONPATH=str(root/"src"))
    result = subprocess.run([sys.executable, str(root/"src/main.py"), "--smoke-ms", "1500", "--diagnostics", str(diagnostic)],
                            cwd=root, env=environment, capture_output=True, timeout=60)
    runtime = json.loads(diagnostic.read_text(encoding="utf-8")) if diagnostic.exists() else {}
    clips = json.loads((root/"assets/lulu/clips/manifest.json").read_text(encoding="utf-8"))["clips"]
    report = {"source_zip_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
              "source_files_verified": len(metadata["files"]), "runtime_files_verified": len(metadata["runtime_source_sha256"]),
              "frozen_assets_verified": assets_checked, "exe_zip_sha256": metadata["exe_zip_sha256"],
              "version": runtime.get("version"), "exit_code": result.returncode,
              "ui_ready": runtime.get("ui", {}).get("ready"), "exact_clip_set": set(runtime.get("clips_decoded", [])) == set(clips),
              "stderr": result.stderr.decode("utf-8", errors="replace"),
              "boundary": "Freshly extracted source using this host's existing development Python/dependencies; not a company-device test."}
    report["ok"] = (result.returncode == 0 and report["ui_ready"] and report["exact_clip_set"] and assets_checked > 0
                    and runtime.get("version") == metadata["version"] and runtime.get("physics_ready"))
    output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = verify(args.source.resolve(), args.exe.resolve(), args.output.resolve())
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["ok"] else 1)
