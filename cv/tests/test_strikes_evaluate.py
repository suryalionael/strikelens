"""Matching suggestions to confirmed tags, and the scores. Made-up tags only."""

import json
from pathlib import Path
from typing import Any

import pytest

from strikelens_cv.cli import main
from strikelens_cv.strikes.evaluate import evaluate, match, timing

MODEL = "model@1"


def suggestion(ms: int, fighter: str = "red", weapon: str | None = None) -> dict[str, Any]:
    return {"timestamp_ms": ms, "fighter": fighter, "weapon": weapon}


def tag(
    ms: int,
    fighter: str = "red",
    weapon: str | None = "jab",
    status: str = "confirmed",
    created_by: str = "analyst",
    **extra: Any,
) -> dict[str, Any]:
    source = "human" if created_by == "analyst" else "cv"
    return {
        **suggestion(ms, fighter, weapon),
        "status": status,
        "source": source,
        "created_by": created_by,
        **extra,
    }


def times(pairs: list[tuple[Any, Any]]) -> list[tuple[int, int]]:
    return [(s["timestamp_ms"], t["timestamp_ms"]) for s, t in pairs]


def test_match_needs_the_same_fighter_and_a_close_time() -> None:
    suggested = [suggestion(1000), suggestion(5000, "blue"), suggestion(9000)]
    tagged = [tag(1700), tag(5000, "red"), tag(9701)]
    assert times(match(suggested, tagged, 700)) == [(1000, 1700)]  # the edge counts


def test_each_suggestion_and_tag_is_used_once() -> None:
    assert times(match([suggestion(1000)], [tag(900), tag(1050)], 700)) == [(1000, 1050)]
    assert times(match([suggestion(900), suggestion(1050)], [tag(1000)], 700)) == [(1050, 1000)]


def test_match_prefers_more_pairs_over_the_closest_pair() -> None:
    # Taking the closest pair first (1500, 1600) would leave 1000 and 2100 alone.
    pairs = match([suggestion(1000), suggestion(1500)], [tag(1600), tag(2100)], 700)
    assert times(pairs) == [(1000, 1600), (1500, 2100)]


def test_overall_and_per_fighter_scores() -> None:
    report = evaluate(
        [suggestion(1000), suggestion(3000), suggestion(5000, "blue"), suggestion(7000, "blue")],
        [tag(1100), tag(5000, "blue"), tag(9000, "blue"), tag(3000, status="rejected")],
        MODEL,
        700,
    )
    assert report["overall"] == {
        "suggested": 4,
        "tagged": 3,
        "matched": 2,
        "precision": 0.5,
        "recall": 0.667,
        "f1": 0.571,
    }
    assert report["by_fighter"]["red"]["precision"] == 0.5
    assert report["by_fighter"]["blue"]["recall"] == 0.5


def test_per_weapon_needs_the_right_weapon() -> None:
    report = evaluate(
        [suggestion(1000, weapon="jab"), suggestion(3000, weapon="jab")],
        [tag(1000, weapon="jab"), tag(3000, weapon="kick")],
        MODEL,
        700,
    )
    jab, kick = report["by_weapon"]["jab"], report["by_weapon"]["kick"]
    assert (jab["precision"], jab["recall"]) == (0.5, 1.0)
    # The kick was noticed but called a jab. No kick was suggested: precision is undefined.
    assert (kick["precision"], kick["recall"], kick["found_share"]) == (None, 0.0, 1.0)


def test_a_model_without_weapons_still_shows_what_it_found() -> None:
    report = evaluate([suggestion(1000)], [tag(1000), tag(4000, weapon="kick")], MODEL, 700)
    assert not report["names_weapons"]
    assert set(report["by_weapon"]) == {"jab", "kick"}
    assert report["by_weapon"]["jab"]["found_share"] == 1.0
    assert report["by_weapon"]["kick"]["found_share"] == 0.0


def test_undefined_scores_are_none() -> None:
    report = evaluate([], [], MODEL, 700)
    assert report["overall"]["precision"] is None
    assert report["overall"]["recall"] is None
    assert report["overall"]["f1"] is None
    assert report["timing"]["median_abs_ms"] is None
    assert report["review"]["confirmed_share"] is None


def test_timing_leaves_out_tags_made_from_the_models_own_suggestions() -> None:
    report = evaluate(
        [suggestion(1000), suggestion(3000), suggestion(5000)],
        [tag(1000, created_by=MODEL), tag(3200), tag(4900)],
        MODEL,
        700,
    )
    assert report["overall"]["matched"] == 3
    assert report["timing"] == {
        "pairs": 2,
        "median_ms": -50,
        "median_abs_ms": 150,
        "p90_abs_ms": 200,
        "max_abs_ms": 200,
    }


def test_timing_p90_is_the_nearest_rank() -> None:
    assert timing(list(range(10, 110, 10)))["p90_abs_ms"] == 90
    assert timing([-40])["p90_abs_ms"] == 40


def test_review_counts() -> None:
    tags = [
        tag(1000, created_by=MODEL),
        tag(2000, created_by=MODEL, status="rejected", reject_reason="feint"),
        tag(3000, created_by=MODEL, status="rejected"),
        tag(4000, created_by=MODEL, status="pending"),
        tag(5000, created_by="other@1", status="pending"),
        tag(6000),
    ]
    assert evaluate([], tags, MODEL, 700)["review"] == {
        "confirmed": 1,
        "rejected": 2,
        "pending": 1,
        "confirmed_share": 0.333,
        "reject_reasons": {"feint": 1, "none": 1},
        "added_by_hand": 1,
        "confirmed_from_this_model": 1,
        "pending_any_model": 2,
    }


FIGHT = {
    "id": "f",
    "rounds": [
        {"number": 1, "start_ms": 0, "end_ms": 10_000},
        {"number": 2, "start_ms": 20_000, "end_ms": 30_000},
    ],
    "segments": [{"kind": "replay", "start_ms": 8000, "end_ms": 9000}],
}


@pytest.fixture
def fight_dir(data_dir: Path) -> Path:
    out = data_dir / "processed" / "one"
    out.mkdir(parents=True)
    suggested = [suggestion(ms) for ms in (1000, 8500, 21_000)]
    files = {
        "fight.json": FIGHT,
        "strike-suggestions.json": {"model": MODEL, "tags": suggested},
        # 8500 is in a replay and 15 000 is between rounds: neither counts.
        "tags.json": [
            tag(1100),
            tag(8500),
            tag(15_000),
            tag(25_000),
            tag(26_000, status="pending"),
        ],
    }
    for name, data in files.items():
        (out / name).write_text(json.dumps(data))
    return out


def test_cli_scores_every_round_and_warns_about_pending(
    fight_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["evaluate", "--fight", "one"]) == 0
    printed = capsys.readouterr().out
    assert "names no weapon" in printed and "Not a fair score yet: 1 " in printed
    report = json.loads((fight_dir / "strike-evaluation.json").read_text())
    assert report["rounds"] == [1, 2]
    assert (report["overall"]["suggested"], report["overall"]["tagged"]) == (2, 2)
    assert report["overall"]["matched"] == 1


def test_cli_can_score_one_round_and_another_file(
    fight_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    other = fight_dir / "other.json"
    other.write_text(json.dumps({"model": "b@1", "tags": [suggestion(1100, weapon="jab")]}))
    assert main(["evaluate", "--fight", "one", "--round", "1", "--suggestions", str(other)]) == 0
    printed = capsys.readouterr().out
    assert "Right weapon too" in printed and "Not a fair score" not in printed
    report = json.loads((fight_dir / "strike-evaluation.json").read_text())
    assert report["model"] == "b@1" and report["overall"]["f1"] == 1.0


@pytest.mark.parametrize(
    "args", [["--round", "9"], ["--tolerance-ms", "-1"], ["--suggestions", "missing.json"]]
)
def test_cli_explains_bad_input(
    fight_dir: Path, capsys: pytest.CaptureFixture[str], args: list[str]
) -> None:
    assert main(["evaluate", "--fight", "one", *args]) == 1
    assert "strikelens-cv evaluate:" in capsys.readouterr().err
