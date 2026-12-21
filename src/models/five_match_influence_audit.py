import numpy as np
import pandas as pd

INPUT = "reports/calibration/temperature_scaled_predictions.csv"
EPSILON = 1e-12

df = pd.read_csv(INPUT)

outcome_map = {
    "HOME_WIN": 0,
    "DRAW": 1,
    "AWAY_WIN": 2
}

actual = (
    df["actual_outcome"]
    .astype(str).str.upper().str.strip()
    .map(outcome_map)
)

if actual.isna().any():
    raise ValueError("Unknown actual outcome found.")

actual = actual.to_numpy(dtype=int)
rows = np.arange(len(df))

def load_probs(prefix):
    cols = [
        f"{prefix}_home_prob",
        f"{prefix}_draw_prob",
        f"{prefix}_away_prob"
    ]

    p = df[cols].to_numpy(dtype=float)

    if not np.isfinite(p).all():
        raise ValueError(f"Invalid probabilities: {prefix}")

    if (p < 0).any() or (p > 1).any():
        raise ValueError(f"Out-of-range probabilities: {prefix}")

    p = np.clip(p, EPSILON, 1.0)
    p /= p.sum(axis=1, keepdims=True)

    return p

models = {
    "RAW_ELO": load_probs("raw"),
    "CALIBRATED_ELO": load_probs("calibrated"),
    "BASELINE": load_probs("baseline")
}

def calculate_metrics(probs, mask):
    p = probs[mask]
    y = actual[mask]

    selected = p[np.arange(len(y)), y]
    log_loss = -np.log(selected).mean()

    one_hot = np.eye(3)[y]
    brier = np.mean(np.sum((p - one_hot) ** 2, axis=1))

    return log_loss, brier

raw_original = df[
    ["raw_home_prob", "raw_draw_prob", "raw_away_prob"]
].to_numpy(dtype=float)

raw_selected = raw_original[rows, actual]

extreme_mask = raw_selected <= 1e-10
normal_mask = ~extreme_mask
all_mask = np.ones(len(df), dtype=bool)

print("=" * 72)
print("FIVE-MATCH INFLUENCE / SENSITIVITY AUDIT")
print("=" * 72)

print(f"\nTotal matches: {len(df)}")
print(f"Extreme matches: {int(extreme_mask.sum())}")
print(f"Remaining matches: {int(normal_mask.sum())}")

if int(extreme_mask.sum()) != 5:
    raise ValueError(
        f"Expected 5 extreme matches, found {int(extreme_mask.sum())}. "
        "Inspect threshold and raw probabilities."
    )

results = {}

for subset_name, mask in [
    ("ALL MATCHES", all_mask),
    ("FIVE EXTREME MATCHES ONLY", extreme_mask),
    ("EXCLUDING FIVE EXTREME MATCHES", normal_mask)
]:
    print("\n" + "=" * 72)
    print(subset_name)
    print("=" * 72)

    results[subset_name] = {}

    for model_name, probs in models.items():
        ll, brier = calculate_metrics(probs, mask)

        results[subset_name][model_name] = {
            "log_loss": ll,
            "brier": brier
        }

        print(
            f"{model_name:18s} "
            f"Log Loss: {ll:.9f} | Brier: {brier:.9f}"
        )

    raw_ll = results[subset_name]["RAW_ELO"]["log_loss"]
    cal_ll = results[subset_name]["CALIBRATED_ELO"]["log_loss"]

    raw_brier = results[subset_name]["RAW_ELO"]["brier"]
    cal_brier = results[subset_name]["CALIBRATED_ELO"]["brier"]

    print(f"\nRaw minus calibrated Log Loss: {raw_ll - cal_ll:+.9f}")
    print(f"Raw minus calibrated Brier:    {raw_brier - cal_brier:+.9f}")

# Per-match paired Log Loss contributions
raw_p = models["RAW_ELO"]
cal_p = models["CALIBRATED_ELO"]

raw_loss = -np.log(raw_p[rows, actual])
cal_loss = -np.log(cal_p[rows, actual])

difference = raw_loss - cal_loss

extreme_total = difference[extreme_mask].sum()
normal_total = difference[normal_mask].sum()
overall_total = difference.sum()

print("\n" + "=" * 72)
print("AGGREGATE LOG LOSS CONTRIBUTION")
print("=" * 72)

print(f"Five extreme matches contribution: {extreme_total:+.9f}")
print(f"Remaining matches contribution:    {normal_total:+.9f}")
print(f"Overall contribution:              {overall_total:+.9f}")

print(
    "\nExtreme contribution as percentage of overall net improvement: "
    f"{(extreme_total / overall_total * 100):.2f}%"
    if overall_total != 0 else
    "\nOverall net improvement is zero."
)

print("\nPer-match comparison excluding extreme cases:")
normal_diff = difference[normal_mask]

print(f"Positive: {(normal_diff > 0).sum()}")
print(f"Negative: {(normal_diff < 0).sum()}")
print(f"Median: {np.median(normal_diff):+.9f}")
print(f"Mean: {np.mean(normal_diff):+.9f}")

print("\n" + "=" * 72)
print("SENSITIVITY AUDIT COMPLETED")
print("=" * 72)
