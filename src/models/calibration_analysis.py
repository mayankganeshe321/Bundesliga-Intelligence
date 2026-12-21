import csv
import math
from pathlib import Path
from collections import defaultdict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "elo_backtest_predictions.csv"
)

OUTPUT_DIR = PROJECT_ROOT / "reports" / "calibration"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

NUM_BINS = 10

MODELS = {
    "ELO": {
        "home": "elo_home_prob",
        "draw": "elo_draw_prob",
        "away": "elo_away_prob",
    },
    "BASELINE": {
        "home": "baseline_home_prob",
        "draw": "baseline_draw_prob",
        "away": "baseline_away_prob",
    },
}

OUTCOMES = ["home", "draw", "away"]


def load_predictions():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Prediction CSV not found: {INPUT_FILE}"
        )

    with INPUT_FILE.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        rows = list(csv.DictReader(file))

    if not rows:
        raise ValueError("Prediction CSV is empty.")

    required_columns = {
        "actual_outcome",
        *[
            column
            for model in MODELS.values()
            for column in model.values()
        ],
    }

    missing = required_columns - set(rows[0].keys())

    if missing:
        raise ValueError(
            f"Missing CSV columns: {sorted(missing)}"
        )

    valid_rows = []

    for row in rows:
        if row["actual_outcome"] not in {
            "HOME_WIN", "DRAW", "AWAY_WIN"
        }:
            raise ValueError(
                f"Unexpected outcome: {row['actual_outcome']}"
            )

        for model in MODELS.values():
            probabilities = [
                float(row[model[outcome]])
                for outcome in OUTCOMES
            ]

            if any(
                not math.isfinite(p) or p < 0 or p > 1
                for p in probabilities
            ):
                raise ValueError(
                    f"Invalid probability in match {row.get('match_id')}"
                )

            if not math.isclose(
                sum(probabilities), 1.0, abs_tol=1e-6
            ):
                raise ValueError(
                    f"Probabilities do not sum to 1 "
                    f"in match {row.get('match_id')}"
                )

        valid_rows.append(row)

    return valid_rows


def calculate_ece(rows, probability_column, actual_outcome):
    bins = [
        {
            "count": 0,
            "probability_sum": 0.0,
            "actual_sum": 0
        }
        for _ in range(NUM_BINS)
    ]

    for row in rows:
        probability = float(row[probability_column])

        actual = int(row["actual_outcome"] == actual_outcome)

        bin_index = min(
            int(probability * NUM_BINS),
            NUM_BINS - 1
        )

        bins[bin_index]["count"] += 1
        bins[bin_index]["probability_sum"] += probability
        bins[bin_index]["actual_sum"] += actual

    total = len(rows)
    ece = 0.0
    bin_results = []

    for index, bucket in enumerate(bins):
        count = bucket["count"]

        if count == 0:
            continue

        mean_probability = bucket["probability_sum"] / count
        observed_frequency = bucket["actual_sum"] / count

        ece += (
            count / total
        ) * abs(mean_probability - observed_frequency)

        bin_results.append({
            "bin": index + 1,
            "lower": index / NUM_BINS,
            "upper": (index + 1) / NUM_BINS,
            "count": count,
            "mean_probability": mean_probability,
            "observed_frequency": observed_frequency,
            "absolute_gap": abs(
                mean_probability - observed_frequency
            )
        })

    return ece, bin_results


def calculate_class_metrics(rows, probability_column, actual_outcome):
    brier = sum(
        (
            float(row[probability_column])
            - int(row["actual_outcome"] == actual_outcome)
        ) ** 2
        for row in rows
    ) / len(rows)

    ece, bins = calculate_ece(
        rows,
        probability_column,
        actual_outcome
    )

    return brier, ece, bins


def analyse_model(rows, model_name, columns):
    print("\n" + "=" * 55)
    print(f"{model_name} MODEL")
    print("=" * 55)

    all_results = {}

    for outcome in OUTCOMES:
        actual_outcome = {
            "home": "HOME_WIN",
            "draw": "DRAW",
            "away": "AWAY_WIN"
        }[outcome]

        brier, ece, bins = calculate_class_metrics(
            rows,
            columns[outcome],
            actual_outcome
        )

        all_results[outcome] = {
            "brier": brier,
            "ece": ece,
            "bins": bins
        }

        print(f"\n{outcome.upper()} CALIBRATION")
        print(f"Brier Score : {brier:.6f}")
        print(f"ECE         : {ece:.6f}")

        print(
            f"{'Bin':<8}{'Count':<10}"
            f"{'Predicted':<15}{'Observed':<15}{'Gap':<12}"
        )

        for bucket in bins:
            print(
                f"{bucket['bin']:<8}"
                f"{bucket['count']:<10}"
                f"{bucket['mean_probability']:<15.4f}"
                f"{bucket['observed_frequency']:<15.4f}"
                f"{bucket['absolute_gap']:<12.4f}"
            )

    return all_results


def export_results(all_results):
    output_file = OUTPUT_DIR / "calibration_bins.csv"

    with output_file.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:
        writer = csv.writer(file)

        writer.writerow([
            "model",
            "outcome",
            "brier_score",
            "ece",
            "bin",
            "lower_bound",
            "upper_bound",
            "sample_count",
            "mean_predicted_probability",
            "observed_frequency",
            "absolute_gap"
        ])

        for model_name, outcomes in all_results.items():
            for outcome, metrics in outcomes.items():
                for bucket in metrics["bins"]:
                    writer.writerow([
                        model_name,
                        outcome,
                        metrics["brier"],
                        metrics["ece"],
                        bucket["bin"],
                        bucket["lower"],
                        bucket["upper"],
                        bucket["count"],
                        bucket["mean_probability"],
                        bucket["observed_frequency"],
                        bucket["absolute_gap"]
                    ])

    print(f"\nCalibration results saved: {output_file}")


def main():
    print("=" * 65)
    print("BUNDESLIGA PROBABILITY CALIBRATION ANALYSIS")
    print("=" * 65)

    rows = load_predictions()

    print(f"\nRecords loaded: {len(rows):,}")

    all_results = {}

    for model_name, columns in MODELS.items():
        all_results[model_name] = analyse_model(
            rows,
            model_name,
            columns
        )

    export_results(all_results)

    print("\n" + "=" * 65)
    print("PROBABILITY CALIBRATION ANALYSIS COMPLETED")
    print("=" * 65)


if __name__ == "__main__":
    main()




