import csv
import getpass
import math
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import psycopg2

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "bundesliga_intelligence",
    "user": "postgres",
}

INITIAL_RATING = 1500.0
K_FACTOR = 20.0
HOME_ADVANTAGE = 65.0
ELO_SCALE = 400.0

DRAW_ALPHA = 1.0
DRAW_BETA = 1.0
BASELINE_PRIOR = 1.0

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_FILE = PROJECT_ROOT / "data" / "processed" / "elo_backtest_predictions.csv"


def expected_home_score(home_rating, away_rating):
    difference = home_rating + HOME_ADVANTAGE - away_rating
    return 1 / (1 + 10 ** (-difference / ELO_SCALE))


def elo_probabilities(home_rating, away_rating, draw_rate):
    expected_home = expected_home_score(home_rating, away_rating)

    draw_probability = min(
        draw_rate,
        2 * min(expected_home, 1 - expected_home)
    )

    return [
        expected_home - 0.5 * draw_probability,
        draw_probability,
        1 - expected_home - 0.5 * draw_probability
    ]


def baseline_probabilities(home, draws, away):
    total = home + draws + away + 3 * BASELINE_PRIOR

    return [
        (home + BASELINE_PRIOR) / total,
        (draws + BASELINE_PRIOR) / total,
        (away + BASELINE_PRIOR) / total
    ]


def calculate_metrics(results, probability_key):
    total = len(results)

    accuracy = sum(
        row[probability_key].index(max(row[probability_key]))
        == row["actual"]
        for row in results
    ) / total

    brier = sum(
        sum(
            (row[probability_key][i] -
             (1 if row["actual"] == i else 0)) ** 2
            for i in range(3)
        )
        for row in results
    ) / total

    log_loss = -sum(
        math.log(max(row[probability_key][row["actual"]], 1e-15))
        for row in results
    ) / total

    return accuracy, brier, log_loss


def fetch_matches(cursor):
    cursor.execute("""
        SELECT
            match_id,
            kickoff_utc,
            home_team_id,
            away_team_id,
            home_goals_ft,
            away_goals_ft
        FROM bundesliga.fact_match
        WHERE is_finished IS TRUE
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
        ORDER BY kickoff_utc, match_id
    """)

    return cursor.fetchall()


def run_comparison(matches):
    ratings = defaultdict(lambda: INITIAL_RATING)

    draw_alpha = DRAW_ALPHA
    draw_beta = DRAW_BETA

    baseline_home = BASELINE_PRIOR
    baseline_draw = BASELINE_PRIOR
    baseline_away = BASELINE_PRIOR

    results = []

    for kickoff, batch_iterator in groupby(matches, key=lambda row: row[1]):
        batch = list(batch_iterator)

        pending_updates = defaultdict(float)

        current_draw_rate = draw_alpha / (draw_alpha + draw_beta)

        current_baseline = baseline_probabilities(
            baseline_home,
            baseline_draw,
            baseline_away
        )

        batch_draws = 0
        batch_non_draws = 0
        batch_home_wins = 0
        batch_away_wins = 0

        for match in batch:
            match_id, _, home_id, away_id, home_goals, away_goals = match

            if home_id == away_id:
                raise ValueError(f"Invalid team IDs in match {match_id}")

            elo_prediction = elo_probabilities(
                ratings[home_id],
                ratings[away_id],
                current_draw_rate
            )

            if home_goals > away_goals:
                actual = 0
                actual_home = 1.0
                batch_home_wins += 1
                batch_non_draws += 1
                outcome = "HOME_WIN"

            elif home_goals == away_goals:
                actual = 1
                actual_home = 0.5
                batch_draws += 1
                outcome = "DRAW"

            else:
                actual = 2
                actual_home = 0.0
                batch_away_wins += 1
                batch_non_draws += 1
                outcome = "AWAY_WIN"

            baseline_prediction = current_baseline.copy()

            results.append({
                "match_id": match_id,
                "kickoff_utc": kickoff.isoformat(),
                "actual": actual,
                "actual_outcome": outcome,
                "elo": elo_prediction,
                "baseline": baseline_prediction
            })

            expected_home = expected_home_score(
                ratings[home_id],
                ratings[away_id]
            )

            change = K_FACTOR * (actual_home - expected_home)

            pending_updates[home_id] += change
            pending_updates[away_id] -= change

        for team_id, change in pending_updates.items():
            ratings[team_id] += change

        draw_alpha += batch_draws
        draw_beta += batch_non_draws

        baseline_home += batch_home_wins
        baseline_draw += batch_draws
        baseline_away += batch_away_wins

    return results


def export_predictions(results):
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_FILE.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)

        writer.writerow([
            "match_id",
            "kickoff_utc",
            "actual_outcome",
            "elo_home_prob",
            "elo_draw_prob",
            "elo_away_prob",
            "baseline_home_prob",
            "baseline_draw_prob",
            "baseline_away_prob"
        ])

        for row in results:
            writer.writerow([
                row["match_id"],
                row["kickoff_utc"],
                row["actual_outcome"],
                *[round(x, 15) for x in row["elo"]],
                *[round(x, 15) for x in row["baseline"]]
            ])

    print(f"\nPrediction dataset saved: {OUTPUT_FILE}")
    print(f"Rows exported: {len(results):,}")


def main():
    print("=" * 65)
    print("BUNDESLIGA ELO CALIBRATION DATASET GENERATOR")
    print("=" * 65)

    password = getpass.getpass("\nPostgreSQL password: ")

    connection = psycopg2.connect(
        **DB_CONFIG,
        password=password
    )

    try:
        with connection.cursor() as cursor:
            print("\n[1/3] FETCHING MATCHES")
            matches = fetch_matches(cursor)

        print(f"Matches fetched: {len(matches):,}")

        print("\n[2/3] GENERATING WALK-FORWARD PREDICTIONS")
        results = run_comparison(matches)

        print(f"Predictions generated: {len(results):,}")

        elo_metrics = calculate_metrics(results, "elo")
        baseline_metrics = calculate_metrics(results, "baseline")

        print("\nELO MODEL")
        print(f"Accuracy : {elo_metrics[0]:.4%}")
        print(f"Brier    : {elo_metrics[1]:.6f}")
        print(f"Log Loss : {elo_metrics[2]:.6f}")

        print("\nBASELINE MODEL")
        print(f"Accuracy : {baseline_metrics[0]:.4%}")
        print(f"Brier    : {baseline_metrics[1]:.6f}")
        print(f"Log Loss : {baseline_metrics[2]:.6f}")

        print("\n[3/3] EXPORTING CALIBRATION DATASET")
        export_predictions(results)

        print("\nCALIBRATION DATASET GENERATION COMPLETED")

    finally:
        connection.close()


if __name__ == "__main__":
    main()

