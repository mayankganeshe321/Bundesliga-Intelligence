import csv
import getpass
import math
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import psycopg2


# ============================================================
# CONFIGURATION
# ============================================================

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

TRAIN_RATIO = 0.70
EPSILON = 1e-12

PROJECT_ROOT = Path(__file__).resolve().parents[2]

OUTPUT_FILE = (
    PROJECT_ROOT
    / "reports"
    / "calibration"
    / "davidson_experiment_predictions.csv"
)


# ============================================================
# ORIGINAL ELO PROBABILITY MODEL
# ============================================================

def expected_home_score(home_rating, away_rating):
    difference = home_rating + HOME_ADVANTAGE - away_rating

    return 1 / (
        1 + 10 ** (-difference / ELO_SCALE)
    )


def elo_probabilities(home_rating, away_rating, draw_rate):
    expected_home = expected_home_score(
        home_rating,
        away_rating
    )

    draw_probability = min(
        draw_rate,
        2 * min(expected_home, 1 - expected_home)
    )

    return [
        expected_home - 0.5 * draw_probability,
        draw_probability,
        1 - expected_home - 0.5 * draw_probability
    ]


def baseline_probabilities(home, draw, away):
    total = home + draw + away

    return [
        home / total,
        draw / total,
        away / total
    ]


# ============================================================
# DAVIDSON THREE-OUTCOME MODEL
# ============================================================

def davidson_probabilities(
    home_rating,
    away_rating,
    log_temperature,
    log_nu
):
    temperature = math.exp(log_temperature)
    nu = math.exp(log_nu)

    difference = (
        home_rating
        + HOME_ADVANTAGE
        - away_rating
    )

    x = (
        math.log(10)
        * difference
        / (ELO_SCALE * temperature)
    )

    # Davidson logits:
    # Home = x/2
    # Draw = log(nu)
    # Away = -x/2

    logits = [
        x / 2,
        log_nu,
        -x / 2
    ]

    maximum = max(logits)

    exp_values = [
        math.exp(value - maximum)
        for value in logits
    ]

    denominator = sum(exp_values)

    return [
        value / denominator
        for value in exp_values
    ]


# ============================================================
# DATABASE
# ============================================================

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


# ============================================================
# WALK-FORWARD ELO GENERATION
# ============================================================

def generate_walk_forward_data(matches):

    ratings = defaultdict(lambda: INITIAL_RATING)

    draw_alpha = DRAW_ALPHA
    draw_beta = DRAW_BETA

    baseline_home = BASELINE_PRIOR
    baseline_draw = BASELINE_PRIOR
    baseline_away = BASELINE_PRIOR

    results = []

    batch_number = 0

    for kickoff, batch_iterator in groupby(
        matches,
        key=lambda row: row[1]
    ):

        batch = list(batch_iterator)

        pending_updates = defaultdict(float)

        current_draw_rate = (
            draw_alpha / (draw_alpha + draw_beta)
        )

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

            (
                match_id,
                _,
                home_id,
                away_id,
                home_goals,
                away_goals
            ) = match

            if home_id == away_id:
                raise ValueError(
                    f"Invalid team IDs in match {match_id}"
                )

            home_rating = ratings[home_id]
            away_rating = ratings[away_id]

            elo_prediction = elo_probabilities(
                home_rating,
                away_rating,
                current_draw_rate
            )

            if home_goals > away_goals:
                actual = 0
                actual_outcome = "HOME_WIN"
                actual_home = 1.0

                batch_home_wins += 1
                batch_non_draws += 1

            elif home_goals == away_goals:
                actual = 1
                actual_outcome = "DRAW"
                actual_home = 0.5

                batch_draws += 1

            else:
                actual = 2
                actual_outcome = "AWAY_WIN"
                actual_home = 0.0

                batch_away_wins += 1
                batch_non_draws += 1

            results.append({
                "match_id": match_id,
                "kickoff_utc": kickoff.isoformat(),
                "actual": actual,
                "actual_outcome": actual_outcome,
                "home_rating": home_rating,
                "away_rating": away_rating,
                "rating_difference": (
                    home_rating
                    + HOME_ADVANTAGE
                    - away_rating
                ),
                "elo": elo_prediction,
                "baseline": current_baseline.copy(),
                "batch_number": batch_number
            })

            expected_home = expected_home_score(
                home_rating,
                away_rating
            )

            change = K_FACTOR * (
                actual_home - expected_home
            )

            pending_updates[home_id] += change
            pending_updates[away_id] -= change

        # Apply updates only after the complete kickoff batch.
        for team_id, change in pending_updates.items():
            ratings[team_id] += change

        draw_alpha += batch_draws
        draw_beta += batch_non_draws

        baseline_home += batch_home_wins
        baseline_draw += batch_draws
        baseline_away += batch_away_wins

        batch_number += 1

    return results


# ============================================================
# DAVIDSON NEGATIVE LOG-LIKELIHOOD
# ============================================================

def negative_log_likelihood(
    observations,
    log_temperature,
    log_nu
):

    total_loss = 0.0

    for row in observations:

        probabilities = davidson_probabilities(
            row["home_rating"],
            row["away_rating"],
            log_temperature,
            log_nu
        )

        probability = max(
            probabilities[row["actual"]],
            EPSILON
        )

        total_loss -= math.log(probability)

    return total_loss / len(observations)


# ============================================================
# PURE PYTHON OPTIMIZATION
# ============================================================

def golden_section_search(
    objective,
    lower,
    upper,
    iterations=55
):

    ratio = (math.sqrt(5) - 1) / 2

    x1 = upper - ratio * (upper - lower)
    x2 = lower + ratio * (upper - lower)

    f1 = objective(x1)
    f2 = objective(x2)

    for _ in range(iterations):

        if f1 < f2:
            upper = x2
            x2 = x1
            f2 = f1

            x1 = upper - ratio * (upper - lower)
            f1 = objective(x1)

        else:
            lower = x1
            x1 = x2
            f1 = f2

            x2 = lower + ratio * (upper - lower)
            f2 = objective(x2)

    return (lower + upper) / 2


def fit_davidson(training_data):

    if len(training_data) < 100:
        raise ValueError(
            "Insufficient training observations."
        )

    # Parameters are optimized in log-space:
    # temperature = exp(log_temperature)
    # nu = exp(log_nu)

    log_temperature = 0.0
    log_nu = math.log(1.0)

    best_loss = float("inf")

    # Initial coarse grid.
    temperature_grid = [
        -2.3 + i * (4.6 / 30)
        for i in range(31)
    ]

    nu_grid = [
        -8.0 + i * (13.0 / 30)
        for i in range(31)
    ]

    for temp_value in temperature_grid:

        for nu_value in nu_grid:

            loss = negative_log_likelihood(
                training_data,
                temp_value,
                nu_value
            )

            if loss < best_loss:
                best_loss = loss
                log_temperature = temp_value
                log_nu = nu_value

    # Coordinate refinement around the best grid point.
    for _ in range(10):

        log_temperature = golden_section_search(
            lambda value: negative_log_likelihood(
                training_data,
                value,
                log_nu
            ),
            max(-2.3, log_temperature - 0.5),
            min(2.3, log_temperature + 0.5)
        )

        log_nu = golden_section_search(
            lambda value: negative_log_likelihood(
                training_data,
                log_temperature,
                value
            ),
            max(-8.0, log_nu - 1.0),
            min(5.0, log_nu + 1.0)
        )

    final_loss = negative_log_likelihood(
        training_data,
        log_temperature,
        log_nu
    )

    return {
        "log_temperature": log_temperature,
        "log_nu": log_nu,
        "temperature": math.exp(log_temperature),
        "nu": math.exp(log_nu),
        "training_log_loss": final_loss
    }


# ============================================================
# METRICS
# ============================================================

def calculate_metrics(rows, probability_key):

    total = len(rows)

    correct = 0
    brier_total = 0.0
    log_loss_total = 0.0

    zero_count = 0

    for row in rows:

        probabilities = row[probability_key]

        probability_sum = sum(probabilities)

        if not math.isfinite(probability_sum):
            raise ValueError("Non-finite probability sum.")

        if abs(probability_sum - 1.0) > 1e-9:
            raise ValueError("Probability row does not sum to 1.")

        if any(
            not math.isfinite(value) or value < 0
            for value in probabilities
        ):
            raise ValueError("Invalid probability detected.")

        if probabilities[row["actual"]] == 0:
            zero_count += 1

        prediction = max(
            range(3),
            key=lambda index: probabilities[index]
        )

        if prediction == row["actual"]:
            correct += 1

        brier_total += sum(
            (
                probabilities[index]
                - (1 if row["actual"] == index else 0)
            ) ** 2
            for index in range(3)
        )

        log_loss_total -= math.log(
            max(
                probabilities[row["actual"]],
                EPSILON
            )
        )

    return {
        "accuracy": correct / total,
        "brier": brier_total / total,
        "log_loss": log_loss_total / total,
        "zero_actual_probability_count": zero_count
    }


# ============================================================
# EXPORT
# ============================================================

def export_predictions(rows, parameters):

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with OUTPUT_FILE.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "match_id",
            "kickoff_utc",
            "actual_outcome",
            "rating_difference",
            "elo_home_prob",
            "elo_draw_prob",
            "elo_away_prob",
            "davidson_home_prob",
            "davidson_draw_prob",
            "davidson_away_prob",
            "baseline_home_prob",
            "baseline_draw_prob",
            "baseline_away_prob",
            "data_split"
        ])

        for row in rows:

            davidson = davidson_probabilities(
                row["home_rating"],
                row["away_rating"],
                parameters["log_temperature"],
                parameters["log_nu"]
            )

            split = (
                "TRAIN"
                if row["is_training"]
                else "TEST"
            )

            writer.writerow([
                row["match_id"],
                row["kickoff_utc"],
                row["actual_outcome"],
                round(row["rating_difference"], 10),
                *[round(x, 15) for x in row["elo"]],
                *[round(x, 15) for x in davidson],
                *[round(x, 15) for x in row["baseline"]],
                split
            ])

    print(f"\nPredictions saved: {OUTPUT_FILE}")
    print(f"Rows exported: {len(rows):,}")


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 68)
    print("BUNDESLIGA DAVIDSON THREE-OUTCOME MODEL EXPERIMENT")
    print("=" * 68)

    password = getpass.getpass(
        "\nPostgreSQL password: "
    )

    connection = psycopg2.connect(
        **DB_CONFIG,
        password=password
    )

    try:

        with connection.cursor() as cursor:

            print("\n[1/5] FETCHING MATCHES")

            matches = fetch_matches(cursor)

        print(f"Matches fetched: {len(matches):,}")

        print("\n[2/5] GENERATING WALK-FORWARD ELO DATA")

        rows = generate_walk_forward_data(matches)

        print(f"Predictions generated: {len(rows):,}")

        # Split only at complete kickoff-batch boundaries.
        target = int(len(rows) * TRAIN_RATIO)

        train_end = 0

        for index in range(1, len(rows) + 1):

            if index < len(rows):
                if (
                    rows[index - 1]["batch_number"]
                    == rows[index]["batch_number"]
                ):
                    continue

            train_end = index

            if train_end >= target:
                break

        training_data = rows[:train_end]
        test_data = rows[train_end:]

        if not training_data or not test_data:
            raise ValueError("Invalid chronological split.")

        for row in rows:
            row["is_training"] = (
                row["batch_number"]
                <= training_data[-1]["batch_number"]
            )

        print("\n[3/5] CHRONOLOGICAL SPLIT")

        print(f"Training matches: {len(training_data):,}")
        print(f"Testing matches : {len(test_data):,}")

        print(
            "Training ends   :",
            training_data[-1]["kickoff_utc"]
        )

        print(
            "Testing starts  :",
            test_data[0]["kickoff_utc"]
        )

        print("\n[4/5] FITTING DAVIDSON PARAMETERS")

        parameters = fit_davidson(training_data)

        print(
            f"Temperature : {parameters['temperature']:.8f}"
        )

        print(
            f"Draw nu     : {parameters['nu']:.8f}"
        )

        print(
            "Training NLL:",
            f"{parameters['training_log_loss']:.8f}"
        )

        # Davidson predictions use parameters fitted only
        # on training observations.
        for row in rows:

            row["davidson"] = davidson_probabilities(
                row["home_rating"],
                row["away_rating"],
                parameters["log_temperature"],
                parameters["log_nu"]
            )

        print("\n[5/5] TEST SET EVALUATION")

        for model_name, key in [
            ("ORIGINAL ELO", "elo"),
            ("DAVIDSON", "davidson"),
            ("BASELINE", "baseline")
        ]:

            metrics = calculate_metrics(
                test_data,
                key
            )

            print("\n" + "-" * 48)
            print(model_name)
            print("-" * 48)

            print(
                f"Accuracy : {metrics['accuracy']:.4%}"
            )

            print(
                f"Brier    : {metrics['brier']:.8f}"
            )

            print(
                f"Log Loss : {metrics['log_loss']:.8f}"
            )

            print(
                "Zero actual probabilities:",
                metrics["zero_actual_probability_count"]
            )

        export_predictions(rows, parameters)

        print("\nEXPERIMENT COMPLETED")

    finally:
        connection.close()


if __name__ == "__main__":
    main()

