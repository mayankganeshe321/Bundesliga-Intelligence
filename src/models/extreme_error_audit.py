import getpass
import os
import numpy as np
import pandas as pd
import psycopg2

INPUT = "reports/calibration/temperature_scaled_predictions.csv"
OUTPUT_DIR = "reports/calibration"
EPSILON = 1e-12

print("=" * 72)
print("BUNDESLIGA EXTREME PREDICTION ERROR AUDIT")
print("=" * 72)

df = pd.read_csv(INPUT)
df["match_id"] = df["match_id"].astype(int)

password = getpass.getpass("PostgreSQL password: ")

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    dbname="bundesliga_intelligence",
    user="postgres",
    password=password
)

try:
    ids = df["match_id"].tolist()

    query = """
        SELECT
            match_id,
            season_start_year,
            league_shortcut,
            home_team_id,
            away_team_id,
            home_goals_ft,
            away_goals_ft
        FROM bundesliga.fact_match
        WHERE match_id = ANY(%s);
    """

    metadata = pd.read_sql_query(query, conn, params=(ids,))
finally:
    conn.close()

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
    raise ValueError("Prediction and metadata row counts differ.")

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
    raise ValueError("Unknown actual outcomes.")

actual = actual.to_numpy(dtype=int)
row_index = np.arange(len(df))

def get_probs(prefix):
    cols = [
        f"{prefix}_home_prob",
        f"{prefix}_draw_prob",
        f"{prefix}_away_prob"
    ]

    p = df[cols].to_numpy(dtype=float)

    if not np.isfinite(p).all():
        raise ValueError(f"Invalid probabilities: {prefix}")

    if (p < 0).any() or (p > 1).any():
        raise ValueError(f"Out-of-range probabilities: {prefix}")

    p = np.clip(p, EPSILON, 1.0)
    p /= p.sum(axis=1, keepdims=True)

    return p

models = {
    "RAW_ELO": get_probs("raw"),
    "CALIBRATED_ELO": get_probs("calibrated"),
    "BASELINE": get_probs("baseline")
}

def get_losses(probs):
    return -np.log(probs[row_index, actual])

losses = {
    name: get_losses(probs)
    for name, probs in models.items()
}

raw_original = df[
    ["raw_home_prob", "raw_draw_prob", "raw_away_prob"]
].to_numpy(dtype=float)

cal_original = df[
    ["calibrated_home_prob", "calibrated_draw_prob",
     "calibrated_away_prob"]
].to_numpy(dtype=float)

base_original = df[
    ["baseline_home_prob", "baseline_draw_prob", "baseline_away_prob"]
].to_numpy(dtype=float)

raw_selected = raw_original[row_index, actual]
cal_selected = cal_original[row_index, actual]
base_selected = base_original[row_index, actual]

df["raw_actual_probability"] = raw_selected
df["calibrated_actual_probability"] = cal_selected
df["baseline_actual_probability"] = base_selected

df["raw_log_loss"] = losses["RAW_ELO"]
df["calibrated_log_loss"] = losses["CALIBRATED_ELO"]
df["baseline_log_loss"] = losses["BASELINE"]

df["raw_minus_calibrated_log_loss"] = (
    df["raw_log_loss"] - df["calibrated_log_loss"]
)

df["raw_minus_baseline_log_loss"] = (
    df["raw_log_loss"] - df["baseline_log_loss"]
)

df["raw_near_zero_actual_probability"] = raw_selected <= 1e-10
df["calibrated_near_zero_actual_probability"] = cal_selected <= 1e-10
df["baseline_near_zero_actual_probability"] = base_selected <= 1e-10

summary_rows = []

for league, group in df.groupby("league_shortcut"):
    print("\n" + "=" * 72)
    print(f"LEAGUE: {league.upper()}")
    print("=" * 72)

    for column, label in [
        ("raw_minus_calibrated_log_loss", "RAW VS CALIBRATED"),
        ("raw_minus_baseline_log_loss", "RAW VS BASELINE")
    ]:
        values = group[column].to_numpy()

        positive = int((values > 0).sum())
        negative = int((values < 0).sum())
        tied = int((values == 0).sum())

        print(f"\n{label}")
        print(f"Mean: {np.mean(values):+.9f}")
        print(f"Median: {np.median(values):+.9f}")
        print(f"Positive: {positive}")
        print(f"Negative: {negative}")
        print(f"Ties: {tied}")
        print(f"10th percentile: {np.percentile(values, 10):+.9f}")
        print(f"90th percentile: {np.percentile(values, 90):+.9f}")
        print(f"Minimum: {np.min(values):+.9f}")
        print(f"Maximum: {np.max(values):+.9f}")

        summary_rows.append({
            "league": league,
            "comparison": label,
            "matches": len(values),
            "mean_difference": float(np.mean(values)),
            "median_difference": float(np.median(values)),
            "positive_matches": positive,
            "negative_matches": negative,
            "ties": tied,
            "p10": float(np.percentile(values, 10)),
            "p90": float(np.percentile(values, 90)),
            "minimum": float(np.min(values)),
            "maximum": float(np.max(values))
        })

    print("\nNear-zero actual outcome probabilities:")
    print("Raw Elo:", int(group["raw_near_zero_actual_probability"].sum()))
    print("Calibrated Elo:", int(group["calibrated_near_zero_actual_probability"].sum()))
    print("Baseline:", int(group["baseline_near_zero_actual_probability"].sum()))

columns = [
    "match_id", "season_start_year", "league_shortcut",
    "home_team_id", "away_team_id",
    "home_goals_ft", "away_goals_ft",
    "actual_outcome",
    "raw_actual_probability",
    "calibrated_actual_probability",
    "raw_log_loss",
    "calibrated_log_loss",
    "raw_minus_calibrated_log_loss"
]

print("\n" + "=" * 72)
print("TOP 10 MATCHES: RAW ELO VS CALIBRATED ELO")
print("=" * 72)

top10 = df.nlargest(10, "raw_minus_calibrated_log_loss")[columns]
print(top10.to_string(index=False))

print("\n" + "=" * 72)
print("TOP 10 RAW ELO LOG LOSS ERRORS")
print("=" * 72)

raw_top10 = df.nlargest(10, "raw_log_loss")[columns]
print(raw_top10.to_string(index=False))

os.makedirs(OUTPUT_DIR, exist_ok=True)

pd.DataFrame(summary_rows).to_csv(
    f"{OUTPUT_DIR}/extreme_error_summary.csv", index=False
)

top10.to_csv(
    f"{OUTPUT_DIR}/top_calibration_improvement_matches.csv", index=False
)

raw_top10.to_csv(
    f"{OUTPUT_DIR}/top_raw_elo_errors.csv", index=False
)

print("\n" + "=" * 72)
print("EXTREME ERROR AUDIT COMPLETED")
print("=" * 72)
print(f"Saved files in: {OUTPUT_DIR}")
