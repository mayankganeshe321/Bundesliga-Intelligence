
import pandas as pd

df = pd.read_csv("data/processed/fact_match.csv")

print("=" * 75)
print("MISSING DATA ANALYSIS")
print("=" * 75)

# Overall missing values
print("\nOVERALL MISSING VALUES")

columns = [
    "kickoff_utc",
    "home_team_id",
    "away_team_id",
    "home_goals_ht",
    "away_goals_ht",
    "home_goals_ft",
    "away_goals_ft",
    "venue_id",
    "attendance",
]

for column in columns:
    missing = df[column].isna().sum()
    percentage = (missing / len(df)) * 100

    print(
        f"{column:20} "
        f"Missing: {missing:5} "
        f"Percentage: {percentage:6.2f}%"
    )

# Missing values by league and season
print("\nMISSING VALUES BY LEAGUE AND SEASON")

summary = (
    df.groupby(["league_shortcut", "season_start_year"])
    .agg(
        total_matches=("match_id", "count"),
        missing_venue=("venue_id", lambda x: x.isna().sum()),
        missing_attendance=("attendance", lambda x: x.isna().sum()),
    )
    .reset_index()
)

print(summary.to_string(index=False))

# Check missing essential match information
print("\nESSENTIAL FIELD CHECK")

essential_columns = [
    "match_id",
    "league_shortcut",
    "season_start_year",
    "kickoff_utc",
    "home_team_id",
    "away_team_id",
    "home_goals_ft",
    "away_goals_ft",
]

for column in essential_columns:
    print(f"{column}: {df[column].isna().sum()} missing")

print("\nMISSING DATA ANALYSIS COMPLETED")
