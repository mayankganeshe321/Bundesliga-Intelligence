import os
import getpass
import numpy as np
import pandas as pd
import psycopg2

PREDICTION_FILE = "reports/calibration/temperature_scaled_predictions.csv"
OUTPUT_DIR = "reports/calibration"
EPSILON = 1e-12

print("=" * 72)
print("BUNDESLIGA SEASON-WISE ROBUSTNESS ANALYSIS")
print("=" * 72)

# 1. Load predictions
df = pd.read_csv(PREDICTION_FILE)

required = [
    "match_id", "actual_outcome",
    "raw_home_prob", "raw_draw_prob", "raw_away_prob",
    "calibrated_home_prob", "calibrated_draw_prob",
    "calibrated_away_prob",
    "baseline_home_prob", "baseline_draw_prob",
    "baseline_away_prob"
]

missing = [c for c in required if c not in df.columns]
if missing:
    raise ValueError(f"Missing columns: {missing}")

if df["match_id"].duplicated().any():
    raise ValueError("Duplicate match IDs in prediction file.")

print(f"\nPredictions loaded: {len(df):,}")

# 2. Fetch season metadata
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

    metadata = pd.read_sql_query(
        query, conn, params=(ids,)
    )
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

if df["season_start_year"].isna().any():
    raise ValueError("Unmapped season metadata detected.")

if len(df) != len(metadata):
    raise ValueError("Prediction and metadata row counts differ.")

df["season_start_year"] = df["season_start_year"].astype(int)

print(f"Matches mapped: {len(df):,}")
print(f"Seasons: {df['season_start_year'].nunique()}")

# 3. Actual outcomes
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
    raise ValueError("Unknown outcome labels.")

actual = actual.to_numpy(dtype=int)
one_hot = np.eye(3)[actual]

# 4. Probabilities
def get_probabilities(prefix):
    columns = [
        f"{prefix}_home_prob",
        f"{prefix}_draw_prob",
        f"{prefix}_away_prob"
    ]

    probs = df[columns].to_numpy(dtype=float)

    if not np.isfinite(probs).all():
        raise ValueError(f"Non-finite probabilities: {prefix}")

    if (probs < 0).any() or (probs > 1).any():
        raise ValueError(f"Invalid probability range: {prefix}")

    probs = np.clip(probs, EPSILON, 1.0)
    probs /= probs.sum(axis=1, keepdims=True)

    return probs

models = {
    "RAW_ELO": get_probabilities("raw"),
    "CALIBRATED_ELO": get_probabilities("calibrated"),
    "BASELINE": get_probabilities("baseline")
}

# 5. Per-match losses
def calculate_losses(probs, actual_values):
    rows = np.arange(len(actual_values))

    log_loss = -np.log(
        probs[rows, actual_values]
    )

    brier = np.sum(
        (probs - np.eye(3)[actual_values]) ** 2,
        axis=1
    )

    return log_loss, brier

all_losses = {
    name: calculate_losses(probs, actual)
    for name, probs in models.items()
}

# 6. Season-wise metrics
season_results = []

for season, group in df.groupby("season_start_year", sort=True):
    indices = group.index.to_numpy()

    # Reset to positional indices, not DataFrame labels.
    indices = np.arange(len(df))[df["season_start_year"].to_numpy() == season]

    for model_name, (log_values, brier_values) in all_losses.items():
        season_results.append({
            "season_start_year": int(season),
            "matches": len(indices),
            "model": model_name,
            "log_loss": float(log_values[indices].mean()),
            "brier_score": float(brier_values[indices].mean())
        })

season_metrics = pd.DataFrame(season_results)

print("\n" + "=" * 72)
print("SEASON-WISE METRICS")
print("=" * 72)

for metric in ["log_loss", "brier_score"]:
    print(f"\n{metric.upper()}")

    pivot = season_metrics.pivot(
        index="season_start_year",
        columns="model",
        values=metric
    )

    print(pivot.round(6).to_string())

# 7. Count season-wise wins
print("\n" + "=" * 72)
print("SEASON-WISE MODEL WINS")
print("=" * 72)

win_rows = []

for metric in ["log_loss", "brier_score"]:
    pivot = season_metrics.pivot(
        index="season_start_year",
        columns="model",
        values=metric
    )

    winners = pivot.idxmin(axis=1)

    print(f"\n{metric.upper()} wins:")
    print(winners.value_counts().to_string())

    for model_name in models:
        win_rows.append({
            "metric": metric,
            "model": model_name,
            "season_wins": int((winners == model_name).sum()),
            "total_seasons": len(winners)
        })

# 8. Leave-One-Season-Out sensitivity
print("\n" + "=" * 72)
print("LEAVE-ONE-SEASON-OUT SENSITIVITY")
print("=" * 72)

season_values = sorted(df["season_start_year"].unique())
loso_results = []

comparisons = [
    ("RAW_ELO", "CALIBRATED_ELO"),
    ("RAW_ELO", "BASELINE")
]

for omitted_season in season_values:
    keep = df["season_start_year"].to_numpy() != omitted_season

    for first, second in comparisons:
        for metric_index, metric_name in [
            (0, "LOG_LOSS"),
            (1, "BRIER")
        ]:
            first_loss = all_losses[first][metric_index][keep]
            second_loss = all_losses[second][metric_index][keep]

            difference = float(
                np.mean(first_loss - second_loss)
            )

            loso_results.append({
                "omitted_season": int(omitted_season),
                "comparison": f"{first}_VS_{second}",
                "metric": metric_name,
                "difference_first_minus_second": difference,
                "remaining_matches": int(keep.sum())
            })

loso = pd.DataFrame(loso_results)

for comparison in [
    "RAW_ELO_VS_CALIBRATED_ELO",
    "RAW_ELO_VS_BASELINE"
]:
    print(f"\n{comparison}")

    subset = loso[loso["comparison"] == comparison]

    for metric in ["LOG_LOSS", "BRIER"]:
        values = subset[subset["metric"] == metric][
            "difference_first_minus_second"
        ]

        positive = int((values > 0).sum())
        negative = int((values < 0).sum())
        zero = int((values == 0).sum())

        print(
            f"{metric}: positive={positive}, "
            f"negative={negative}, zero={zero}, "
            f"range=[{values.min():.6f}, {values.max():.6f}]"
        )

# 9. Save outputs
os.makedirs(OUTPUT_DIR, exist_ok=True)

season_metrics.to_csv(
    f"{OUTPUT_DIR}/season_wise_metrics.csv",
    index=False
)

pd.DataFrame(win_rows).to_csv(
    f"{OUTPUT_DIR}/season_wise_wins.csv",
    index=False
)

loso.to_csv(
    f"{OUTPUT_DIR}/leave_one_season_out.csv",
    index=False
)

print("\n" + "=" * 72)
print("SEASON-WISE ROBUSTNESS ANALYSIS COMPLETED")
print("=" * 72)

print("Saved:")
print(f"{OUTPUT_DIR}/season_wise_metrics.csv")
print(f"{OUTPUT_DIR}/season_wise_wins.csv")
print(f"{OUTPUT_DIR}/leave_one_season_out.csv")
