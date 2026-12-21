import csv
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]

INPUT = (
    ROOT / "reports" / "calibration"
    / "temperature_scaled_predictions.csv"
)

OUTPUT = (
    ROOT / "reports" / "calibration"
    / "bootstrap_comparison.csv"
)

BOOTSTRAPS = 5000
RANDOM_SEED = 42


def load_data():
    with INPUT.open("r", encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    actual_map = {
        "HOME_WIN": 0,
        "DRAW": 1,
        "AWAY_WIN": 2
    }

    actual = np.array([
        actual_map[row["actual_outcome"]]
        for row in rows
    ])

    def get_probs(prefix):
        columns = [
            f"{prefix}_home_prob",
            f"{prefix}_draw_prob",
            f"{prefix}_away_prob"
        ]

        return np.array([
            [float(row[c]) for c in columns]
            for row in rows
        ])

    return (
        actual,
        get_probs("raw"),
        get_probs("calibrated"),
        get_probs("baseline")
    )


def sample_losses(actual, probabilities):
    probabilities = np.clip(probabilities, 1e-12, 1)
    probabilities /= probabilities.sum(axis=1, keepdims=True)

    one_hot = np.eye(3)[actual]

    log_losses = -np.log(
        probabilities[np.arange(len(actual)), actual]
    )

    brier_losses = np.sum(
        (probabilities - one_hot) ** 2,
        axis=1
    )

    return log_losses, brier_losses


def bootstrap_difference(
    actual,
    first_probabilities,
    second_probabilities,
    rng
):
    first_log, first_brier = sample_losses(
        actual, first_probabilities
    )

    second_log, second_brier = sample_losses(
        actual, second_probabilities
    )

    # Positive difference means the second model is better.
    log_difference = first_log - second_log
    brier_difference = first_brier - second_brier

    observed_log = log_difference.mean()
    observed_brier = brier_difference.mean()

    n = len(actual)

    log_samples = np.empty(BOOTSTRAPS)
    brier_samples = np.empty(BOOTSTRAPS)

    for i in range(BOOTSTRAPS):
        indices = rng.integers(0, n, size=n)

        log_samples[i] = log_difference[indices].mean()
        brier_samples[i] = brier_difference[indices].mean()

    return {
        "log": observed_log,
        "log_low": np.percentile(log_samples, 2.5),
        "log_high": np.percentile(log_samples, 97.5),
        "brier": observed_brier,
        "brier_low": np.percentile(brier_samples, 2.5),
        "brier_high": np.percentile(brier_samples, 97.5)
    }


def interpret(low, high):
    if low > 0:
        return "Second model significantly better"
    elif high < 0:
        return "Second model significantly worse"
    return "No conclusive difference"


def main():
    print("=" * 65)
    print("BUNDESLIGA PAIRED BOOTSTRAP MODEL COMPARISON")
    print("=" * 65)

    actual, raw, calibrated, baseline = load_data()

    rng = np.random.default_rng(RANDOM_SEED)

    comparisons = {
        "RAW_ELO vs CALIBRATED_ELO": (raw, calibrated),
        "RAW_ELO vs BASELINE": (raw, baseline)
    }

    output_rows = []

    print(f"\nTest matches: {len(actual):,}")
    print(f"Bootstrap iterations: {BOOTSTRAPS:,}")

    for name, (first, second) in comparisons.items():
        result = bootstrap_difference(
            actual, first, second, rng
        )

        print("\n" + "=" * 55)
        print(name)
        print("=" * 55)

        print(
            f"Log Loss improvement: {result['log']:.6f}"
        )
        print(
            f"95% CI: [{result['log_low']:.6f}, "
            f"{result['log_high']:.6f}]"
        )
        print(
            "Log Loss: "
            + interpret(result["log_low"], result["log_high"])
        )

        print(
            f"\nBrier improvement: {result['brier']:.6f}"
        )
        print(
            f"95% CI: [{result['brier_low']:.6f}, "
            f"{result['brier_high']:.6f}]"
        )
        print(
            "Brier: "
            + interpret(result["brier_low"], result["brier_high"])
        )

        output_rows.append({
            "comparison": name,
            **result,
            "log_interpretation": interpret(
                result["log_low"], result["log_high"]
            ),
            "brier_interpretation": interpret(
                result["brier_low"], result["brier_high"]
            )
        })

    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(output_rows[0].keys())
        )
        writer.writeheader()
        writer.writerows(output_rows)

    print(f"\nResults saved: {OUTPUT}")
    print("\nBOOTSTRAP ANALYSIS COMPLETED")


if __name__ == "__main__":
    main()
