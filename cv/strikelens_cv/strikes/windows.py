"""Training windows: keypoints around confirmed tags, and around times with no strike.

Pure: plain lists and dicts in and out, so it is tested in CI. run.py reads the
keypoint and tag files and writes the windows.

Positive windows are cut around each confirmed tag, for the fighter who threw it,
and labelled with the weapon. Negative windows come from rejected suggestions and
from round time well away from any tag of that fighter. Keypoints are normalised
to the fighter's box, so a window does not depend on where the fighter stands or
how far the camera is. Samples without keypoints stay missing (null), never zeros.

Each sample also says where the opponent is, in the same coordinates, because whether
a glove or shin got there is what separates a strike from a feint (#75).
"""

import hashlib
import math
import random
from bisect import bisect_left
from collections.abc import Mapping, Sequence
from typing import Any, Literal, TypedDict

from strikelens_cv.strikes.config import WindowsConfig

Corner = Literal["red", "blue"]
Kind = Literal["strike", "rejected", "background"]
Split = Literal["train", "validation"]
Keypoint = list[float]  # [x, y, z, visibility]

# Bump when the fields of a window change, so old window sets are not mixed with new.
WINDOW_VERSION = 2

# MediaPipe Pose 33 indices, the only format the opponent fields support.
OPPONENT_FORMAT = "mediapipe_pose_33"
HEAD = (0, 7, 8)  # nose, ears
TORSO = (11, 12, 24, 23)  # shoulders and hips, in order around the torso
OPPONENT_POINTS = (*HEAD, *TORSO)
LIMBS = (13, 14, 15, 16, 25, 26, 27, 28)  # elbows, wrists, knees, ankles
MIN_VISIBILITY = 0.5


class Opponent(TypedDict):
    """The opponent at one sample, in the striker's frame: striker's box centre at 0,
    striker's box height 1."""

    box: list[float]  # [centre x, centre y, width, height]
    keypoints: list[Keypoint] | None  # OPPONENT_POINTS, or None without a pose
    # Shortest distance from a striker's limb joint to the opponent's head or torso.
    reach: float | None


class Window(TypedDict):
    fight: str
    split: Split
    kind: Kind
    # The weapon for a strike, the reject reason for a rejected suggestion that has
    # one, "none" otherwise.
    label: str
    fighter: Corner
    tag_id: str | None
    center_ms: int
    samples: list[list[Keypoint] | None]
    opponent: list[Opponent | None]  # one per sample


def normalise(keypoints: Sequence[Sequence[float]], box: Sequence[float]) -> list[Keypoint]:
    """Keypoints relative to the box: centre at 0, box height 1. Visibility kept."""
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    height = max(1.0, box[3] - box[1])
    return [
        [
            round((x - cx) / height, 4),
            round((y - cy) / height, 4),
            round(z / height, 4),
            round(v, 3),
        ]
        for x, y, z, v in keypoints
    ]


def sample_times(center_ms: int, config: WindowsConfig) -> list[float]:
    """`samples` evenly spaced times from `before_ms` before to `after_ms` after."""
    start, span = center_ms - config.before_ms, config.before_ms + config.after_ms
    step = span / (config.samples - 1)
    return [start + i * step for i in range(config.samples)]


def cut_window(
    frames: Sequence[Mapping[str, Any]], center_ms: int, config: WindowsConfig
) -> list[list[Keypoint] | None]:
    """Normalised keypoints at each sample time, from the nearest frame.

    `frames` are one fighter's keypoint frames in time order. A sample is missing
    when the nearest frame has no keypoints, or is further away than a sample step.
    """
    return [
        None if frame is None else normalise(frame["keypoints"], frame["box"])
        for frame in sample_frames(frames, center_ms, config)
    ]


def sample_frames(
    frames: Sequence[Mapping[str, Any]], center_ms: int, config: WindowsConfig
) -> list[Mapping[str, Any] | None]:
    """The frame behind each sample, or None where the sample is missing."""
    times = [f["timestamp_ms"] for f in frames]
    reach = (config.before_ms + config.after_ms) / (config.samples - 1)
    out: list[Mapping[str, Any] | None] = []
    for t in sample_times(center_ms, config):
        i = bisect_left(times, t)
        near = [j for j in (i - 1, i) if 0 <= j < len(frames)]
        if not near:
            out.append(None)
            continue
        j = min(near, key=lambda j: abs(times[j] - t))
        frame = frames[j]
        if abs(times[j] - t) > reach or frame.get("keypoints") is None or frame.get("box") is None:
            out.append(None)
        else:
            out.append(frame)
    return out


def cut_opponent(
    frames: Sequence[Mapping[str, Any]],
    opponent_at: Mapping[int, Mapping[str, Any]],
    center_ms: int,
    config: WindowsConfig,
) -> list[Opponent | None]:
    """The opponent at each sample of the striker's window. `opponent_at` holds the
    opponent's frames by time. Only the very same video frame is used: the camera moves,
    so positions from two frames cannot be compared. None when either is missing."""
    out: list[Opponent | None] = []
    for frame in sample_frames(frames, center_ms, config):
        other = None if frame is None else opponent_at.get(frame["timestamp_ms"])
        if frame is None or other is None or other.get("box") is None:
            out.append(None)
        else:
            out.append(relative_opponent(frame, other))
    return out


def relative_opponent(striker: Mapping[str, Any], other: Mapping[str, Any]) -> Opponent:
    box, theirs = striker["box"], other["box"]
    height = max(1.0, box[3] - box[1])
    keypoints: list[Keypoint] | None = None
    distance: float | None = None
    if other.get("keypoints") is not None:
        points = normalise(other["keypoints"], box)
        keypoints = [points[i] for i in OPPONENT_POINTS]
        distance = reach(normalise(striker["keypoints"], box), points)
    return {
        "box": [
            round(((theirs[0] + theirs[2]) - (box[0] + box[2])) / 2 / height, 4),
            round(((theirs[1] + theirs[3]) - (box[1] + box[3])) / 2 / height, 4),
            round((theirs[2] - theirs[0]) / height, 4),
            round((theirs[3] - theirs[1]) / height, 4),
        ],
        "keypoints": keypoints,
        "reach": distance,
    }


def reach(striker: Sequence[Keypoint], opponent: Sequence[Keypoint]) -> float | None:
    """Shortest distance from the striker's elbows, wrists, knees, and ankles to the
    opponent's head points or torso, 0 inside the torso. Joints that are hard to see are
    skipped, and the torso needs all four corners. None when nothing can be measured.
    In the image only: a limb in front of the opponent also measures as close."""
    limbs = [striker[i] for i in LIMBS if striker[i][3] >= MIN_VISIBILITY]
    head = [opponent[i] for i in HEAD if opponent[i][3] >= MIN_VISIBILITY]
    torso = [opponent[i] for i in TORSO if opponent[i][3] >= MIN_VISIBILITY]
    distances = [math.dist(a[:2], b[:2]) for a in limbs for b in head]
    if len(torso) == len(TORSO):
        distances += [_to_polygon(a, torso) for a in limbs]
    return round(min(distances), 4) if distances else None


def _to_polygon(point: Sequence[float], corners: Sequence[Sequence[float]]) -> float:
    """Distance from a point to a polygon, 0 inside."""
    x, y = point[0], point[1]
    inside = False
    nearest = math.inf
    for i, b in enumerate(corners):
        a = corners[i - 1]
        ax, ay, bx, by = a[0], a[1], b[0], b[1]
        if (ay > y) != (by > y) and x < ax + (y - ay) / (by - ay) * (bx - ax):
            inside = not inside
        length = (bx - ax) ** 2 + (by - ay) ** 2
        along = ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / length if length else 0.0
        along = min(1.0, max(0.0, along))
        nearest = min(nearest, math.hypot(x - ax - along * (bx - ax), y - ay - along * (by - ay)))
    return 0.0 if inside else nearest


def missing_share(samples: Sequence[object]) -> float:
    return sum(1 for s in samples if s is None) / len(samples) if samples else 1.0


def split_for(fight: str, validation_share: float) -> Split:
    """The same split for a fight every time: a stable hash of its name."""
    bucket = int(hashlib.sha256(fight.encode()).hexdigest(), 16) % 10_000 / 10_000
    return "validation" if bucket < validation_share else "train"


def other(corner: Corner) -> Corner:
    return "blue" if corner == "red" else "red"


def fight_windows(
    fight: str,
    split: Split,
    frames: Mapping[Corner, Sequence[Mapping[str, Any]]],
    tags: Sequence[Mapping[str, Any]],
    config: WindowsConfig,
) -> list[Window]:
    """Every window for one fight: strikes, rejected suggestions, and background."""
    windows: list[Window] = []
    by_time = {c: {f["timestamp_ms"]: f for f in fs} for c, fs in frames.items()}

    def add(kind: Kind, label: str, corner: Corner, center: int, tag_id: str | None) -> bool:
        own = frames.get(corner, [])
        samples = cut_window(own, center, config)
        if missing_share(samples) > config.max_missing:
            return False
        windows.append(
            {
                "fight": fight,
                "split": split,
                "kind": kind,
                "label": label,
                "fighter": corner,
                "tag_id": tag_id,
                "center_ms": center,
                "samples": samples,
                "opponent": cut_opponent(own, by_time.get(other(corner), {}), center, config),
            }
        )
        return True

    positives: dict[Corner, int] = {"red": 0, "blue": 0}
    for tag in sorted(tags, key=lambda t: (t["timestamp_ms"], str(t["id"]))):
        corner: Corner = tag["fighter"]
        if tag["status"] == "confirmed" and tag.get("weapon"):
            if add("strike", tag["weapon"], corner, tag["timestamp_ms"], str(tag["id"])):
                positives[corner] += 1
        elif tag["status"] == "rejected":
            reason = tag.get("reject_reason")
            # A duplicate is a real strike that already has its own window, so it must
            # not become an example of "no strike".
            if reason != "duplicate":
                add("rejected", reason or "none", corner, tag["timestamp_ms"], str(tag["id"]))

    for corner in ("red", "blue"):
        tag_times = sorted(t["timestamp_ms"] for t in tags if t["fighter"] == corner)
        wanted = round(positives[corner] * config.negatives_per_positive)
        times = background_times(
            frames.get(corner, []), tag_times, wanted, config, f"{fight}:{corner}"
        )
        for center in times:
            add("background", "none", corner, center, None)
    return windows


def background_times(
    frames: Sequence[Mapping[str, Any]],
    tag_times: Sequence[int],
    count: int,
    config: WindowsConfig,
    seed_key: str,
) -> list[int]:
    """Up to `count` frame times with keypoints, at least `negative_gap_ms` from any
    tag of this fighter, picked with a seed so a rerun gives the same windows."""
    if count <= 0:
        return []
    candidates = [
        f["timestamp_ms"]
        for f in frames
        if f.get("keypoints") is not None
        and all(abs(f["timestamp_ms"] - t) >= config.negative_gap_ms for t in tag_times)
    ]
    rng = random.Random(f"{config.seed}:{seed_key}")
    picked = rng.sample(candidates, min(count, len(candidates)))
    return sorted(picked)


def summary(windows: Sequence[Window]) -> dict[str, dict[str, int]]:
    """Window counts per split and label, for the manifest."""
    out: dict[str, dict[str, int]] = {}
    for w in windows:
        per_label = out.setdefault(w["split"], {})
        per_label[w["label"]] = per_label.get(w["label"], 0) + 1
    return {split: dict(sorted(labels.items())) for split, labels in sorted(out.items())}
