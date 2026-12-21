import json
import pandas as pd
from pathlib import Path

RAW = Path("data/raw")
PROCESSED = Path("data/processed")

issues = pd.read_csv(PROCESSED / "goal_data_quality_issues.csv")
recon = pd.read_csv(PROCESSED / "match_goal_reconciliation.csv")
goals = pd.read_csv(PROCESSED / "fact_goal.csv")

matches_by_id = {}
raw_goals_by_match = {}

for file in sorted(RAW.glob("*.json")):
    with open(file, encoding="utf-8") as f:
        records = json.load(f)

    for m in records:
        mid = m.get("matchID")
        matches_by_id[mid] = m
        raw_goals_by_match[mid] = m.get("goals") or []

print("=" * 75)
print("GOAL DATA QUALITY ROOT-CAUSE DIAGNOSIS")
print("=" * 75)

print("\n1. ISSUE DISTRIBUTION BY LEAGUE AND SEASON")

issue_details = issues.merge(
    recon[["match_id", "league_shortcut", "season_start_year"]],
    on="match_id",
    how="left"
)

print(
    issue_details.groupby(
        ["issue", "league_shortcut", "season_start_year"],
        dropna=False
    ).size().to_string()
)

print("\n2. RECONCILIATION SUMMARY BY LEAGUE")

print(
    recon.groupby("league_shortcut").agg(
        matches=("match_id", "count"),
        goal_count_mismatches=(
            "goal_count_matches_score",
            lambda x: (x == False).sum()
        ),
        last_score_mismatches=(
            "last_event_score_matches_ft",
            lambda x: (x == False).sum()
        )
    ).to_string()
)

print("\n3. SEQUENCE MISMATCH EXAMPLES")

sequence = issues[
    issues["issue"] == "GOAL_SCORE_SEQUENCE_MISMATCH"
].head(10)

for _, issue in sequence.iterrows():
    mid = int(issue["match_id"])
    raw_match = matches_by_id.get(mid)

    if not raw_match:
        continue

    print("\nMATCH:", mid)
    print("League:", raw_match.get("leagueShortcut"))
    print("Season:", raw_match.get("leagueSeason"))
    print("Teams:", 
          (raw_match.get("team1") or {}).get("teamName"),
          "vs",
          (raw_match.get("team2") or {}).get("teamName"))

    print("Raw goal events:")
    for g in raw_goals_by_match[mid]:
        print({
            "goalID": g.get("goalID"),
            "minute": g.get("matchMinute"),
            "scorer": g.get("goalGetterName"),
            "scoringTeam": g.get("scoringTeamId"),
            "score": (
                g.get("scoreTeam1"),
                g.get("scoreTeam2")
            ),
            "penalty": g.get("isPenalty"),
            "own_goal": g.get("isOwnGoal"),
            "overtime": g.get("isOvertime"),
            "comment": g.get("comment")
        })

print("\n4. FINAL SCORE MISMATCH EXAMPLES")

bad_matches = recon[
    (recon["goal_count_matches_score"] == False)
    | (recon["last_event_score_matches_ft"] == False)
].head(20)

for _, row in bad_matches.iterrows():
    mid = int(row["match_id"])
    raw_match = matches_by_id.get(mid)

    if not raw_match:
        continue

    print("\nMATCH:", mid)
    print("League:", row["league_shortcut"])
    print("Season:", row["season_start_year"])
    print("Finished:", row["is_finished"])
    print("Raw goal event count:", len(raw_goals_by_match[mid]))
    print("Final score:", row["home_goals_ft"], "-", row["away_goals_ft"])

    print("Final result objects:", [
        r for r in raw_match.get("matchResults", [])
        if r.get("resultName") == "Endergebnis"
        or r.get("resultTypeID") == 2
    ])

    print("Goal events:")
    for g in raw_goals_by_match[mid]:
        print(
            g.get("goalID"),
            g.get("matchMinute"),
            g.get("goalGetterName"),
            f'{g.get("scoreTeam1")}-{g.get("scoreTeam2")}',
            "Own goal:", g.get("isOwnGoal"),
            "Overtime:", g.get("isOvertime")
        )

print("\n5. GOAL SCORE PROGRESSION CHECK")

valid = goals.dropna(
    subset=["score_team1", "score_team2", "match_id"]
).copy()

valid["score_sum"] = valid["score_team1"] + valid["score_team2"]

progression = valid.groupby("match_id").agg(
    event_count=("goal_id", "count"),
    final_event_score=("score_sum", "max"),
    distinct_score_count=("score_sum", "nunique")
)

print("Matches with goal events:", len(progression))
print(
    "Matches where maximum cumulative score differs from event count:",
    int((progression["final_event_score"] != progression["event_count"]).sum())
)

print("\n6. DIAGNOSTIC COMPLETE")
print("No source data was modified.")
