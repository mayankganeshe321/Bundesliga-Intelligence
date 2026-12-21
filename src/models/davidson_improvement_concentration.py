import numpy as np
import pandas as pd

INPUT = "reports/calibration/davidson_experiment_predictions.csv"

df = pd.read_csv(INPUT)
df = df[df["data_split"] == "TEST"].copy()

actual = df["actual_outcome"].map({
    "HOME_WIN": 0,
    "DRAW": 1,
    "AWAY_WIN": 2
}).to_numpy()

raw = df[
    ["elo_home_prob", "elo_draw_prob", "elo_away_prob"]
].to_numpy(float)

dav = df[
    ["davidson_home_prob", "davidson_draw_prob", "davidson_away_prob"]
].to_numpy(float)

idx = np.arange(len(df))
raw_p = raw[idx, actual]
dav_p = dav[idx, actual]

raw_ll = -np.log(np.maximum(raw_p, 1e-12))
dav_ll = -np.log(np.maximum(dav_p, 1e-12))

raw_br = np.square(raw - np.eye(3)[actual]).sum(axis=1)
dav_br = np.square(dav - np.eye(3)[actual]).sum(axis=1)

result = df[["match_id", "kickoff_utc", "actual_outcome"]].copy()
result["ll_improvement"] = raw_ll - dav_ll
result["brier_improvement"] = raw_br - dav_br

result = result[raw_p > 1e-10].copy()

print("=" * 65)
print("DAVIDSON IMPROVEMENT CONCENTRATION AUDIT")
print("=" * 65)
print("Matches after excluding extremes:", len(result))

for metric in ["ll_improvement", "brier_improvement"]:

    values = result[metric].to_numpy()
    total = values.sum()

    print("\n" + "-" * 55)
    print(metric.upper())
    print("-" * 55)

    print("Mean:", f"{values.mean():.9f}")
    print("Median:", f"{np.median(values):.9f}")
    print("Percentiles:")

    for p in [10, 25, 50, 75, 90, 95]:
        print(f"  P{p}: {np.percentile(values, p):.9f}")

    print("Davidson wins:", int((values > 0).sum()))
    print("Elo wins:", int((values < 0).sum()))
    print("Ties:", int((values == 0).sum()))

    ordered = np.sort(values)[::-1]

    for fraction in [0.01, 0.05, 0.10, 0.25]:
        count = max(1, int(np.ceil(len(values) * fraction)))
        contribution = ordered[:count].sum() / total * 100
        print(
            f"Top {fraction:.0%} positive improvements contribution:",
            f"{contribution:.2f}%"
        )

result.to_csv(
    "reports/calibration/davidson_improvement_concentration.csv",
    index=False
)

print("\nSaved: reports/calibration/davidson_improvement_concentration.csv")
print("AUDIT COMPLETED")
