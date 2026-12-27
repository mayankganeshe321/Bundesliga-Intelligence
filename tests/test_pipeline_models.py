import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from src.models import backtest, ratings, simulate
from src.quality import dq
from src.transform import prepare_warehouse


def make_matches(rows, extras=None):
    columns = [
        "match_id", "league_shortcut", "season_start_year", "kickoff_utc",
        "home_team_id", "away_team_id", "home_goals_ft", "away_goals_ft",
        "is_finished",
    ]
    frame = pd.DataFrame(rows, columns=columns)
    if extras:
        for key, values in extras.items():
            frame[key] = values
    frame["kickoff_utc"] = pd.to_datetime(frame["kickoff_utc"], utc=True)
    return frame


def test_elo_single_match_hand_calculation():
    kickoff = "2010-08-01 15:30:00+00:00"
    matches = make_matches([
        (1, "bl1", 2010, kickoff, 10, 20, 2, 1, True),
    ])
    elo = ratings.calculate_elo_history(matches, 20.0, 60.0)
    expected = 1 / (1 + 10 ** (-60 / 400))
    change = 20.0 * (1.0 - expected)

    home = elo.loc[elo["team_id"] == 10].iloc[0]
    away = elo.loc[elo["team_id"] == 20].iloc[0]

    assert home["rating_before"] == pytest.approx(1500.0)
    assert away["rating_before"] == pytest.approx(1500.0)
    assert home["rating_change"] == pytest.approx(change, abs=1e-9)
    assert away["rating_change"] == pytest.approx(-change, abs=1e-9)
    assert home["rating_after"] == pytest.approx(1500.0 + change, abs=1e-9)
    assert away["rating_after"] == pytest.approx(1500.0 - change, abs=1e-9)


def test_elo_future_result_does_not_change_past_ratings():
    t1 = "2010-08-01 15:30:00+00:00"
    t2 = "2010-08-08 15:30:00+00:00"
    base = [
        (1, "bl1", 2010, t1, 10, 20, 3, 0, True),
        (2, "bl1", 2010, t2, 10, 20, 0, 3, True),
    ]
    changed = [
        (1, "bl1", 2010, t1, 10, 20, 3, 0, True),
        (2, "bl1", 2010, t2, 10, 20, 5, 0, True),
    ]
    elo_a = ratings.calculate_elo_history(make_matches(base), 20.0, 60.0)
    elo_b = ratings.calculate_elo_history(make_matches(changed), 20.0, 60.0)
    mask = elo_a["match_id"] == 1

    assert elo_a.loc[mask, "rating_before"].tolist() == pytest.approx(
        elo_b.loc[mask, "rating_before"].tolist()
    )
    assert elo_a.loc[mask, "rating_after"].tolist() == pytest.approx(
        elo_b.loc[mask, "rating_after"].tolist()
    )


def test_elo_simultaneous_kickoffs_share_pre_kickoff_state():
    kickoff = "2010-08-01 15:30:00+00:00"
    matches = make_matches([
        (1, "bl1", 2010, kickoff, 10, 20, 2, 0, True),
        (2, "bl1", 2010, kickoff, 10, 30, 2, 0, True),
    ])
    elo = ratings.calculate_elo_history(matches, 20.0, 60.0)
    team_10 = elo.loc[elo["team_id"] == 10]

    assert (team_10["rating_before"] == 1500.0).all()
    assert elo["rating_change"].groupby(elo["match_id"]).sum().abs().max() < 1e-9


def test_elo_goal_difference_multiplier():
    assert ratings.goal_difference_multiplier(1, 0) == 1.0
    assert ratings.goal_difference_multiplier(2, 0) == 1.5
    assert ratings.goal_difference_multiplier(5, 0) == pytest.approx(2.0)


def test_elo_handles_unfinished_and_missing_scores():
    kickoff = "2010-08-01 15:30:00+00:00"
    matches = make_matches([
        (1, "bl1", 2010, kickoff, 10, 20, 1, 0, True),
        (2, "bl1", 2010, kickoff, 20, 30, None, None, False),
    ])
    elo = ratings.calculate_elo_history(matches, 20.0, 60.0)

    assert elo["match_id"].tolist() == [1, 1]
    assert set(elo["team_id"]) == {10, 20}


def test_elo_promoted_club_seeded_to_incumbent_average():
    t = lambda season, d: f"{season}-{d} 15:30:00+00:00"
    rows = []
    match_id = 1
    for season in (2010, 2011):
        for home, away in [(10, 20), (20, 10), (10, 30), (30, 20)]:
            rows.append((match_id, "bl1", season, t(season, "08-01"),
                         home, away, 1, 0, True))
            match_id += 1
        for home, away in [(10, 40), (40, 30)]:
            rows.append((match_id, "bl2", season, t(season, "08-02"),
                         home, away, 1, 0, True))
            match_id += 1
    matches = make_matches(rows)
    elo = ratings.calculate_elo_history(matches, 20.0, 60.0).merge(
        matches[["match_id", "season_start_year"]], on="match_id"
    )
    first_2011 = elo[(elo["season_start_year"] == 2011) &
                     (elo["team_id"] == 40)].iloc[0]

    assert first_2011["rating_before"] > 1500.0


def test_side_rating_before_aligns_with_matches():
    kickoff = "2010-08-01 15:30:00+00:00"
    matches = make_matches([
        (1, "bl1", 2010, kickoff, 10, 20, 2, 1, True),
        (2, "bl1", 2010, kickoff, 20, 10, 0, 1, True),
    ])
    elo = ratings.calculate_elo_history(matches, 20.0, 60.0)

    assert ratings.side_rating_before(elo, matches, "home").tolist() == [1500.0, 1500.0]
    assert ratings.side_rating_before(elo, matches, "away").tolist() == [1500.0, 1500.0]


def test_davidson_probabilities_sum_to_one_and_respect_strength():
    probs = backtest.davidson_probabilities(
        np.array([-200.0, 0.0, 200.0]), nu=0.8
    )

    assert probs.shape == (3, 3)
    assert np.allclose(probs.sum(axis=1), 1.0)
    assert probs[0, 0] < probs[1, 0] < probs[2, 0]
    assert probs[0, 2] > probs[1, 2] > probs[2, 2]


def test_multiclass_metrics_hand_calculation():
    actual = np.array([0, 1, 2])
    probs = np.array([
        [0.8, 0.1, 0.1],
        [0.2, 0.6, 0.2],
        [0.3, 0.3, 0.4],
    ])
    brier = (
        (0.2 ** 2 + 0.1 ** 2 + 0.1 ** 2)
        + (0.2 ** 2 + 0.4 ** 2 + 0.2 ** 2)
        + (0.3 ** 2 + 0.3 ** 2 + 0.6 ** 2)
    ) / 3

    assert backtest.multiclass_brier(actual, probs) == pytest.approx(brier)
    assert backtest.multiclass_accuracy(actual, probs) == pytest.approx(1.0)
    assert backtest.multiclass_log_loss(actual, probs) == pytest.approx(
        -np.mean(np.log([0.8, 0.6, 0.4]))
    )


def test_calibration_table_counts_match_input():
    actual = np.array([0, 0, 1, 1, 2, 2])
    probs = np.array([
        [0.7, 0.2, 0.1], [0.8, 0.1, 0.1],
        [0.2, 0.6, 0.2], [0.1, 0.7, 0.2],
        [0.1, 0.2, 0.7], [0.1, 0.1, 0.8],
    ])
    table = pd.DataFrame(backtest.calibration_table(actual, probs, "ELO_DAVIDSON"))

    assert table.loc[table["outcome"] == "HOME_WIN", "matches"].sum() == len(actual)
    assert set(table["model_name"]) == {"ELO_DAVIDSON"}


def test_vectorised_ranks_are_exact():
    points = np.array([
        [90.0, 90.0, 90.0],
        [60.0, 60.0, 60.0],
        [60.0, 60.0, 60.0],
    ])
    gd = np.array([
        [30.0, 30.0, 30.0],
        [10.0, 10.0, 10.0],
        [10.0, 10.0, 10.0],
    ])
    gf = np.array([
        [70.0, 50.0, 45.0],
        [70.0, 50.0, 50.0],
        [70.0, 45.0, 50.0],
    ])
    ranks = simulate._vectorised_ranks(points, gd, gf)

    assert ranks.shape == (3, 3)
    assert ranks[0].tolist() == [1, 2, 3]
    assert ranks[1].tolist() == [1, 2, 3]
    assert ranks[2].tolist() == [1, 3, 2]


def test_simulation_probabilities_valid_and_reproducible():
    teams = list(range(10, 28))
    rows = []
    match_id = 1
    for half in range(2):
        for round_no in range(17):
            for slot in range(9):
                home = teams[slot]
                away = teams[(round_no + slot + 1) % 17]
                if slot == 8:
                    home, away = teams[17], teams[round_no]
                matchday = half * 17 + round_no + 1
                rows.append((
                    match_id, "bl1", 2023, f"2023-08-{matchday % 28 + 1:02d} 15:30:00+00:00",
                    home, away, None, None, False,
                ))
                match_id += 1
    matches = make_matches(rows, {"matchday": [r[0] % 34 + 1 for r in rows]})
    elo_rows = []
    for row in rows:
        for team_id, rating in [(row[4], 1600.0 if row[4] == 10 else 1500.0),
                                (row[5], 1400.0 if row[5] == 10 else 1500.0)]:
            elo_rows.append({
                "team_id": team_id, "match_id": row[0],
                "rating_before": rating, "rating_after": rating,
                "rating_change": 0.0, "k_factor": 14.0,
            })
    elo = pd.DataFrame(elo_rows)
    params = {
        "home_intercept": 0.30, "home_elo_coef": 0.83,
        "away_intercept": 0.30, "away_elo_coef": -0.74,
    }
    first = simulate.simulate_season(
        matches, elo, params, "bl1", 2023, 0, 60.0, n_sims=500, seed=42
    )
    second = simulate.simulate_season(
        matches, elo, params, "bl1", 2023, 0, 60.0, n_sims=500, seed=42
    )

    assert first["p_title"].sum() == pytest.approx(1.0, abs=1e-9)
    assert first["p_relegation"].sum() == pytest.approx(3.0, abs=1e-9)
    assert first["n_sims"].eq(500).all()
    assert np.allclose(first["p_title"].to_numpy(), second["p_title"].to_numpy())
    assert first.loc[first["team_id"] == 10, "p_title"].iloc[0] > 0.05


def test_build_table_validation_hand_calculated_points(tmp_path):
    kickoff = "2010-08-01 15:30:00+00:00"
    matches = make_matches([
        (1, "bl1", 2010, kickoff, 10, 20, 2, 1, True),
        (2, "bl1", 2010, kickoff, 20, 10, 0, 0, True),
    ])
    standings = [{
        "teamId": 10, "points": 4, "matches": 2,
    }, {
        "teamId": 20, "points": 1, "matches": 2,
    }]
    (tmp_path / "bl1_2010_standings.json").write_text(
        json.dumps(standings), encoding="utf-8"
    )
    validation = prepare_warehouse.build_table_validation(matches, tmp_path)

    by_team = validation.set_index("team_id")
    assert by_team.loc[10, "computed_points"] == 4
    assert by_team.loc[20, "computed_points"] == 1
    assert (validation["points_diff"] == 0).all()


def test_build_table_validation_marks_unavailable_official_table(tmp_path):
    kickoff = "2010-08-01 15:30:00+00:00"
    matches = make_matches([
        (1, "bl2", 2010, kickoff, 10, 20, 2, 1, True),
    ])
    standings = [{
        "teamId": 10, "points": 0, "matches": 0,
    }, {
        "teamId": 20, "points": 0, "matches": 0,
    }]
    (tmp_path / "bl2_2010_standings.json").write_text(
        json.dumps(standings), encoding="utf-8"
    )
    validation = prepare_warehouse.build_table_validation(matches, tmp_path)

    assert validation["official_points"].isna().all()
    assert validation["points_diff"].isna().all()
    assert validation["computed_points"].tolist() == [3, 0]


def test_dq_rule_count_exceeds_pdf_minimum():
    assert len(dq.SQL_RULES) >= 12


def test_analysis_sql_contains_all_18_tasks_and_explain():
    path = prepare_warehouse.PROJECT_ROOT / "sql" / "03_analysis_queries.sql"
    text = path.read_text(encoding="utf-8")
    for number in range(1, 19):
        assert f"TASK {number:02d}" in text
    assert "EXPLAIN (ANALYZE, BUFFERS)" in text


@pytest.fixture(scope="module")
def db_conn():
    try:
        from src.db import connect
        conn = connect()
    except Exception as exc:
        pytest.skip(f"PostgreSQL not available: {exc}")
    yield conn
    conn.close()


def _fetchall(conn, query, params=None):
    cur = conn.cursor()
    if params is None:
        cur.execute(query)
    else:
        cur.execute(query, params)
    rows = cur.fetchall()
    cur.close()
    return rows


def _fetchone(conn, query, params=None):
    cur = conn.cursor()
    if params is None:
        cur.execute(query)
    else:
        cur.execute(query, params)
    row = cur.fetchone()
    cur.close()
    return row


def test_database_quality_results_have_no_error_failures(db_conn):
    row = _fetchone(
        db_conn,
        "SELECT COUNT(*) FROM bundesliga.dq_results "
        "WHERE run_id = (SELECT MAX(run_id) FROM bundesliga.dq_results) "
        "AND severity = 'ERROR' AND NOT passed",
    )
    assert row[0] == 0
    row = _fetchone(db_conn, "SELECT COUNT(*) FROM bundesliga.dq_results")
    assert row[0] >= 12


def test_database_test_metrics_beat_baseline(db_conn):
    rows = _fetchall(
        db_conn,
        "SELECT model_name, brier_score FROM bundesliga.model_metrics "
        "WHERE data_split = 'TEST'",
    )
    scores = dict(rows)
    assert scores["ELO_DAVIDSON"] < scores["HISTORICAL_BASELINE"]


def test_database_model_and_mart_row_counts(db_conn):
    assert _fetchone(db_conn, "SELECT COUNT(*) FROM bundesliga.sim_results")[0] == 2448
    assert _fetchone(db_conn, "SELECT COUNT(*) FROM bundesliga.mart_elo_latest")[0] == 55
    assert _fetchone(db_conn, "SELECT COUNT(*) FROM bundesliga.elo_rating")[0] == 19584
