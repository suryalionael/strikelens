"""How good are the suggestions? Match them to the analyst's confirmed tags. Pure.

A suggestion matches a confirmed tag when both name the same fighter and their times
are at most `tolerance_ms` apart. Each one is used once. Of all ways to pair them,
the one with the most matches is taken, and of those the one closest in time.

Undefined values are None, never 0: precision with no suggestions, for example.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from statistics import median
from typing import Any, TypedDict

Tag = Mapping[str, Any]


class Score(TypedDict):
    suggested: int
    tagged: int
    matched: int
    precision: float | None
    recall: float | None
    f1: float | None


class WeaponScore(Score):
    # Tags of this weapon with a suggestion beside them, whatever weapon it named.
    found: int
    found_share: float | None


def match(
    suggested: Sequence[Tag], tagged: Sequence[Tag], tolerance_ms: int
) -> list[tuple[Tag, Tag]]:
    """The best one-to-one pairs of (suggestion, tag), in time order."""
    pairs: list[tuple[Tag, Tag]] = []
    for corner in ("red", "blue"):
        a = sorted((s for s in suggested if s["fighter"] == corner), key=_time)
        b = sorted((t for t in tagged if t["fighter"] == corner), key=_time)
        pairs += _align(a, b, tolerance_ms)
    return sorted(pairs, key=lambda p: (_time(p[1]), p[1]["fighter"]))


def _time(tag: Tag) -> int:
    return int(tag["timestamp_ms"])


def _align(a: Sequence[Tag], b: Sequence[Tag], tolerance_ms: int) -> list[tuple[Tag, Tag]]:
    """Pair two lists sorted by time. Pairs never need to cross, so this is a table
    over prefixes holding (matches, -total time error), where larger is better."""
    best = [[(0, 0)] * (len(b) + 1) for _ in range(len(a) + 1)]

    def paired(i: int, j: int) -> tuple[int, int] | None:
        error = abs(_time(a[i - 1]) - _time(b[j - 1]))
        if error > tolerance_ms:
            return None
        count, cost = best[i - 1][j - 1]
        return count + 1, cost - error

    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            options = [best[i - 1][j], best[i][j - 1]]
            if (pair := paired(i, j)) is not None:
                options.append(pair)
            best[i][j] = max(options)

    pairs: list[tuple[Tag, Tag]] = []
    i, j = len(a), len(b)
    while i > 0 and j > 0:
        if best[i][j] == paired(i, j):
            pairs.append((a[i - 1], b[j - 1]))
            i, j = i - 1, j - 1
        elif best[i][j] == best[i - 1][j]:
            i -= 1
        else:
            j -= 1
    return pairs


def _share(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


def score(suggested: int, tagged: int, matched: int) -> Score:
    return {
        "suggested": suggested,
        "tagged": tagged,
        "matched": matched,
        "precision": _share(matched, suggested),
        "recall": _share(matched, tagged),
        "f1": _share(2 * matched, suggested + tagged),
    }


def timing(errors: Sequence[int]) -> dict[str, float | int | None]:
    """Signed errors in ms: below 0 means the suggestion came before the tag."""
    absolute = sorted(abs(e) for e in errors)
    return {
        "pairs": len(errors),
        "median_ms": median(errors) if errors else None,
        "median_abs_ms": median(absolute) if absolute else None,
        # Nearest rank: the smallest error that at least 90% of the pairs are within.
        "p90_abs_ms": absolute[-(-9 * len(absolute) // 10) - 1] if absolute else None,
        "max_abs_ms": absolute[-1] if absolute else None,
    }


def evaluate(
    suggested: Sequence[Tag], tags: Sequence[Tag], model: str, tolerance_ms: int
) -> dict[str, Any]:
    """Compare a model's suggestions with every tag in the same rounds.

    `tags` holds all statuses: confirmed ones are the truth, and the rest show how far
    the review has come. A tag the analyst made by confirming this model's own
    suggestion has the model's time, so it is left out of the timing error."""
    truth = [t for t in tags if t["status"] == "confirmed"]
    pairs = match(suggested, truth, tolerance_ms)
    weapons: dict[str, WeaponScore] = {}
    named = Counter(s["weapon"] for s in suggested)
    actual = Counter(t["weapon"] for t in truth)
    found = Counter(t["weapon"] for _, t in pairs)
    right = Counter(t["weapon"] for s, t in pairs if s["weapon"] == t["weapon"])
    for weapon in sorted({w for w in (*named, *actual) if w}):
        weapons[weapon] = {
            **score(named[weapon], actual[weapon], right[weapon]),
            "found": found[weapon],
            "found_share": _share(found[weapon], actual[weapon]),
        }
    own = [t for t in tags if t["source"] == "cv" and t["created_by"] == model]
    statuses = Counter(t["status"] for t in own)
    reasons = Counter(t.get("reject_reason") or "none" for t in own if t["status"] == "rejected")
    return {
        "overall": score(len(suggested), len(truth), len(pairs)),
        "by_fighter": {
            corner: score(
                sum(s["fighter"] == corner for s in suggested),
                sum(t["fighter"] == corner for t in truth),
                sum(t["fighter"] == corner for _, t in pairs),
            )
            for corner in ("red", "blue")
        },
        "by_weapon": weapons,
        "names_weapons": any(named[w] for w in named if w),
        "timing": timing([_time(s) - _time(t) for s, t in pairs if t["created_by"] != model]),
        "review": {
            "confirmed": statuses["confirmed"],
            "rejected": statuses["rejected"],
            "pending": statuses["pending"],
            "confirmed_share": _share(
                statuses["confirmed"], statuses["confirmed"] + statuses["rejected"]
            ),
            "reject_reasons": dict(sorted(reasons.items())),
            "added_by_hand": sum(t["source"] == "human" for t in truth),
            "confirmed_from_this_model": sum(t["created_by"] == model for t in truth),
            # Suggestions of any model nobody has judged: while above 0, tags are missing.
            "pending_any_model": sum(t["status"] == "pending" for t in tags),
        },
    }
