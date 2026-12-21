import numpy as np
import sys

sys.path.insert(0, "src/models")
import temporal_calibration as tc

rows, actual, elo, baseline = tc.load_data()

split = int(len(rows) * tc.TRAIN_RATIO)
actual_test = actual[split:]
raw_test = elo[split:]

original = tc.log_loss(actual_test, raw_test)

clipped = np.clip(raw_test, 1e-12, 1.0)
normalized = clipped / clipped.sum(axis=1, keepdims=True)

independent = -np.mean(
    np.log(normalized[np.arange(len(actual_test)), actual_test])
)

unnormalized = -np.mean(
    np.log(clipped[np.arange(len(actual_test)), actual_test])
)

print("=" * 65)
print("DIRECT LOG LOSS FUNCTION AUDIT")
print("=" * 65)
print(f"Test matches: {len(actual_test)}")
print(f"Original function:        {original:.9f}")
print(f"Independent normalized:   {independent:.9f}")
print(f"Independent unnormalized: {unnormalized:.9f}")
print(f"Difference:               {original - independent:.12f}")

print("\nProbability row sums:")
print(f"Minimum: {raw_test.sum(axis=1).min():.12f}")
print(f"Maximum: {raw_test.sum(axis=1).max():.12f}")

print("\nOutcome distribution:")
for label, count in zip(
    ["HOME_WIN", "DRAW", "AWAY_WIN"],
    np.bincount(actual_test, minlength=3)
):
    print(f"{label}: {count}")
