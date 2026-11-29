"""Verify final V3.4 evidence and bind the delivered archives to those checks."""

import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_result(path):
    content = path.read_text(encoding="utf-8", errors="replace")
    matches = re.findall(r"Ran (\d+) tests in ([\d.]+)s", content)
    if not matches or not content.strip().endswith("OK"):
        raise ValueError(f"Incomplete or failing tests: {path}")
    count, seconds = matches[-1]
    if int(count) < 375:
        raise ValueError(f"Final test inventory is incomplete: {path}")
    return {"tests": int(count), "seconds": float(seconds), "sha256": digest(path)}


def assemble(run, executable, source, output):
    reports = {}
    for name in ("verify-executable-bound.json", "verify-source-release.json", "runtime-life.json", "frozen-migration-verified.json",
                 "life-preview-r2/validation.json", "soak-release-30min.json"):
        path = run / name
        report = json.loads(path.read_text(encoding="utf-8"))
        if not report.get("ok"):
            raise ValueError(f"Required evidence did not pass: {name}")
        reports[name] = {"sha256": digest(path), "result": report}
    build = json.loads((run / "exe-release/build-report.json").read_text(encoding="utf-8"))
    if digest(executable) != build["sha256"]:
        raise ValueError("Executable ZIP changed after build")
    if reports["verify-executable-bound.json"]["result"]["archive_sha256"] != build["sha256"]:
        raise ValueError("Executable verification is for a different ZIP")
    expected = {Path(name).as_posix(): value for name, value in build["source_sha256"].items()}
    current = {name: digest(ROOT / name) for name in expected}
    soak = reports["soak-release-30min.json"]["result"]
    if expected != current or expected != soak["source_sha256"]:
        raise ValueError("Runtime source and long-run test do not match the delivered executable")
    if soak.get("status") != "completed" or soak.get("elapsed_seconds", 0) < 1800:
        raise ValueError("Final long-run check did not complete")
    source_report = reports["verify-source-release.json"]["result"]
    if source_report["exe_zip_sha256"] != build["sha256"] or source_report["source_zip_sha256"] != digest(source):
        raise ValueError("Source verification is for a different executable")
    tests = {name: test_result(run / name) for name in ("tests-release-final.log", "tests-source-final.log")}
    report = {
        "version": "3.4.0", "status": "local-checks-passed-with-explicit-gaps",
        "archives": {path.name: {"bytes": path.stat().st_size, "sha256": digest(path)} for path in (executable, source)},
        "runtime_source_files": len(current), "runtime_source_matches_build_and_soak": True,
        "tests": tests, "checks": reports,
        "not_verified": ["Final EXE native click-through (Computer Use stopped by user Escape)",
                         "Physical lock/unlock", "Separate company Windows machine", "Physical multi-monitor hardware"],
        "formal_desktop_entry_updated": False,
        "tibo_reset_confirmed": False,
    }
    with output.open("x", encoding="utf-8") as target:
        json.dump(report, target, ensure_ascii=False, indent=2)
        target.write("\n")
    return {"output": str(output), "sha256": digest(output), "archives": report["archives"], "tests": tests}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("run", "exe", "source", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(assemble(args.run, args.exe, args.source, args.output), indent=2))
