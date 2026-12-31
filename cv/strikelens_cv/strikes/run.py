"""Training windows and evaluation: files in, files out."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from strikelens_cv import __version__
from strikelens_cv.paths import data_dir, fight_slug, processed_dir
from strikelens_cv.strikes.config import WindowsConfig
from strikelens_cv.strikes.evaluate import evaluate
from strikelens_cv.strikes.infer import in_segment, round_at
from strikelens_cv.strikes.windows import (
    OPPONENT_FORMAT,
    OPPONENT_POINTS,
    WINDOW_VERSION,
    Corner,
    Window,
    fight_windows,
    split_for,
    summary,
)

TAGS_HELP = (
    "save the fight's tags from the API first: curl -s "
    "http://localhost:8000/fights/<fight-id>/tags > data/processed/<fight>/tags.json"
)


@dataclass(frozen=True)
class WindowsResult:
    out_dir: Path
    manifest: dict[str, Any]


def _read(path: Path, hint: str) -> Any:
    if not path.is_file():
        raise FileNotFoundError(f"{path} not found; {hint}")
    return json.loads(path.read_text())


def windows_dir(name: str) -> Path:
    return data_dir() / "labels" / "windows" / fight_slug(name)


def build_windows(name: str, fights: list[str], config: WindowsConfig) -> WindowsResult:
    """Cut windows for every fight and write windows.jsonl and manifest.json to
    data/labels/windows/<name>/ (gitignored). All fights must share a keypoint format."""
    if not fights:
        raise ValueError("give at least one fight")
    loaded: list[tuple[str, dict[Corner, list[dict[str, Any]]], list[dict[str, Any]]]] = []
    formats: set[str] = set()
    landmarks: list[str] = []
    splits: dict[str, str] = {}
    for fight in fights:
        out_dir = processed_dir(fight)
        frames: dict[Corner, list[dict[str, Any]]] = {}
        for corner in ("red", "blue"):
            data = _read(out_dir / "keypoints" / f"{corner}.json", "run strikelens-cv pose first")
            formats.add(data["format"])
            landmarks = data["landmarks"]
            frames[corner] = sorted(data["frames"], key=lambda f: f["timestamp_ms"])
        tags = _read(out_dir / "tags.json", TAGS_HELP)
        if isinstance(tags, dict):
            tags = tags.get("tags", [])
        loaded.append((fight_slug(fight), frames, tags))
    if len(formats) > 1:
        raise ValueError(f"fights use different keypoint formats: {', '.join(sorted(formats))}")
    if formats != {OPPONENT_FORMAT}:
        raise ValueError(f"windows need {OPPONENT_FORMAT} keypoints, not {formats.pop()}")

    windows: list[Window] = []
    for slug, frames, tags in loaded:
        split = split_for(slug, config.validation_share)
        splits[slug] = split
        windows += fight_windows(slug, split, frames, tags, config)

    out = windows_dir(name)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "windows.jsonl").open("w") as handle:
        for window in windows:
            handle.write(json.dumps(window) + "\n")
    manifest = {
        "strikelens_cv": __version__,
        "window_version": WINDOW_VERSION,
        "format": formats.pop(),
        "landmarks": landmarks,
        "sample_fields": ["x", "y", "z", "visibility"],
        "normalised": "x, y, z relative to the fighter box: centre 0, box height 1",
        "opponent_landmarks": [landmarks[i] for i in OPPONENT_POINTS],
        "opponent": "box [centre x, centre y, width, height], keypoints, and reach, all in "
        "the striker's coordinates; reach is the shortest distance from the striker's elbows, "
        "wrists, knees, and ankles to the opponent's head or torso",
        "config": config.as_dict(),
        "fights": splits,
        "counts": summary(windows),
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return WindowsResult(out_dir=out, manifest=manifest)


EVALUATION_FILE = "strike-evaluation.json"
DEFAULT_TOLERANCE_MS = 700


@dataclass(frozen=True)
class EvaluationResult:
    path: Path
    report: dict[str, Any]


def evaluate_fight(
    fight: str,
    rounds: list[int] | None = None,
    tolerance_ms: int = DEFAULT_TOLERANCE_MS,
    suggestions_file: Path | None = None,
) -> EvaluationResult:
    """Score a fight's suggestions against its confirmed tags, for all marked rounds or
    only `rounds`, and write strike-evaluation.json next to them. Tags outside those
    rounds, or inside a replay or non-fight segment, are left out, as in the stats."""
    if tolerance_ms < 0:
        raise ValueError("the tolerance must be at least 0 ms")
    out_dir = processed_dir(fight)
    fight_data = _read(out_dir / "fight.json", "save the fight from the API first")
    suggested = _read(
        suggestions_file or out_dir / "strike-suggestions.json",
        "run strikelens-cv suggest-strikes first",
    )
    tags = _read(out_dir / "tags.json", TAGS_HELP)
    if isinstance(tags, dict):
        tags = tags.get("tags", [])
    marked = {int(r["number"]) for r in fight_data.get("rounds", [])}
    if not marked:
        raise ValueError("fight.json has no rounds; mark them in the tagger and save it again")
    chosen = set(rounds) if rounds else marked
    if chosen - marked:
        missing = ", ".join(str(n) for n in sorted(chosen - marked))
        raise ValueError(f"round {missing} is not marked in fight.json")

    def counted(tag: dict[str, Any]) -> bool:
        t = int(tag["timestamp_ms"])
        number = round_at(fight_data["rounds"], t)
        return number in chosen and not in_segment(fight_data.get("segments", []), t)

    report = {
        "strikelens_cv": __version__,
        "fight": fight_slug(fight),
        "model": suggested["model"],
        "rounds": sorted(chosen),
        "tolerance_ms": tolerance_ms,
        **evaluate(
            [t for t in suggested["tags"] if counted(t)],
            [t for t in tags if counted(t)],
            suggested["model"],
            tolerance_ms,
        ),
    }
    path = out_dir / EVALUATION_FILE
    path.write_text(json.dumps(report, indent=2) + "\n")
    return EvaluationResult(path=path, report=report)
