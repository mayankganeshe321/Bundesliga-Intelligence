import numpy as np
import pandas as pd
import sys

sys.path.insert(0, "src/models")
import temporal_calibration as tc

rows, actual, elo, baseline = tc.load_data()

split = int(len(rows) * tc.TRAIN_RATIO)

source_test = rows[split:]
source_actual = actual[split:]

exported = pd.read_csv(
    "reports/calibration/temperature_scaled_predictions.csv"
)

mapping = {
    "HOME_WIN": 0,
    "DRAW": 1,
    "AWAY_WIN": 2
}

exported_actual = exported["actual_outcome"].map(mapping).to_numpy()

source_ids = np.array([int(row["match_id"]) for row in source_test])
exported_ids = exported["match_id"].to_numpy()

print("=" * 65)
print("SOURCE VS EXPORTED ACTUAL OUTCOME AUDIT")
print("=" * 65)

print(f"Source test rows: {len(source_test)}")
print(f"Exported rows:    {len(exported)}")

print("\nActual outcome comparison:")
print(f"Matching labels:    {(source_actual == exported_actual).sum()}")
print(f"Mismatching labels: {(source_actual != exported_actual).sum()}")

print("\nOutcome distributions:")
print("Source:  ", np.bincount(source_actual, minlength=3))
print("Exported:", np.bincount(exported_actual, minlength=3))

print("\nMatch ID comparison:")
print("Identical IDs:", np.array_equal(source_ids, exported_ids))

raw_export = exported[
    ["elo_home_prob", "elo_draw_prob", "elo_away_prob"]
].to_numpy()

print("\nLog Loss comparison:")
print("Source actual labels:",
      f"{tc.log_loss(source_actual, raw_export):.9f}")

print("Exported actual labels:",
      f"{tc.log_loss(exported_actual, raw_export):.9f}")

print("\nFirst mismatches:")
mismatch_indices = np.where(source_actual != exported_actual)[0]

for i in mismatch_indices[:15]:
    print(
        f"Row {i} | Match ID: {source_ids[i]} | "
        f"Source: {source_actual[i]} | "
        f"Exported: {exported_actual[i]}"
    )

print("\n" + "=" * 65)
