from pathlib import Path
import numpy as np
import pandas as pd

INPUT = Path("reports/calibration/season_wise_metrics.csv")
OUTPUT = Path("reports/calibration/season_effect_analysis.csv")

print("=" * 72)
print("BUNDESLIGA SEASON EFFECT ANALYSIS")
print("=" * 72)

df = pd.read_csv(INPUT)

required = {
    "season_start_year",
    "model",
    "log_loss",
    "brier_score"
}

missing = required - set(df.columns)
if missing:
    raise ValueError(f"Missing columns: {sorted(missing)}")

if df.duplicated(["season_start_year", "model"]).any():
    raise ValueError("Duplicate season-model combinations found.")

models = {"RAW_ELO", "CALIBRATED_ELO", "BASELINE"}

if set(df["model"].unique()) != models:
    raise ValueError("Unexpected model names in input.")

results = []

comparisons = [
    ("RAW_ELO", "CALIBRATED_ELO"),
    ("RAW_ELO", "BASELINE")
]

for metric in ["log_loss", "brier_score"]:

    pivot = df.pivot(
        index="season_start_year",
        columns="model",
        values=metric
    )

    if pivot.isna().any().any():
        raise ValueError(f"Missing seasonal values for {metric}.")

    for first, second in comparisons:

        # Positive means second model has lower loss.
        differences = pivot[first] - pivot[second]

        mean_diff = float(differences.mean())
        median_diff = float(differences.median())
        std_diff = float(differences.std(ddof=1))

        best_season = int(differences.idxmax())
        worst_season = int(differences.idxmin())

        positive = int((differences > 0).sum())
        negative = int((differences < 0).sum())
        tied = int((differences == 0).sum())

        print("\n" + "-" * 72)
        print(f"{first} VS {second} | {metric.upper()}")
        print("-" * 72)

        print("\nSeason-wise difference (first minus second):")

        for season, value in differences.items():
            print(f"{int(season)}: {value:+.9f}")

        print(f"\nMean difference:   {mean_diff:+.9f}")
        print(f"Median difference: {median_diff:+.9f}")
        print(f"Std deviation:     {std_diff:.9f}")

        print(f"Second model better: {positive}/{len(differences)} seasons")
        print(f"First model better:  {negative}/{len(differences)} seasons")
        print(f"Ties:                {tied}")

        print(
            f"Best season for second model: {best_season} "
            f"({differences.loc[best_season]:+.9f})"
        )

        print(
            f"Worst season for second model: {worst_season} "
            f"({differences.loc[worst_season]:+.9f})"
        )

        results.append({
            "metric": metric.upper(),
            "comparison": f"{first}_VS_{second}",
            "seasons": len(differences),
            "mean_difference_first_minus_second": mean_diff,
            "median_difference_first_minus_second": median_diff,
            "std_difference": std_diff,
            "second_model_better_seasons": positive,
            "first_model_better_seasons": negative,
            "ties": tied,
            "best_season_for_second": best_season,
            "best_difference": float(differences.max()),
            "worst_season_for_second": worst_season,
            "worst_difference": float(differences.min())
        })

    print()

result_df = pd.DataFrame(results)
result_df.to_csv(OUTPUT, index=False)

print("=" * 72)
print("SEASON EFFECT ANALYSIS COMPLETED")
print("=" * 72)
print(f"Results saved: {OUTPUT}")

print("\nImportant: These are descriptive seasonal statistics.")
print("Five seasons are not enough for strong asymptotic inference.")
