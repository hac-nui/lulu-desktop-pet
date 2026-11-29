"""Bind scoped release evidence to exact artifacts and runtime source hashes."""

import argparse
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def assemble(root, run, executable, source, output):
    build = read(run / "exe-release/build-report.json")
    work_feel = build['versions']['Lulu'] == '3.7.0'
    stories = build["versions"]["Lulu"] in {"3.6.0", '3.7.0'}
    native_name = 'native-work-feel-final.json' if work_feel else "native-stories-final.json" if stories else "native-standard-final.json"
    extra = (("idle-baseline-v36.json", "idle-current-v37.json", 'work-replay/validation.json',
              'drag-baseline-v36.json', 'drag-current-v37.json') if work_feel else
             ("idle-baseline-v35.json", "idle-current-v36.json", "story-replay/validation.json") if stories
             else ("idle-baseline-v34.json", "idle-current-v35.json"))
    checks = {}
    for name in ("verify-executable-release.json", "verify-source-release.json", "frozen-migration-release.json",
                 "soak-release-30min.json", native_name, *extra):
        result = read(run / name)
        if result.get("ok") is not True:
            raise ValueError(f"Check not passed: {name}")
        checks[name] = {"sha256": digest(run / name), "result": result}
    exe_hash, source_hash = digest(executable), digest(source)
    if build["sha256"] != exe_hash or checks["verify-executable-release.json"]["result"]["archive_sha256"] != exe_hash:
        raise ValueError("Executable evidence does not match archive")
    extracted = checks["verify-source-release.json"]["result"]
    if extracted["source_zip_sha256"] != source_hash or extracted["exe_zip_sha256"] != exe_hash:
        raise ValueError("Source evidence does not match both archives")
    soak = checks["soak-release-30min.json"]["result"]
    if soak.get("status") != "completed" or soak.get("elapsed_seconds", 0) < 1800:
        raise ValueError("Soak incomplete")
    sources = {name.replace("\\", "/"): value for name, value in build["source_sha256"].items()}
    if soak["source_sha256"] != sources:
        raise ValueError("Soak used different runtime sources")
    for name, expected in sources.items():
        if digest(root / name) != expected:
            raise ValueError(f"Runtime source changed: {name}")
    with ZipFile(executable) as archive:
        native_hash = hashlib.sha256(archive.read("Lulu/Lulu.exe")).hexdigest()
    if checks[native_name]["result"]["executable_sha256"] != native_hash:
        raise ValueError("Native evidence used a different executable")
    if work_feel:
        required = ('speech_visible_text', 'speech_native_click', 'speech_no_focus_steal',
                    'work_entry_exit', 'manual_takeover')
        if any(checks[native_name]['result'].get('passed_cases', {}).get(name) is not True for name in required):
            raise ValueError('Native work/feel acceptance is incomplete')
        kinds = {episode['kind'] for episode in soak['episodes']}
        if not {'work_cycle', 'work_touch', 'meal_carry'} <= kinds:
            raise ValueError('Soak did not exercise the new work/feel workflows')
        if any(response.get('accepted') is not True for response in soak['reminder_responses']):
            raise ValueError('A scripted reminder response was rejected')
        if checks['work-replay/validation.json']['result'].get('source_sha256') != sources:
            raise ValueError('Work replay used a different runtime source')
    log = run / "tests-source-release.log"
    text = log.read_text(encoding="utf-8-sig", errors="replace")
    matches = re.findall(r"Ran (\d+) tests in ([\d.]+)s", text)
    if not matches or not text.rstrip().endswith("OK") or int(matches[-1][0]) < (440 if work_feel else 422 if stories else 375):
        raise ValueError("Final extracted source regression not passed")
    coverage = read(run / "coverage-source-release.json")["totals"]
    if coverage["percent_covered"] < 80:
        raise ValueError("Coverage gate not met")
    report = {
        "version": build["versions"]["Lulu"], "scope": 'Approved work companionship, interaction feel, continuity and speech visibility plan' if work_feel else "V3.5 proposal package 4" if stories else "V3.5 proposal packages 1-3 only",
        "status": "candidate-verified-with-explicit-environment-gaps",
        "archives": {executable.name: {"sha256": exe_hash, "bytes": executable.stat().st_size},
                     source.name: {"sha256": source_hash, "bytes": source.stat().st_size}},
        "runtime_files": len(sources), "runtime_source_matches_build_and_soak": True,
        "tests": {"count": int(matches[-1][0]), "seconds": float(matches[-1][1]), "sha256": digest(log),
                  "boundary": "Full suite from the freshly extracted final source archive"},
        "coverage": {"totals": coverage, "sha256": digest(run / "coverage-source-release.json")},
        "checks": checks,
        "not_implemented": (["Growth rewards", "Agent/AI integration"] if stories else
                            ["New story clips", "Event speech bubbles", "Growth rewards", "Agent/AI integration"]),
        "unverified": ["Transparent floating reminder native input/focus behavior" if work_feel else
                       "Transparent floating reminder and speech bubble native input/focus behavior",
                       "Real lock/unlock", "Company device", "Physical multi-monitor setup"],
        "formal_v34_entry_preserved": True,
    }
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = assemble(Path(__file__).resolve().parents[1], args.run, args.exe, args.source, args.output)
    print(json.dumps({"status": result["status"], "tests": result["tests"], "output": str(args.output)}, indent=2))
