import numpy as np
import pandas as pd

df = pd.read_csv("reports/calibration/temperature_scaled_predictions.csv")

T = 1.452255

raw_cols = ["raw_home_prob", "raw_draw_prob", "raw_away_prob"]
cal_cols = ["calibrated_home_prob", "calibrated_draw_prob", "calibrated_away_prob"]

raw = df[raw_cols].to_numpy(float)
cal = df[cal_cols].to_numpy(float)

# Reverse temperature scaling:
# calibrated = softmax(log(raw) / T)
# raw_reconstructed = softmax(log(calibrated) * T)

logits = np.log(np.clip(cal, 1e-15, 1.0)) * T
logits -= logits.max(axis=1, keepdims=True)

reconstructed = np.exp(logits)
reconstructed /= reconstructed.sum(axis=1, keepdims=True)

difference = np.abs(raw - reconstructed)

print("=" * 65)
print("RAW PROBABILITY CONSISTENCY AUDIT")
print("=" * 65)

print(f"Temperature: {T}")
print(f"Matches: {len(df):,}")
print(f"Maximum absolute probability difference: {difference.max():.10f}")
print(f"Mean absolute probability difference: {difference.mean():.10f}")

print("\nRAW PROBABILITY ROW SUMS:")
print(f"Minimum: {raw.sum(axis=1).min():.10f}")
print(f"Maximum: {raw.sum(axis=1).max():.10f}")

print("\nRECONSTRUCTED vs STORED RAW:")
print("Match within 1e-6:", bool(np.allclose(raw, reconstructed, atol=1e-6)))

print("\nFirst five probability comparisons:")
for i in range(min(5, len(df))):
    print(f"\nMatch {i+1}")
    print("Stored:       ", np.round(raw[i], 8))
    print("Reconstructed:", np.round(reconstructed[i], 8))
