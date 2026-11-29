"""Verify actual frozen duplicate-launch recovery in an isolated settings directory."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--settings-source", type=Path)
    parser.add_argument("--backup-name", default="settings.before-v3.2-backup.json",
                        choices=("settings.before-v3.2-backup.json", "settings.before-v3.3-backup.json", "settings.before-v3.4-backup.json",
                                 "settings.before-v3.5-backup.json", "settings.before-v3.6-backup.json", "settings.before-v3.10-backup.json"))
    args = parser.parse_args()
    profile = args.output.parent / (args.output.stem + "-profile")
    profile.mkdir(exist_ok=False)
    previous = None
    if args.settings_source:
        previous = json.loads(args.settings_source.read_text(encoding="utf-8-sig"))
        (profile / "LuluPet").mkdir()
        (profile / "LuluPet/settings.json").write_bytes(args.settings_source.read_bytes())
    environment = os.environ.copy()
    environment["LOCALAPPDATA"] = str(profile.resolve())
    environment.pop("PYTHONPATH", None)
    diagnostic = profile / "runtime.json"
    process = subprocess.Popen([str(args.exe.resolve()), "--diagnostics", str(diagnostic.resolve())],
                               env=environment, cwd=profile, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        data = {}
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and process.poll() is None:
            try:
                data = json.loads(diagnostic.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
            if data.get("ui", {}).get("ready"):
                break
            time.sleep(0.1)
        second = subprocess.run([str(args.exe.resolve())], env=environment, cwd=profile,
                                timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
        request = profile / "LuluPet/run.restore"
        deadline = time.monotonic() + 3
        while request.exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        settings = json.loads((profile / "LuluPet/settings.json").read_text(encoding="utf-8"))
        report = {"boundary": __doc__, "version": data.get("version"),
                  "ready": bool(data.get("ui", {}).get("ready")), "second_exit": second.returncode,
                  "restore_consumed": not request.exists(), "first_alive": process.poll() is None,
                  "single_visit": settings["bond"]["visits"] == (previous.get("bond", {}).get("visits", 0) if previous else 0) + 1}
        if previous is not None:
            fields = ("position", "chase_enabled", "quiet_mode", "work_mode", "break_minutes", "size_percent",
                      "preferred_display", "confine_screen", "allow_throw", "coordinate_space", "nest_position", "nest_enabled")
            report["preferences_preserved"] = all(settings.get(key) == previous[key] for key in fields if key in previous)
            report["bond_preserved"] = all(settings["bond"][key] == previous.get("bond", {}).get(key, 0)
                                           for key in ("pets", "highfives", "games", "dances", "work_sessions"))
            report["frequency"] = settings.get("interaction_frequency")
            backup = profile / "LuluPet" / args.backup_name
            report["backup_matches"] = backup.is_file() and backup.read_bytes() == args.settings_source.read_bytes()
            report["life_reminders_present"] = "life_reminders" in settings and "reminder_state" in settings
            report["behavior_present"] = "behavior" in settings
            report["behavior_preserved"] = all(settings.get("behavior", {}).get(key) == value
                                               for key, value in previous.get("behavior", {}).items())
            report["speech_default_off"] = settings.get("behavior", {}).get("speech_enabled") is False
            report["reminders_preserved"] = all(settings.get("life_reminders", {}).get(key) == value
                                                for key, value in previous.get("life_reminders", {}).items())
        report["ok"] = (report["ready"] and report["first_alive"] and report["second_exit"] == 0
                        and report["restore_consumed"] and report["single_visit"])
        if previous is not None:
            report["ok"] = (report["ok"] and report["preferences_preserved"] and report["bond_preserved"]
                            and report["backup_matches"] and report["reminders_preserved"]
                            and report["behavior_preserved"])
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2))
        return 0 if report["ok"] else 1
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
