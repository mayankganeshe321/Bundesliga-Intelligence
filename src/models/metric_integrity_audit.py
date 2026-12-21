import numpy as np
import pandas as pd

path = "reports/calibration/temperature_scaled_predictions.csv"
df = pd.read_csv(path)

EPSILON = 1e-12

mapping = {
    "HOME_WIN": 0,
    "DRAW": 1,
    "AWAY_WIN": 2
}

actual = df["actual_outcome"].astype(str).str.upper().str.strip().map(mapping)

if actual.isna().any():
    raise ValueError(
        f"Unknown outcomes: {df.loc[actual.isna(), 'actual_outcome'].unique()}"
    )

actual = actual.to_numpy(dtype=int)
one_hot = np.eye(3)[actual]

models = {
    "RAW_ELO": ["raw_home_prob", "raw_draw_prob", "raw_away_prob"],
    "CALIBRATED_ELO": [
        "calibrated_home_prob",
        "calibrated_draw_prob",
        "calibrated_away_prob"
    ],
    "BASELINE": [
        "baseline_home_prob",
        "baseline_draw_prob",
        "baseline_away_prob"
    ]
}

print("=" * 65)
print("INDEPENDENT METRIC INTEGRITY AUDIT")
print("=" * 65)
print(f"Test matches: {len(df):,}")
print(f"Clipping epsilon: {EPSILON}")

results = {}

for name, columns in models.items():
    probabilities = df[columns].to_numpy(dtype=float)

    probabilities = np.clip(probabilities, EPSILON, 1.0)
    probabilities = probabilities / probabilities.sum(
        axis=1, keepdims=True
    )

    selected = probabilities[np.arange(len(actual)), actual]

    log_loss = -np.log(selected).mean()
    brier = np.mean(
        np.sum((probabilities - one_hot) ** 2, axis=1)
    )

    results[name] = {
        "log_loss": log_loss,
        "brier": brier
    }

    print(f"\n{name}")
    print(f"Log Loss: {log_loss:.9f}")
    print(f"Brier:    {brier:.9f}")

print("\nRAW - CALIBRATED LOG LOSS DIFFERENCE:")
difference = (
    results["RAW_ELO"]["log_loss"]
    - results["CALIBRATED_ELO"]["log_loss"]
)
print(f"{difference:.9f}")

print("\n" + "=" * 65)
