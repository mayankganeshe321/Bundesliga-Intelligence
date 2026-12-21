import json
import pandas as pd
from pathlib import Path

RAW_DIR = Path("data/raw")
OUT_DIR = Path("data/processed")
OUT_DIR.mkdir(parents=True, exist_ok=True)

goal_rows = []
match_rows = []
issues = []

# --------------------------------------------------
# EXTRACT GOALS FROM ALL RAW MATCH FILES
# --------------------------------------------------

for file in sorted(RAW_DIR.glob("*.json")):
    with open(file, encoding="utf-8") as f:
        matches = json.load(f)

    for match in matches:
        match_id = match.get("matchID")
        team1 = (match.get("team1") or {}).get("teamId")
        team2 = (match.get("team2") or {}).get("teamId")
        goals = match.get("goals") or []

        results = match.get("matchResults") or []

        final_result = next(
            (
                r for r in results
                if r.get("resultName") == "Endergebnis"
                or r.get("resultTypeID") == 2
            ),
            None
        )

        ft1 = (final_result or {}).get("pointsTeam1")
        ft2 = (final_result or {}).get("pointsTeam2")

        for index, goal in enumerate(goals, start=1):

            goal_rows.append({
                "goal_id": goal.get("goalID"),
                "match_id": match_id,
                "league_shortcut": match.get("leagueShortcut"),
                "season_start_year": match.get("leagueSeason"),
                "home_team_id": team1,
                "away_team_id": team2,
                "scoring_team_id": goal.get("scoringTeamId"),
                "goal_getter_id": goal.get("goalGetterID"),
                "goal_getter_name": goal.get("goalGetterName"),
                "match_minute": goal.get("matchMinute"),
                "score_team1": goal.get("scoreTeam1"),
                "score_team2": goal.get("scoreTeam2"),
                "is_penalty": goal.get("isPenalty"),
                "is_own_goal": goal.get("isOwnGoal"),
                "is_overtime": goal.get("isOvertime"),
                "comment": goal.get("comment")
            })

            scoring_team = goal.get("scoringTeamId")

            if scoring_team is not None and scoring_team not in [team1, team2]:
                issues.append({
                    "match_id": match_id,
                    "goal_id": goal.get("goalID"),
                    "issue": "SCORING_TEAM_NOT_IN_MATCH",
                    "details": str(scoring_team)
                })

            s1 = goal.get("scoreTeam1")
            s2 = goal.get("scoreTeam2")

            if s1 is not None and s2 is not None:
                if int(s1) + int(s2) != index:
                    issues.append({
                        "match_id": match_id,
                        "goal_id": goal.get("goalID"),
                        "issue": "GOAL_SCORE_SEQUENCE_MISMATCH",
                        "details": f"Event {index}, score {s1}-{s2}"
                    })

        match_rows.append({
            "match_id": match_id,
            "league_shortcut": match.get("leagueShortcut"),
            "season_start_year": match.get("leagueSeason"),
            "is_finished": match.get("matchIsFinished"),
            "goal_event_count": len(goals),
            "home_goals_ft": ft1,
            "away_goals_ft": ft2
        })

# --------------------------------------------------
# CREATE DATAFRAMES
# --------------------------------------------------

goals_df = pd.DataFrame(goal_rows)
matches_df = pd.DataFrame(match_rows)

# --------------------------------------------------
# DATA TYPE STANDARDIZATION
# --------------------------------------------------

integer_columns = [
    "goal_id", "match_id", "season_start_year",
    "home_team_id", "away_team_id", "scoring_team_id",
    "goal_getter_id", "match_minute",
    "score_team1", "score_team2"
]

for col in integer_columns:
    goals_df[col] = pd.to_numeric(
        goals_df[col], errors="coerce"
    ).astype("Int64")

# --------------------------------------------------
# DUPLICATE AND MISSING ID CHECKS
# --------------------------------------------------

duplicate_goals = goals_df.duplicated(
    subset=["match_id", "goal_id"], keep=False
)

for _, row in goals_df[duplicate_goals].iterrows():
    issues.append({
        "match_id": row["match_id"],
        "goal_id": row["goal_id"],
        "issue": "DUPLICATE_MATCH_GOAL_ID",
        "details": "Duplicate goal ID within match"
    })

for _, row in goals_df[goals_df["goal_id"].isna()].iterrows():
    issues.append({
        "match_id": row["match_id"],
        "goal_id": None,
        "issue": "MISSING_GOAL_ID",
        "details": "Goal ID is missing"
    })

# --------------------------------------------------
# MATCH SCORE RECONCILIATION
# --------------------------------------------------

reconciliation = []

for _, match in matches_df.iterrows():
    match_id = match["match_id"]

    actual_goals = goals_df[goals_df["match_id"] == match_id]

    ft1 = match["home_goals_ft"]
    ft2 = match["away_goals_ft"]

    count_match = None
    last_score_match = None

    if pd.notna(ft1) and pd.notna(ft2):
        count_match = (
            len(actual_goals) == int(ft1) + int(ft2)
        )

        if actual_goals.empty:
            last_score_match = int(ft1) == 0 and int(ft2) == 0
        else:
            last_goal = actual_goals.iloc[-1]

            if pd.notna(last_goal["score_team1"]) and pd.notna(last_goal["score_team2"]):
                last_score_match = (
                    int(last_goal["score_team1"]) == int(ft1)
                    and int(last_goal["score_team2"]) == int(ft2)
                )

    reconciliation.append({
        "match_id": match_id,
        "league_shortcut": match["league_shortcut"],
        "season_start_year": match["season_start_year"],
        "is_finished": match["is_finished"],
        "goal_event_count": len(actual_goals),
        "home_goals_ft": ft1,
        "away_goals_ft": ft2,
        "goal_count_matches_score": count_match,
        "last_event_score_matches_ft": last_score_match
    })

reconciliation_df = pd.DataFrame(reconciliation)

for _, row in reconciliation_df.iterrows():
    if row["is_finished"] and row["goal_count_matches_score"] is False:
        issues.append({
            "match_id": row["match_id"],
            "goal_id": None,
            "issue": "GOAL_COUNT_FT_SCORE_MISMATCH",
            "details": (
                f'Events={row["goal_event_count"]}, '
                f'FT={row["home_goals_ft"]}-{row["away_goals_ft"]}'
            )
        })

    if row["is_finished"] and row["last_event_score_matches_ft"] is False:
        issues.append({
            "match_id": row["match_id"],
            "goal_id": None,
            "issue": "LAST_GOAL_SCORE_FT_MISMATCH",
            "details": "Last goal score differs from final score"
        })

# --------------------------------------------------
# FOREIGN KEY VALIDATION
# --------------------------------------------------

fact_matches = pd.read_csv(OUT_DIR / "fact_match.csv")
dim_teams = pd.read_csv(OUT_DIR / "dim_team.csv")

valid_match_ids = set(fact_matches["match_id"].dropna().astype(int))
valid_team_ids = set(dim_teams["team_id"].dropna().astype(int))

for _, row in goals_df.iterrows():

    if pd.notna(row["match_id"]):
        if int(row["match_id"]) not in valid_match_ids:
            issues.append({
                "match_id": row["match_id"],
                "goal_id": row["goal_id"],
                "issue": "INVALID_MATCH_REFERENCE",
                "details": "Match ID absent from fact_match"
            })

    if pd.notna(row["scoring_team_id"]):
        if int(row["scoring_team_id"]) not in valid_team_ids:
            issues.append({
                "match_id": row["match_id"],
                "goal_id": row["goal_id"],
                "issue": "INVALID_SCORING_TEAM_REFERENCE",
                "details": str(row["scoring_team_id"])
            })

# --------------------------------------------------
# SAVE OUTPUTS
# --------------------------------------------------

issues_df = pd.DataFrame(
    issues,
    columns=["match_id", "goal_id", "issue", "details"]
)

goals_df.to_csv(OUT_DIR / "fact_goal.csv", index=False)

reconciliation_df.to_csv(
    OUT_DIR / "match_goal_reconciliation.csv",
    index=False
)

issues_df.to_csv(
    OUT_DIR / "goal_data_quality_issues.csv",
    index=False
)

summary = {
    "RAW_MATCHES_PROCESSED": len(matches_df),
    "GOAL_EVENTS_EXTRACTED": len(goals_df),
    "UNIQUE_GOAL_IDS": goals_df["goal_id"].nunique(),
    "MISSING_GOAL_IDS": int(goals_df["goal_id"].isna().sum()),
    "DUPLICATE_GOAL_ROWS": int(duplicate_goals.sum()),
    "MATCHES_WITH_GOAL_COUNT_MISMATCH": int(
        (reconciliation_df["goal_count_matches_score"] == False).sum()
    ),
    "MATCHES_WITH_LAST_SCORE_MISMATCH": int(
        (reconciliation_df["last_event_score_matches_ft"] == False).sum()
    ),
    "TOTAL_QUALITY_ISSUES": len(issues_df)
}

summary_df = pd.DataFrame(
    list(summary.items()),
    columns=["check", "count"]
)

summary_df.to_csv(
    OUT_DIR / "goal_data_quality_summary.csv",
    index=False
)

# --------------------------------------------------
# FINAL TERMINAL REPORT
# --------------------------------------------------

print("=" * 65)
print("GOAL TRANSFORMATION COMPLETED")
print("=" * 65)

print(summary_df.to_string(index=False))

print("\nISSUE BREAKDOWN:")

if issues_df.empty:
    print("No issues detected.")
else:
    print(issues_df["issue"].value_counts().to_string())

print("\nOUTPUT FILES:")
print("1. data/processed/fact_goal.csv")
print("2. data/processed/match_goal_reconciliation.csv")
print("3. data/processed/goal_data_quality_issues.csv")
print("4. data/processed/goal_data_quality_summary.csv")
