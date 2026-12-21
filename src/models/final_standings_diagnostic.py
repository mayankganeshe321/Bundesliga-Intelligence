import pandas as pd
from pathlib import Path

base = Path("reports/standings_validation")

summary = pd.read_csv(base / "standings_season_summary.csv")
mismatches = pd.read_csv(base / "standings_mismatches.csv")

print("=" * 75)
print("FINAL HISTORICAL STANDINGS VALIDATION")
print("=" * 75)

print("\nOVERALL:")
print("Seasons:", len(summary))
print("Perfect seasons:", (summary["mismatched_teams"] == 0).sum())
print("Matched team records:", summary["matched_teams"].sum())
print("Perfect team records:", summary["all_metrics_matching_teams"].sum())
print("Total mismatched team records:", summary["mismatched_teams"].sum())

print("\nANOMALOUS SEASON:")
anomaly = mismatches[
    (mismatches["league_shortcut"] == "bl2") &
    (mismatches["season_start_year"] == 2010)
].copy()

print("Affected teams:", len(anomaly))
print("API total points:", anomaly["api_points"].sum())
print("Database total points:", anomaly["db_points"].sum())
print("API total played:", anomaly["api_played"].sum())
print("Database total played:", anomaly["db_played"].sum())
print("API total goals for:", anomaly["api_goals_for"].sum())
print("Database total goals for:", anomaly["db_goals_for"].sum())

print("\nTEAM-WISE POSITION AND POINT COMPARISON:")

columns = [
    "api_position",
    "api_team_name",
    "api_points",
    "db_points",
    "db_goal_difference",
    "db_goals_for"
]

print(
    anomaly[columns]
    .sort_values("api_position")
    .to_string(index=False)
)

print("\nAPI POSITION SEQUENCE:")
print(sorted(anomaly["api_position"].tolist()))

print("\nDATABASE RANKING — POINTS, GOAL DIFFERENCE, GOALS FOR:")

ranking = anomaly.sort_values(
    ["db_points", "db_goal_difference", "db_goals_for"],
    ascending=[False, False, False]
).copy()

ranking.insert(0, "calculated_position", range(1, len(ranking) + 1))

print(
    ranking[
        ["calculated_position", "api_team_name",
         "db_points", "db_goal_difference", "db_goals_for"]
    ].to_string(index=False)
)

print("\nFINAL DIAGNOSTIC:")
if (
    len(anomaly) == 18
    and (anomaly["api_points"] == 0).all()
    and (anomaly["api_played"] == 0).all()
):
    print("CONFIRMED: BL2 2010 standings API metrics are anomalous.")
else:
    print("Unexpected pattern. Further investigation required.")

