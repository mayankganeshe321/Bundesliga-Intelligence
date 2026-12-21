from datetime import datetime, timezone

from src.models.elo_engine import calculate_elo_history


def make_match(match_id, kickoff, home, away, hg, ag):
    return (
        match_id,
        2010,
        "bl1",
        kickoff,
        home,
        away,
        hg,
        ag,
    )


def test_future_result_does_not_change_past_ratings():
    t1 = datetime(2010, 8, 1, tzinfo=timezone.utc)
    t2 = datetime(2010, 8, 8, tzinfo=timezone.utc)

    matches_a = [
        make_match(1, t1, 1, 2, 3, 0),
        make_match(2, t2, 1, 2, 0, 3),
    ]

    matches_b = [
        make_match(1, t1, 1, 2, 3, 0),
        make_match(2, t2, 1, 2, 5, 0),
    ]

    history_a, _ = calculate_elo_history(matches_a, {})
    history_b, _ = calculate_elo_history(matches_b, {})

    # First match records must be identical,
    # regardless of the second match result.
    assert history_a[:2] == history_b[:2]


def test_simultaneous_matches_use_pre_kickoff_ratings():
    kickoff = datetime(2010, 8, 1, tzinfo=timezone.utc)

    matches = [
        make_match(1, kickoff, 1, 2, 2, 0),
        make_match(2, kickoff, 1, 3, 1, 0),
    ]

    history, _ = calculate_elo_history(matches, {})

    records = {
        (row[0], row[1]): row
        for row in history
    }

    # Team 1 starts at 1500 in both simultaneous matches.
    assert records[(1, 1)][2] == 1500.0
    assert records[(2, 1)][2] == 1500.0


def test_rating_changes_are_zero_sum_per_match():
    kickoff = datetime(2010, 8, 1, tzinfo=timezone.utc)

    matches = [
        make_match(1, kickoff, 1, 2, 2, 0),
        make_match(2, kickoff, 3, 4, 1, 1),
    ]

    history, _ = calculate_elo_history(matches, {})

    records = {}

    for row in history:
        records.setdefault(row[0], []).append(row)

    for match_id, pair in records.items():
        assert len(pair) == 2

        total_change = pair[0][4] + pair[1][4]

        assert abs(total_change) < 1e-10, (
            f"Non-zero-sum rating update in match {match_id}"
        )


if __name__ == "__main__":
    print("Run these tests using: python -m pytest -v")
