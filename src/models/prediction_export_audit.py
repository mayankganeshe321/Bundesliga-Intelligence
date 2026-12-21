import csv
import numpy as np

SOURCE = "data/processed/elo_backtest_predictions.csv"
EXPORTED = "reports/calibration/temperature_scaled_predictions.csv"

with open(SOURCE, encoding="utf-8-sig", newline="") as f:
    source = list(csv.DictReader(f))

with open(EXPORTED, encoding="utf-8-sig", newline="") as f:
    exported = list(csv.DictReader(f))

split = int(len(source) * 0.70)
source_test = source[split:]

print("=" * 70)
print("ORIGINAL SOURCE VS EXPORTED PREDICTIONS")
print("=" * 70)

print("Source test rows:", len(source_test))
print("Exported rows:", len(exported))

source_ids = [r["match_id"] for r in source_test]
exported_ids = [r["match_id"] for r in exported]

print("Match ID sequences identical:", source_ids == exported_ids)

source_prob = np.array([
    [float(r["elo_home_prob"]), float(r["elo_draw_prob"]), float(r["elo_away_prob"])]
    for r in source_test
])

exported_prob = np.array([
    [float(r["raw_home_prob"]), float(r["raw_draw_prob"]), float(r["raw_away_prob"])]
    for r in exported
])

diff = np.abs(source_prob - exported_prob)

print("\nRaw probability comparison:")
print("Maximum difference:", diff.max())
print("Mean difference:", diff.mean())
print("Identical within 1e-12:", np.allclose(source_prob, exported_prob, atol=1e-12))

print("\nFirst 5 rows:")
for i in range(5):
    print("\nMatch:", source_ids[i])
    print("Source:  ", source_prob[i])
    print("Exported:", exported_prob[i])

print("\n" + "=" * 70)
