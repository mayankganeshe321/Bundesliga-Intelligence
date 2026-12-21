import getpass
import os
import numpy as np
import pandas as pd
import psycopg2

INPUT = "reports/calibration/temperature_scaled_predictions.csv"
OUTPUT_DIR = "reports/calibration"
EPSILON = 1e-12

print("=" * 72)
print("BUNDESLIGA LEAGUE-WISE MODEL ROBUSTNESS")
print("=" * 72)

df = pd.read_csv(INPUT)

password = getpass.getpass("PostgreSQL password: ")

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    dbname="bundesliga_intelligence",
    user="postgres",
    password=password
)

try:
    ids = [int(x) for x in df["match_id"]]

    query = """
        SELECT match_id, season_start_year, league_shortcut
        FROM bundesliga.fact_match
        WHERE match_id = ANY(%s);
    """

    metadata = pd.read_sql_query(query, conn, params=(ids,))
finally:
    conn.close()

df["match_id"] = df["match_id"].astype(int)
metadata["match_id"] = metadata["match_id"].astype(int)

df = df.merge(
    metadata,
    on="match_id",
    how="left",
    validate="one_to_one"
)

if df["league_shortcut"].isna().any():
    raise ValueError("Missing league metadata.")

if len(df) != len(metadata):
    raise ValueError("Metadata row count mismatch.")

print(f"\nMatches mapped: {len(df):,}")
print("\nLeague distribution:")
print(df["league_shortcut"].value_counts().to_string())

outcome_map = {
    "HOME_WIN": 0,
    "DRAW": 1,
    "AWAY_WIN": 2
}

actual = (
    df["actual_outcome"]
    .astype(str).str.upper().str.strip()
    .map(outcome_map)
)

if actual.isna().any():
    raise ValueError("Unknown actual outcome.")

actual = actual.to_numpy(dtype=int)
one_hot = np.eye(3)[actual]

def get_probs(prefix):
    cols = [
        f"{prefix}_home_prob",
        f"{prefix}_draw_prob",
        f"{prefix}_away_prob"
    ]

    probs = df[cols].to_numpy(dtype=float)

    if not np.isfinite(probs).all():
        raise ValueError(f"Invalid probabilities: {prefix}")

    if (probs < 0).any() or (probs > 1).any():
        raise ValueError(f"Out-of-range probabilities: {prefix}")

    probs = np.clip(probs, EPSILON, 1.0)
    probs /= probs.sum(axis=1, keepdims=True)

    return probs

models = {
    "RAW_ELO": get_probs("raw"),
    "CALIBRATED_ELO": get_probs("calibrated"),
    "BASELINE": get_probs("baseline")
}

def calculate_losses(probs):
    selected = probs[np.arange(len(actual)), actual]
    log_loss = -np.log(selected)
    brier = np.sum((probs - one_hot) ** 2, axis=1)
    return log_loss, brier

losses = {
    name: calculate_losses(probs)
    for name, probs in models.items()
}

overall_rows = []

for league in sorted(df["league_shortcut"].unique()):
    indices = np.flatnonzero(
        df["league_shortcut"].to_numpy() == league
    )

    for model_name, (log_values, brier_values) in losses.items():
        overall_rows.append({
            "league": league,
            "matches": len(indices),
            "model": model_name,
            "log_loss": float(log_values[indices].mean()),
            "brier_score": float(brier_values[indices].mean())
        })

overall = pd.DataFrame(overall_rows)

print("\n" + "=" * 72)
print("OVERALL LEAGUE-WISE METRICS")
print("=" * 72)

for metric in ["log_loss", "brier_score"]:
    print(f"\n{metric.upper()}")
    pivot = overall.pivot(
        index="league",
        columns="model",
        values=metric
    )
    print(pivot.round(6).to_string())

season_rows = []

for (league, season), group in df.groupby(
    ["league_shortcut", "season_start_year"]
):
    mask = (
        (df["league_shortcut"].to_numpy() == league) &
        (df["season_start_year"].to_numpy() == season)
    )

    indices = np.flatnonzero(mask)

    for model_name, (log_values, brier_values) in losses.items():
        season_rows.append({
            "league": league,
            "season_start_year": int(season),
            "matches": len(indices),
            "model": model_name,
            "log_loss": float(log_values[indices].mean()),
            "brier_score": float(brier_values[indices].mean())
        })

season_metrics = pd.DataFrame(season_rows)

print("\n" + "=" * 72)
print("LEAGUE-SEASON METRICS")
print("=" * 72)

for league in sorted(df["league_shortcut"].unique()):
    print(f"\nLEAGUE: {league}")
    subset = season_metrics[season_metrics["league"] == league]

    for metric in ["log_loss", "brier_score"]:
        print(f"\n{metric.upper()}")
        pivot = subset.pivot(
            index="season_start_year",
            columns="model",
            values=metric
        )
        print(pivot.round(6).to_string())

comparison_rows = []

for league in sorted(df["league_shortcut"].unique()):
    indices = np.flatnonzero(
        df["league_shortcut"].to_numpy() == league
    )

    for first, second in [
        ("RAW_ELO", "CALIBRATED_ELO"),
        ("RAW_ELO", "BASELINE")
    ]:
        for metric_index, metric_name in [
            (0, "LOG_LOSS"),
            (1, "BRIER")
        ]:
            difference = (
                losses[first][metric_index][indices] -
                losses[second][metric_index][indices]
            )

            comparison_rows.append({
                "league": league,
                "comparison": f"{first}_VS_{second}",
                "metric": metric_name,
                "matches": len(indices),
                "difference_first_minus_second": float(
                    difference.mean()
                ),
                "median_difference": float(
                    np.median(difference)
                ),
                "std_difference": float(
                    np.std(difference, ddof=1)
                )
            })

comparison_df = pd.DataFrame(comparison_rows)

print("\n" + "=" * 72)
print("PAIRED MODEL COMPARISONS BY LEAGUE")
print("=" * 72)
print(comparison_df.round(6).to_string(index=False))

os.makedirs(OUTPUT_DIR, exist_ok=True)

overall.to_csv(
    f"{OUTPUT_DIR}/league_overall_metrics.csv",
    index=False
)

season_metrics.to_csv(
    f"{OUTPUT_DIR}/league_season_metrics.csv",
    index=False
)

comparison_df.to_csv(
    f"{OUTPUT_DIR}/league_model_comparisons.csv",
    index=False
)

print("\n" + "=" * 72)
print("LEAGUE-WISE ANALYSIS COMPLETED")
print("=" * 72)
print(f"Saved files in: {OUTPUT_DIR}")
