import csv
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]

INPUT = ROOT / "data" / "processed" / "elo_backtest_predictions.csv"
OUTPUT_DIR = ROOT / "reports" / "calibration"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

TRAIN_RATIO = 0.70
EPSILON = 1e-12


def load_data():
    with INPUT.open("r", encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    if len(rows) < 100:
        raise ValueError("Insufficient prediction records.")

    actual_map = {
        "HOME_WIN": 0,
        "DRAW": 1,
        "AWAY_WIN": 2
    }

    actual = np.array([
        actual_map[row["actual_outcome"]]
        for row in rows
    ])

    def probabilities(prefix):
        columns = [
            f"{prefix}_home_prob",
            f"{prefix}_draw_prob",
            f"{prefix}_away_prob"
        ]

        return np.array([
            [float(row[column]) for column in columns]
            for row in rows
        ], dtype=float)

    return (
        rows,
        actual,
        probabilities("elo"),
        probabilities("baseline")
    )


def normalize(probabilities):
    probabilities = np.clip(probabilities, EPSILON, 1.0)
    return probabilities / probabilities.sum(axis=1, keepdims=True)


def log_loss(actual, probabilities):
    probabilities = normalize(probabilities)

    return -np.mean(
        np.log(probabilities[np.arange(len(actual)), actual])
    )


def brier_score(actual, probabilities):
    probabilities = normalize(probabilities)

    one_hot = np.eye(3)[actual]

    return np.mean(np.sum((probabilities - one_hot) ** 2, axis=1))


def accuracy(actual, probabilities):
    return np.mean(
        np.argmax(probabilities, axis=1) == actual
    )


def temperature_scale(probabilities, temperature):
    probabilities = normalize(probabilities)

    logits = np.log(probabilities) / temperature

    logits -= np.max(logits, axis=1, keepdims=True)

    exponentials = np.exp(logits)

    return exponentials / exponentials.sum(
        axis=1,
        keepdims=True
    )


def fit_temperature(actual, probabilities):
    # Golden-section search minimizes training log loss.
    lower = 0.05
    upper = 10.0
    ratio = (math.sqrt(5) - 1) / 2

    def objective(temperature):
        calibrated = temperature_scale(
            probabilities,
            temperature
        )
        return log_loss(actual, calibrated)

    x1 = upper - ratio * (upper - lower)
    x2 = lower + ratio * (upper - lower)

    f1 = objective(x1)
    f2 = objective(x2)

    for _ in range(150):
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

    temperature = (lower + upper) / 2

    return temperature, objective(temperature)


def classwise_ece(actual, probabilities, bins=10):
    results = []

    for class_index, class_name in enumerate(
        ["HOME", "DRAW", "AWAY"]
    ):
        predicted = probabilities[:, class_index]
        observed = (actual == class_index).astype(int)

        ece = 0.0

        for bin_index in range(bins):
            lower = bin_index / bins
            upper = (bin_index + 1) / bins

            if bin_index == bins - 1:
                mask = (predicted >= lower) & (predicted <= upper)
            else:
                mask = (predicted >= lower) & (predicted < upper)

            count = int(mask.sum())

            if count == 0:
                continue

            predicted_mean = float(predicted[mask].mean())
            observed_mean = float(observed[mask].mean())

            ece += (
                count / len(actual)
            ) * abs(predicted_mean - observed_mean)

        results.append((class_name, ece))

    return results


def report(name, actual, probabilities):
    print(f"\n{name}")
    print("-" * 45)

    print(f"Accuracy  : {accuracy(actual, probabilities):.4%}")
    print(f"Brier     : {brier_score(actual, probabilities):.6f}")
    print(f"Log Loss  : {log_loss(actual, probabilities):.6f}")

    for outcome, ece in classwise_ece(actual, probabilities):
        print(f"{outcome:<10} ECE: {ece:.6f}")


def main():
    print("=" * 65)
    print("BUNDESLIGA TEMPORAL PROBABILITY RECALIBRATION")
    print("=" * 65)

    rows, actual, elo, baseline = load_data()

    total = len(rows)
    split = int(total * TRAIN_RATIO)

    train_actual = actual[:split]
    test_actual = actual[split:]

    train_elo = elo[:split]
    test_elo = elo[split:]
    test_baseline = baseline[split:]

    print(f"\nTotal matches : {total:,}")
    print(f"Training      : {len(train_actual):,}")
    print(f"Unseen test   : {len(test_actual):,}")

    temperature, training_loss = fit_temperature(
        train_actual,
        train_elo
    )

    calibrated_test = temperature_scale(
        test_elo,
        temperature
    )

    print("\nCALIBRATION FIT")
    print(f"Temperature       : {temperature:.6f}")
    print(f"Training log loss : {training_loss:.6f}")

    report("RAW ELO - UNSEEN TEST", test_actual, test_elo)

    report(
        "CALIBRATED ELO - UNSEEN TEST",
        test_actual,
        calibrated_test
    )

    report(
        "HISTORICAL BASELINE - UNSEEN TEST",
        test_actual,
        test_baseline
    )

    output_file = OUTPUT_DIR / "temperature_scaled_predictions.csv"

    with output_file.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        writer = csv.writer(file)

        writer.writerow([
            "match_id",
            "kickoff_utc",
            "actual_outcome",
            "raw_home_prob",
            "raw_draw_prob",
            "raw_away_prob",
            "calibrated_home_prob",
            "calibrated_draw_prob",
            "calibrated_away_prob",
            "baseline_home_prob",
            "baseline_draw_prob",
            "baseline_away_prob"
        ])

        for index in range(split, total):
            row = rows[index]

            writer.writerow([
                row["match_id"],
                row["kickoff_utc"],
                row["actual_outcome"],
                *elo[index].tolist(),
                *calibrated_test[index - split].tolist(),
                *baseline[index].tolist()
            ])

    print(f"\nTest predictions saved: {output_file}")
    print("\nTEMPORAL RECALIBRATION COMPLETED")


if __name__ == "__main__":
    main()
