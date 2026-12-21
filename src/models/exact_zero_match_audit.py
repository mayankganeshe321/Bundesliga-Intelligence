import pandas as pd

path = "data/processed/elo_backtest_predictions.csv"
df = pd.read_csv(path)

zero_home = df[df["elo_home_prob"] == 0].copy()
zero_away = df[df["elo_away_prob"] == 0].copy()

print("=" * 75)
print("EXACT ZERO PROBABILITY MATCH AUDIT")
print("=" * 75)

print("\nHOME WIN PROBABILITY = ZERO")
print(
    zero_home[
        ["match_id", "kickoff_utc", "actual_outcome",
         "elo_home_prob", "elo_draw_prob", "elo_away_prob"]
    ].to_string(index=False)
)

print("\nAWAY WIN PROBABILITY = ZERO")
print(
    zero_away[
        ["match_id", "kickoff_utc", "actual_outcome",
         "elo_home_prob", "elo_draw_prob", "elo_away_prob"]
    ].to_string(index=False)
)

print("\nACTUAL OUTCOME DISTRIBUTION OF ZERO-PROBABILITY CASES")
print(
    pd.concat([zero_home, zero_away])
    ["actual_outcome"].value_counts()
)

print("\nTOTAL ZERO-PROBABILITY MATCHES:",
      len(pd.concat([zero_home, zero_away])))

