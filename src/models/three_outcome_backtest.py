import os
import getpass
from collections import defaultdict

import numpy as np
import pandas as pd
import psycopg2

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "bundesliga_intelligence",
    "user": "postgres",
}

TRAIN_START = 2010
TRAIN_END = 2018
TEST_START = 2019
TEST_END = 2025

HOME_ADVANTAGE = 60.0
ELO_SCALE = 400.0

OUTPUT_DIR = "reports/calibration"


def fetch_data(conn):
    query = """
        SELECT
            m.match_id,
            m.season_start_year,
            m.league_shortcut,
            m.kickoff_utc,
            m.home_team_id,
            m.away_team_id,
            m.home_goals_ft,
            m.away_goals_ft,
            eh.rating_before AS home_rating,
            ea.rating_before AS away_rating
        FROM bundesliga.fact_match m

        INNER JOIN bundesliga.elo_rating eh
            ON eh.match_id = m.match_id
           AND eh.team_id = m.home_team_id

        INNER JOIN bundesliga.elo_rating ea
            ON ea.match_id = m.match_id
           AND ea.team_id = m.away_team_id

        WHERE m.is_finished IS TRUE
          AND m.home_goals_ft IS NOT NULL
          AND m.away_goals_ft IS NOT NULL

        ORDER BY m.kickoff_utc, m.match_id
    """

    return pd.read_sql_query(query, conn)


def actual_outcome(home_goals, away_goals):
    if home_goals > away_goals:
        return 0
    if home_goals == away_goals:
        return 1
    return 2


def davidson_probabilities(rating_difference, nu):
    q = np.power(10.0, rating_difference / ELO_SCALE)
    sqrt_q = np.sqrt(q)

    denominator = q + 1.0 + nu * sqrt_q

    p_home = q / denominator
    p_draw = nu * sqrt_q / denominator
    p_away = 1.0 / denominator

    return np.column_stack((
        p_home,
        p_draw,
        p_away,
    ))


def fit_draw_parameter(train):
    rating_difference = (
        train["home_rating"].to_numpy(dtype=float)
        + HOME_ADVANTAGE
        - train["away_rating"].to_numpy(dtype=float)
    ) / 1.0

    actual = train["actual"].to_numpy(dtype=int)

    nu_candidates = np.geomspace(0.05, 5.0, 2000)

    best_nu = None
    best_loss = float("inf")

    row_indices = np.arange(len(train))

    for nu in nu_candidates:
        probabilities = davidson_probabilities(
            rating_difference,
            nu,
        )

        selected = probabilities[row_indices, actual]

        loss = -np.mean(
            np.log(np.clip(selected, 1e-15, 1.0))
        )

        if loss < best_loss:
            best_loss = loss
            best_nu = float(nu)

    return best_nu, best_loss


def historical_baseline(data):
    counts = defaultdict(lambda: np.zeros(3, dtype=float))

    predictions = {}

    grouped = data.groupby("kickoff_utc", sort=True)

    for kickoff, batch in grouped:
        # Predict every match at this kickoff using
        # only results from strictly earlier kickoffs.
        for row in batch.itertuples():
            league = row.league_shortcut
            league_counts = counts[league]

            if league_counts.sum() == 0:
                probabilities = np.array([
                    1 / 3,
                    1 / 3,
                    1 / 3,
                ])
            else:
                probabilities = (
                    league_counts / league_counts.sum()
                )

            predictions[row.match_id] = probabilities

        # Update historical counts after the whole batch.
        for row in batch.itertuples():
            outcome = actual_outcome(
                row.home_goals_ft,
                row.away_goals_ft,
            )

            counts[row.league_shortcut][outcome] += 1

    return predictions


def multiclass_brier(actual, probabilities):
    one_hot = np.eye(3)[actual]

    # Sum of squared errors across all three classes.
    return np.mean(
        np.sum((probabilities - one_hot) ** 2, axis=1)
    )


def multiclass_log_loss(actual, probabilities):
    selected = probabilities[
        np.arange(len(actual)),
        actual,
    ]

    return -np.mean(
        np.log(np.clip(selected, 1e-15, 1.0))
    )


def calibration_table(actual, predictions, model_name):
    outcomes = ["HOME_WIN", "DRAW", "AWAY_WIN"]
    rows = []

    bin_edges = np.linspace(0.0, 1.0, 11)

    for outcome_index, outcome_name in enumerate(outcomes):
        predicted = predictions[:, outcome_index]
        observed = (actual == outcome_index).astype(int)

        bin_ids = np.digitize(
            predicted,
            bin_edges[1:-1],
            right=False,
        )

        for bin_id in range(10):
            mask = bin_ids == bin_id

            if not np.any(mask):
                continue

            rows.append({
                "model": model_name,
                "outcome": outcome_name,
                "probability_bin": (
                    f"{bin_edges[bin_id]:.1f}-"
                    f"{bin_edges[bin_id + 1]:.1f}"
                ),
                "matches": int(mask.sum()),
                "mean_predicted_probability": float(
                    predicted[mask].mean()
                ),
                "observed_frequency": float(
                    observed[mask].mean()
                ),
            })

    return rows


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    password = getpass.getpass("PostgreSQL password: ")

    conn = psycopg2.connect(
        **DB_CONFIG,
        password=password,
    )

    try:
        data = fetch_data(conn)
    finally:
        conn.close()

    print("\n========== THREE-OUTCOME BACKTEST ==========")
    print("Total joined matches:", len(data))

    if data.empty:
        raise RuntimeError("No Elo-matched records found.")

    if data["match_id"].duplicated().any():
        raise RuntimeError(
            "Duplicate match IDs detected after Elo join."
        )

    data["actual"] = [
        actual_outcome(h, a)
        for h, a in zip(
            data["home_goals_ft"],
            data["away_goals_ft"],
        )
    ]

    train = data[
        data["season_start_year"].between(
            TRAIN_START,
            TRAIN_END,
        )
    ].copy()

    test = data[
        data["season_start_year"].between(
            TEST_START,
            TEST_END,
        )
    ].copy()

    if train.empty or test.empty:
        raise RuntimeError("Training or test data is empty.")

    print("Training matches:", len(train))
    print("Test matches:", len(test))

    # Fit draw parameter only on training seasons.
    nu, train_log_loss = fit_draw_parameter(train)

    print("\n========== TRAINING PARAMETER ==========")
    print("Selected Davidson nu:", nu)
    print("Training log loss:", round(train_log_loss, 8))
    print("Training period: 2010-2018")

    # Generate test Elo probabilities.
    test_difference = (
        test["home_rating"].to_numpy(dtype=float)
        + HOME_ADVANTAGE
        - test["away_rating"].to_numpy(dtype=float)
    )

    elo_probabilities = davidson_probabilities(
        test_difference,
        nu,
    )

    # Historical baseline uses only earlier matches
    # from the same league.
    baseline_lookup = historical_baseline(data)

    baseline_probabilities = np.vstack([
        baseline_lookup[match_id]
        for match_id in test["match_id"]
    ])

    actual = test["actual"].to_numpy(dtype=int)

    elo_brier = multiclass_brier(
        actual,
        elo_probabilities,
    )

    baseline_brier = multiclass_brier(
        actual,
        baseline_probabilities,
    )

    elo_logloss = multiclass_log_loss(
        actual,
        elo_probabilities,
    )

    baseline_logloss = multiclass_log_loss(
        actual,
        baseline_probabilities,
    )

    improvement = (
        (baseline_brier - elo_brier)
        / baseline_brier
        * 100
    )

    print("\n========== UNTOUCHED TEST RESULTS ==========")
    print("Test seasons: 2019-2025")
    print("Test matches:", len(test))

    print("\nELO + DAVIDSON")
    print("Multiclass Brier:", round(elo_brier, 8))
    print("Log loss:", round(elo_logloss, 8))

    print("\nHISTORICAL LEAGUE BASELINE")
    print("Multiclass Brier:", round(baseline_brier, 8))
    print("Log loss:", round(baseline_logloss, 8))

    print(
        "\nRelative Brier improvement (%):",
        round(improvement, 4),
    )

    prediction_output = test[[
        "match_id",
        "season_start_year",
        "league_shortcut",
        "kickoff_utc",
        "home_goals_ft",
        "away_goals_ft",
        "actual",
    ]].copy()

    prediction_output["elo_home_probability"] = (
        elo_probabilities[:, 0]
    )
    prediction_output["elo_draw_probability"] = (
        elo_probabilities[:, 1]
    )
    prediction_output["elo_away_probability"] = (
        elo_probabilities[:, 2]
    )

    prediction_output["baseline_home_probability"] = (
        baseline_probabilities[:, 0]
    )
    prediction_output["baseline_draw_probability"] = (
        baseline_probabilities[:, 1]
    )
    prediction_output["baseline_away_probability"] = (
        baseline_probabilities[:, 2]
    )

    prediction_path = os.path.join(
        OUTPUT_DIR,
        "three_outcome_test_predictions.csv",
    )

    prediction_output.to_csv(
        prediction_path,
        index=False,
    )

    calibration_rows = []

    calibration_rows.extend(
        calibration_table(
            actual,
            elo_probabilities,
            "ELO_DAVIDSON",
        )
    )

    calibration_rows.extend(
        calibration_table(
            actual,
            baseline_probabilities,
            "HISTORICAL_BASELINE",
        )
    )

    calibration_path = os.path.join(
        OUTPUT_DIR,
        "three_outcome_calibration.csv",
    )

    pd.DataFrame(calibration_rows).to_csv(
        calibration_path,
        index=False,
    )

    print("\n========== OUTPUT FILES ==========")
    print(prediction_path)
    print(calibration_path)

    print("\nThree-outcome backtest completed.")


if __name__ == "__main__":
    main()
