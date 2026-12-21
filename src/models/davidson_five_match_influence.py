import numpy as np
import pandas as pd

INPUT = "reports/calibration/davidson_experiment_predictions.csv"
OUTPUT = "reports/calibration/davidson_five_match_influence.csv"

EPSILON = 1e-12

df = pd.read_csv(INPUT)
df = df[df["data_split"] == "TEST"].copy()
df.reset_index(drop=True, inplace=True)

actual = df["actual_outcome"].map({
    "HOME_WIN": 0,
    "DRAW": 1,
    "AWAY_WIN": 2
}).to_numpy()

raw_columns = [
    "elo_home_prob",
    "elo_draw_prob",
    "elo_away_prob"
]

davidson_columns = [
    "davidson_home_prob",
    "davidson_draw_prob",
    "davidson_away_prob"
]

raw = df[raw_columns].to_numpy(dtype=float)
davidson = df[davidson_columns].to_numpy(dtype=float)

indices = np.arange(len(df))

raw_actual = raw[indices, actual]
davidson_actual = davidson[indices, actual]

raw_ll = -np.log(np.maximum(raw_actual, EPSILON))
davidson_ll = -np.log(np.maximum(davidson_actual, EPSILON))

raw_brier = np.square(
    raw - np.eye(3)[actual]
).sum(axis=1)

davidson_brier = np.square(
    davidson - np.eye(3)[actual]
).sum(axis=1)

ll_difference = raw_ll - davidson_ll
brier_difference = raw_brier - davidson_brier

extreme = raw_actual <= 1e-10
remaining = ~extreme

def report(label, mask):

    print("\n" + "=" * 60)
    print(label)
    print("=" * 60)

    print("Matches:", int(mask.sum()))

    print(
        "RAW ELO Log Loss:",
        f"{raw_ll[mask].mean():.9f}"
    )

    print(
        "DAVIDSON Log Loss:",
        f"{davidson_ll[mask].mean():.9f}"
    )

    print(
        "RAW minus DAVIDSON Log Loss:",
        f"{ll_difference[mask].mean():.9f}"
    )

    print(
        "RAW ELO Brier:",
        f"{raw_brier[mask].mean():.9f}"
    )

    print(
        "DAVIDSON Brier:",
        f"{davidson_brier[mask].mean():.9f}"
    )

    print(
        "RAW minus DAVIDSON Brier:",
        f"{brier_difference[mask].mean():.9f}"
    )

    print(
        "Positive LL differences:",
        int((ll_difference[mask] > 0).sum())
    )

    print(
        "Negative LL differences:",
        int((ll_difference[mask] < 0).sum())
    )

    print(
        "Median LL difference:",
        f"{np.median(ll_difference[mask]):.9f}"
    )

report("ALL TEST MATCHES", np.ones(len(df), dtype=bool))
report("ZERO-PROBABILITY MATCHES ONLY", extreme)
report("AFTER EXCLUDING ZERO-PROBABILITY MATCHES", remaining)

print("\n" + "=" * 60)
print("EXTREME MATCH DETAILS")
print("=" * 60)

extreme_df = df.loc[
    extreme,
    [
        "match_id",
        "kickoff_utc",
        "actual_outcome"
    ]
].copy()

extreme_df["raw_actual_probability"] = raw_actual[extreme]
extreme_df["davidson_actual_probability"] = davidson_actual[extreme]
extreme_df["raw_log_loss"] = raw_ll[extreme]
extreme_df["davidson_log_loss"] = davidson_ll[extreme]
extreme_df["log_loss_improvement"] = ll_difference[extreme]

print(extreme_df.to_string(index=False))

extreme_df.to_csv(OUTPUT, index=False)

print("\nSaved:", OUTPUT)
print("INFLUENCE AUDIT COMPLETED")
