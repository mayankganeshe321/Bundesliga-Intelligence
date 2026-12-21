import numpy as np
import pandas as pd

PATH = "data/processed/elo_backtest_predictions.csv"

df = pd.read_csv(PATH)

home = df["elo_home_prob"].to_numpy(float)
draw = df["elo_draw_prob"].to_numpy(float)
away = df["elo_away_prob"].to_numpy(float)

print("=" * 72)
print("ELO PROBABILITY BOUNDARY AUDIT")
print("=" * 72)

print(f"\nTotal predictions: {len(df)}")

print("\nProbability ranges:")
for name, values in [
    ("HOME", home),
    ("DRAW", draw),
    ("AWAY", away)
]:
    print(
        f"{name:8s} "
        f"Min={values.min():.12f} "
        f"Max={values.max():.12f} "
        f"Zero={(values == 0).sum()} "
        f"Below 1e-8={(values < 1e-8).sum()}"
    )

print("\nProbability boundary checks:")
print("Home zero:", int((home == 0).sum()))
print("Away zero:", int((away == 0).sum()))
print("Draw zero:", int((draw == 0).sum()))

print("\nProbability row-sum integrity:")
row_sums = home + draw + away
print(f"Minimum sum: {row_sums.min():.12f}")
print(f"Maximum sum: {row_sums.max():.12f}")
print(f"Invalid sums: {int((~np.isclose(row_sums, 1)).sum())}")

print("\nExtreme prediction distribution:")
for outcome in ["HOME_WIN", "DRAW", "AWAY_WIN"]:
    subset = df[df["actual_outcome"] == outcome]

    if outcome == "HOME_WIN":
        actual_prob = subset["elo_home_prob"]
    elif outcome == "DRAW":
        actual_prob = subset["elo_draw_prob"]
    else:
        actual_prob = subset["elo_away_prob"]

    print(
        f"{outcome:10s}: "
        f"{int((actual_prob == 0).sum())} exact zeros "
        f"out of {len(subset)}"
    )

print("\n" + "=" * 72)
print("BOUNDARY AUDIT COMPLETED")
print("=" * 72)
