import json
import getpass
from pathlib import Path

import pandas as pd
import psycopg2

RAW_DIR = Path("data/raw/standings")
REPORT_DIR = Path("reports/standings_validation")
REPORT_DIR.mkdir(parents=True, exist_ok=True)

print("=" * 75)
print("INDEPENDENT HISTORICAL STANDINGS VALIDATION")
print("=" * 75)

# --------------------------------------------------
# 1. LOAD API STANDINGS
# --------------------------------------------------

api_records = []

for league in ["bl1", "bl2"]:
    for season in range(2010, 2026):

        path = RAW_DIR / f"{league}_{season}_standings.json"

        with path.open("r", encoding="utf-8") as f:
            teams = json.load(f)

        for position, team in enumerate(teams, start=1):
            api_records.append({
                "league_shortcut": league,
                "season_start_year": season,
                "team_id": int(team["teamId"]),
                "api_team_name": team["teamName"],
                "api_position": position,
                "api_points": int(team["points"]),
                "api_played": int(team["matches"]),
                "api_won": int(team["won"]),
                "api_drawn": int(team["draw"]),
                "api_lost": int(team["lost"]),
                "api_goals_for": int(team["goals"]),
                "api_goals_against": int(team["opponentGoals"]),
                "api_goal_difference": int(team["goalDiff"]),
            })

api_df = pd.DataFrame(api_records)

print("API team-season records:", len(api_df))

# --------------------------------------------------
# 2. CONNECT TO POSTGRESQL
# --------------------------------------------------

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    dbname="bundesliga_intelligence",
    user="postgres",
    password=getpass.getpass("PostgreSQL password: ")
)

# --------------------------------------------------
# 3. INDEPENDENT SQL AGGREGATION
# --------------------------------------------------

query = """
WITH team_results AS (

    SELECT
        league_shortcut,
        season_start_year,
        home_team_id AS team_id,
        home_goals_ft AS goals_for,
        away_goals_ft AS goals_against,
        CASE
            WHEN home_goals_ft > away_goals_ft THEN 1
            ELSE 0
        END AS won,
        CASE
            WHEN home_goals_ft = away_goals_ft THEN 1
            ELSE 0
        END AS drawn,
        CASE
            WHEN home_goals_ft < away_goals_ft THEN 1
            ELSE 0
        END AS lost
    FROM bundesliga.fact_match
    WHERE is_finished = TRUE
      AND home_goals_ft IS NOT NULL
      AND away_goals_ft IS NOT NULL

    UNION ALL

    SELECT
        league_shortcut,
        season_start_year,
        away_team_id AS team_id,
        away_goals_ft AS goals_for,
        home_goals_ft AS goals_against,
        CASE
            WHEN away_goals_ft > home_goals_ft THEN 1
            ELSE 0
        END AS won,
        CASE
            WHEN away_goals_ft = home_goals_ft THEN 1
            ELSE 0
        END AS drawn,
        CASE
            WHEN away_goals_ft < home_goals_ft THEN 1
            ELSE 0
        END AS lost
    FROM bundesliga.fact_match
    WHERE is_finished = TRUE
      AND home_goals_ft IS NOT NULL
      AND away_goals_ft IS NOT NULL
)

SELECT
    league_shortcut,
    season_start_year,
    team_id,
    COUNT(*) AS db_played,
    SUM(won) AS db_won,
    SUM(drawn) AS db_drawn,
    SUM(lost) AS db_lost,
    SUM(goals_for) AS db_goals_for,
    SUM(goals_against) AS db_goals_against,
    SUM(goals_for - goals_against) AS db_goal_difference,
    SUM(won * 3 + drawn) AS db_points

FROM team_results

GROUP BY
    league_shortcut,
    season_start_year,
    team_id

ORDER BY
    league_shortcut,
    season_start_year,
    team_id;
"""

db_df = pd.read_sql_query(query, conn)

conn.close()

print("Database team-season records:", len(db_df))

# --------------------------------------------------
# 4. MERGE API AND DATABASE
# --------------------------------------------------

comparison = api_df.merge(
    db_df,
    on=[
        "league_shortcut",
        "season_start_year",
        "team_id"
    ],
    how="outer",
    indicator=True
)

comparison["record_status"] = comparison["_merge"].map({
    "both": "MATCHED_TEAM",
    "left_only": "API_ONLY_TEAM",
    "right_only": "DATABASE_ONLY_TEAM"
})

comparison.drop(columns=["_merge"], inplace=True)

# --------------------------------------------------
# 5. COMPARE ALL STANDING METRICS
# --------------------------------------------------

metric_pairs = {
    "played": ("api_played", "db_played"),
    "won": ("api_won", "db_won"),
    "drawn": ("api_drawn", "db_drawn"),
    "lost": ("api_lost", "db_lost"),
    "goals_for": ("api_goals_for", "db_goals_for"),
    "goals_against": ("api_goals_against", "db_goals_against"),
    "goal_difference": (
        "api_goal_difference",
        "db_goal_difference"
    ),
    "points": ("api_points", "db_points"),
}

for metric, (api_col, db_col) in metric_pairs.items():

    comparison[f"{metric}_difference"] = (
        comparison[api_col] - comparison[db_col]
    )

    comparison[f"{metric}_match"] = (
        comparison[api_col] == comparison[db_col]
    )

comparison["all_metrics_match"] = comparison[
    [f"{metric}_match" for metric in metric_pairs]
].all(axis=1)

comparison.loc[
    comparison["record_status"] != "MATCHED_TEAM",
    "all_metrics_match"
] = False

# --------------------------------------------------
# 6. SEASON-LEVEL SUMMARY
# --------------------------------------------------

summary_records = []

for (league, season), group in comparison.groupby(
    ["league_shortcut", "season_start_year"]
):

    matched = group[group["record_status"] == "MATCHED_TEAM"]

    summary = {
        "league": league,
        "season": season,
        "api_teams": int(
            group["api_position"].notna().sum()
        ),
        "database_teams": int(
            group["db_played"].notna().sum()
        ),
        "matched_teams": len(matched),
        "all_metrics_matching_teams": int(
            matched["all_metrics_match"].sum()
        ),
        "mismatched_teams": int(
            (~matched["all_metrics_match"]).sum()
        ),
        "api_only_teams": int(
            (group["record_status"] == "API_ONLY_TEAM").sum()
        ),
        "database_only_teams": int(
            (group["record_status"] == "DATABASE_ONLY_TEAM").sum()
        ),
    }

    summary_records.append(summary)

summary_df = pd.DataFrame(summary_records)

# --------------------------------------------------
# 7. SAVE REPORTS
# --------------------------------------------------

detail_path = REPORT_DIR / "standings_team_comparison.csv"
summary_path = REPORT_DIR / "standings_season_summary.csv"
mismatch_path = REPORT_DIR / "standings_mismatches.csv"

comparison.to_csv(
    detail_path,
    index=False,
    encoding="utf-8-sig"
)

summary_df.to_csv(
    summary_path,
    index=False,
    encoding="utf-8-sig"
)

mismatches = comparison[
    comparison["record_status"] != "MATCHED_TEAM"
    | (~comparison["all_metrics_match"])
] if False else comparison[
    (comparison["record_status"] != "MATCHED_TEAM")
    | (~comparison["all_metrics_match"])
]

mismatches.to_csv(
    mismatch_path,
    index=False,
    encoding="utf-8-sig"
)

# --------------------------------------------------
# 8. FINAL AUDIT
# --------------------------------------------------

print("\n" + "=" * 75)
print("SEASON VALIDATION SUMMARY")
print("=" * 75)

print(summary_df.to_string(index=False))

print("\n" + "=" * 75)
print("OVERALL VALIDATION")
print("=" * 75)

print("API records:", len(api_df))
print("Database records:", len(db_df))
print("Matched team records:", len(
    comparison[comparison["record_status"] == "MATCHED_TEAM"]
))
print("Teams with all metrics matching:", int(
    comparison["all_metrics_match"].sum()
))
print("Total mismatched records:", len(mismatches))

print("\nMetric mismatch counts:")

for metric in metric_pairs:
    count = int(
        (~comparison[f"{metric}_match"]).sum()
    )
    print(f"{metric:<20}: {count}")

print("\nReports generated:")
print(detail_path)
print(summary_path)
print(mismatch_path)

print("\nIMPORTANT: API position has been retained for a separate")
print("tie-break/ranking audit. It is not yet declared validated.")

print("\nSTANDINGS COMPARISON COMPLETE.")
