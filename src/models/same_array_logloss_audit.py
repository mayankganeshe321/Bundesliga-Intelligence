import numpy as np
import pandas as pd
import sys

sys.path.insert(0, "src/models")
import temporal_calibration as tc

df = pd.read_csv("reports/calibration/temperature_scaled_predictions.csv")

mapping = {"HOME_WIN": 0, "DRAW": 1, "AWAY_WIN": 2}
actual = df["actual_outcome"].map(mapping).to_numpy(dtype=int)

raw = df[
    ["raw_home_prob", "raw_draw_prob", "raw_away_prob"]
].to_numpy(dtype=float)

# Method 1: Original temporal calibration function
original = tc.log_loss(actual, raw)

# Method 2: Independent audit formula
selected = raw[np.arange(len(actual)), actual]
independent = -np.log(np.clip(selected, 1e-15, 1.0)).mean()

# Method 3: Explicit normalization
normalized = tc.normalize(raw)
selected_normalized = normalized[np.arange(len(actual)), actual]
normalized_loss = -np.log(selected_normalized).mean()

print("=" * 65)
print("SAME ARRAY / SAME PROCESS LOG LOSS AUDIT")
print("=" * 65)

print(f"Original tc.log_loss:       {original:.12f}")
print(f"Independent unnormalized:   {independent:.12f}")
print(f"Independent normalized:     {normalized_loss:.12f}")

print("\nProbability diagnostics:")
print(f"Minimum selected probability: {selected.min():.12f}")
print(f"Maximum selected probability: {selected.max():.12f}")
print(f"Minimum row sum: {raw.sum(axis=1).min():.12f}")
print(f"Maximum row sum: {raw.sum(axis=1).max():.12f}")

print("\nPer-match contribution diagnostics:")
loss_a = -np.log(np.clip(selected, 1e-15, 1.0))
loss_b = -np.log(selected_normalized)

difference = loss_a - loss_b

print(f"Mean difference: {difference.mean():.12f}")
print(f"Maximum absolute difference: {np.abs(difference).max():.12f}")

print("\nFirst 5 rows:")
for i in range(5):
    print(
        f"Match {df.iloc[i]['match_id']} | "
        f"Actual={actual[i]} | "
        f"Raw={selected[i]:.10f} | "
        f"Unnormalized LL={loss_a[i]:.10f} | "
        f"Normalized LL={loss_b[i]:.10f}"
    )
