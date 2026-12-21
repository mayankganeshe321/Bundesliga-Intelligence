import numpy as np
import pandas as pd

INPUT = "reports/calibration/davidson_experiment_predictions.csv"
OUTPUT = "reports/calibration/davidson_bootstrap_without_extremes.csv"

EPSILON = 1e-12
ITERATIONS = 10000
SEED = 42

df = pd.read_csv(INPUT)
df = df.loc[df["data_split"] == "TEST"].reset_index(drop=True)

actual = df["actual_outcome"].map({
    "HOME_WIN": 0,
    "DRAW": 1,
    "AWAY_WIN": 2
}).to_numpy()

raw = df[
    ["elo_home_prob", "elo_draw_prob", "elo_away_prob"]
].to_numpy(dtype=float)

dav = df[
    ["davidson_home_prob", "davidson_draw_prob", "davidson_away_prob"]
].to_numpy(dtype=float)

idx = np.arange(len(df))
raw_actual = raw[idx, actual]

# Exclude only cases where original Elo assigned zero to the actual outcome.
keep = raw_actual > 1e-10

raw = raw[keep]
dav = dav[keep]
actual = actual[keep]

print("Original test matches:", len(df))
print("Excluded extreme matches:", int((~keep).sum()))
print("Remaining matches:", len(actual))

target = np.eye(3)[actual]

raw_ll = -np.log(np.maximum(raw[idx[:len(raw)], actual], EPSILON))
dav_ll = -np.log(np.maximum(dav[idx[:len(dav)], actual], EPSILON))

raw_brier = np.square(raw - target).sum(axis=1)
dav_brier = np.square(dav - target).sum(axis=1)

differences = {
    "LOG_LOSS": raw_ll - dav_ll,
    "BRIER": raw_brier - dav_brier
}

rng = np.random.default_rng(SEED)
results = []

for metric, values in differences.items():

    observed = values.mean()
    boot = np.empty(ITERATIONS)

    for i in range(ITERATIONS):
        sample = rng.integers(0, len(values), size=len(values))
        boot[i] = values[sample].mean()

    lower, upper = np.percentile(boot, [2.5, 97.5])
    positive_fraction = np.mean(boot > 0)

    results.append({
        "metric": metric,
        "observed_improvement": observed,
        "ci_lower": lower,
        "ci_upper": upper,
        "bootstrap_fraction_positive": positive_fraction
    })

    print("\n" + "=" * 55)
    print(metric)
    print("=" * 55)
    print(f"Observed improvement : {observed:.9f}")
    print(f"95% CI               : [{lower:.9f}, {upper:.9f}]")
    print(f"Bootstrap P(diff > 0): {positive_fraction:.4%}")

pd.DataFrame(results).to_csv(OUTPUT, index=False)

print("\nSaved:", OUTPUT)
print("BOOTSTRAP WITHOUT EXTREMES COMPLETED")
