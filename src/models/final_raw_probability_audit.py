import numpy as np
import pandas as pd
import sys

sys.path.insert(0, "src/models")
import temporal_calibration as tc

rows, actual, elo, baseline = tc.load_data()

split = int(len(rows) * tc.TRAIN_RATIO)
source_actual = actual[split:]

exported = pd.read_csv(
    "reports/calibration/temperature_scaled_predictions.csv"
)

mapping = {"HOME_WIN": 0, "DRAW": 1, "AWAY_WIN": 2}
exported_actual = exported["actual_outcome"].map(mapping).to_numpy()

raw_export = exported[
    ["raw_home_prob", "raw_draw_prob", "raw_away_prob"]
].to_numpy()

print("=" * 65)
print("FINAL RAW PROBABILITY METRIC AUDIT")
print("=" * 65)

print(f"Source Log Loss:   {tc.log_loss(source_actual, elo[split:]):.9f}")
print(f"Export Log Loss:   {tc.log_loss(exported_actual, raw_export):.9f}")

print("\nProbability comparison:")
print("Max absolute difference:",
      np.max(np.abs(elo[split:] - raw_export)))
print("Mean absolute difference:",
      np.mean(np.abs(elo[split:] - raw_export)))

print("\nRow sum range:")
print("Minimum:", raw_export.sum(axis=1).min())
print("Maximum:", raw_export.sum(axis=1).max())

print("\nBrier scores:")
print("Source:", tc.brier_score(source_actual, elo[split:]))
print("Export:", tc.brier_score(exported_actual, raw_export))
