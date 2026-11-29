from __future__ import annotations

from pathlib import Path


IMAGE_EXTENSIONS = {".png", ".webp", ".gif"}


class MissingFramesError(RuntimeError):
    pass


def list_state_frames(asset_root: Path, state: str) -> list[Path]:
    state_dir = asset_root / state
    if not state_dir.exists():
        return []
    return sorted(
        path
        for path in state_dir.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )


def validate_required_states(asset_root: Path, states: list[str]) -> dict[str, list[Path]]:
    frames_by_state: dict[str, list[Path]] = {}
    missing: list[str] = []

    for state in states:
        frames = list_state_frames(asset_root, state)
        if not frames:
            missing.append(state)
        frames_by_state[state] = frames

    if missing:
        names = ", ".join(missing)
        raise MissingFramesError(f"Missing animation frames for: {names}")

    return frames_by_state
