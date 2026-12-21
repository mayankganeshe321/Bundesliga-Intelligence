import numpy as np
import pandas as pd

PREDICTION_FILE = "reports/calibration/three_outcome_test_predictions.csv"
CALIBRATION_FILE = "reports/calibration/three_outcome_calibration.csv"

df = pd.read_csv(PREDICTION_FILE)
cal = pd.read_csv(CALIBRATION_FILE)

elo_cols = [
    "elo_home_probability",
    "elo_draw_probability",
    "elo_away_probability",
]

baseline_cols = [
    "baseline_home_probability",
    "baseline_draw_probability",
    "baseline_away_probability",
]

print("\n========== PROBABILITY INTEGRITY ==========")

for name, columns in [
    ("ELO", elo_cols),
    ("BASELINE", baseline_cols),
]:
    probabilities = df[columns].to_numpy(dtype=float)
    sums = probabilities.sum(axis=1)

    print(f"\n{name}")
    print("Minimum probability:", probabilities.min())
    print("Maximum probability:", probabilities.max())
    print("Maximum sum deviation:", np.max(np.abs(sums - 1)))
    print("Invalid probability rows:", int(
        np.any(
            (probabilities < 0) | (probabilities > 1),
            axis=1,
        ).sum()
    ))

    assert np.all(np.isfinite(probabilities))
    assert np.all(probabilities >= 0)
    assert np.all(probabilities <= 1)
    assert np.allclose(sums, 1.0, atol=1e-10)

print("\n========== PERFORMANCE BY LEAGUE ==========")

for league, group in df.groupby("league_shortcut"):
    elo = group[elo_cols].to_numpy(dtype=float)
    baseline = group[baseline_cols].to_numpy(dtype=float)
    outcomes = np.eye(3)[group["actual"].to_numpy(dtype=int)]

    elo_brier = np.mean(
        np.sum((elo - outcomes) ** 2, axis=1)
    )

    baseline_brier = np.mean(
        np.sum((baseline - outcomes) ** 2, axis=1)
    )

    print(
        f"{league}: matches={len(group)}, "
        f"ELO_Brier={elo_brier:.6f}, "
        f"Baseline_Brier={baseline_brier:.6f}"
    )

print("\n========== PERFORMANCE BY TEST SEASON ==========")

for season, group in df.groupby("season_start_year"):
    elo = group[elo_cols].to_numpy(dtype=float)
    baseline = group[baseline_cols].to_numpy(dtype=float)
    outcomes = np.eye(3)[group["actual"].to_numpy(dtype=int)]

    elo_brier = np.mean(
        np.sum((elo - outcomes) ** 2, axis=1)
    )

    baseline_brier = np.mean(
        np.sum((baseline - outcomes) ** 2, axis=1)
    )

    print(
        f"{season}: matches={len(group)}, "
        f"ELO={elo_brier:.6f}, "
        f"Baseline={baseline_brier:.6f}"
    )

print("\n========== CALIBRATION ERROR ==========")

for model, group in cal.groupby("model"):
    total_weight = group["matches"].sum()

    weighted_error = (
        (
            group["mean_predicted_probability"]
            - group["observed_frequency"]
        ).abs()
        * group["matches"]
    ).sum() / total_weight

    print(
        f"{model}: weighted calibration error="
        f"{weighted_error:.6f}"
    )

print("\n========== FINAL AUDIT ==========")
print("Prediction rows:", len(df))
print("Calibration rows:", len(cal))
print("Probability integrity: PASSED")
print("Calibration audit: COMPLETED")
