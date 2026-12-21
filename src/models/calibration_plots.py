import csv
from pathlib import Path

import matplotlib.pyplot as plt

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    PROJECT_ROOT
    / "reports"
    / "calibration"
    / "calibration_bins.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "reports"
    / "calibration"
    / "reliability_diagrams"
)

OUTCOMES = ["home", "draw", "away"]
MODELS = ["ELO", "BASELINE"]


def load_data():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(INPUT_FILE)

    with INPUT_FILE.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        return list(csv.DictReader(file))


def plot_reliability(data, model, outcome):
    selected = [
        row for row in data
        if row["model"] == model
        and row["outcome"] == outcome
    ]

    if not selected:
        print(f"Skipping {model} {outcome}: no data")
        return

    predicted = [
        float(row["mean_predicted_probability"])
        for row in selected
    ]

    observed = [
        float(row["observed_frequency"])
        for row in selected
    ]

    counts = [
        int(row["sample_count"])
        for row in selected
    ]

    fig, ax = plt.subplots(figsize=(8, 7))

    ax.plot(
        [0, 1],
        [0, 1],
        linestyle="--",
        label="Perfect calibration"
    )

    ax.plot(
        predicted,
        observed,
        marker="o",
        linewidth=2,
        markersize=7,
        label=f"{model} observed calibration"
    )

    for x, y, count in zip(predicted, observed, counts):
        ax.annotate(
            f"n={count}",
            (x, y),
            xytext=(5, 8),
            textcoords="offset points",
            fontsize=8
        )

    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("Mean predicted probability")
    ax.set_ylabel("Observed event frequency")
    ax.set_title(
        f"{model} - {outcome.upper()} Reliability Diagram"
    )

    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()

    output_file = (
        OUTPUT_DIR
        / f"{model.lower()}_{outcome}_reliability.png"
    )

    fig.savefig(output_file, dpi=200)
    plt.close(fig)

    print(f"Saved: {output_file}")


def main():
    print("=" * 65)
    print("BUNDESLIGA RELIABILITY DIAGRAM GENERATOR")
    print("=" * 65)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    data = load_data()

    print(f"\nCalibration bins loaded: {len(data)}")

    for model in MODELS:
        for outcome in OUTCOMES:
            plot_reliability(data, model, outcome)

    print("\nRELIABILITY DIAGRAM GENERATION COMPLETED")


if __name__ == "__main__":
    main()
