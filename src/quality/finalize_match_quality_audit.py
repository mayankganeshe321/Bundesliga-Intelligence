import pandas as pd
from pathlib import Path

BASE = Path("data/processed")

MATCH_FILE = BASE / "fact_match.csv"
TEAM_FILE = BASE / "dim_team.csv"
VENUE_FILE = BASE / "dim_venue_final.csv"

matches = pd.read_csv(MATCH_FILE)
teams = pd.read_csv(TEAM_FILE)
venues = pd.read_csv(VENUE_FILE)

issues = []

def add_issue(match_id, issue, severity="ERROR", details=""):
    issues.append({
        "match_id": match_id,
        "issue": issue,
        "severity": severity,
        "details": details
    })

def clean_id(value):
    if pd.isna(value):
        return None
    try:
        return str(int(float(value)))
    except (ValueError, TypeError):
        return str(value).strip()

def parse_bool(value):
    if pd.isna(value):
        return None
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("true", "1", "yes")

# --------------------------------------------------
# REFERENCE SETS
# --------------------------------------------------

team_ids = set(teams["team_id"].map(clean_id).dropna())
venue_ids = set(venues["venue_id"].map(clean_id).dropna())

# --------------------------------------------------
# MATCH-LEVEL VALIDATION
# --------------------------------------------------

for _, row in matches.iterrows():

    mid = row.get("match_id")

    home_id = clean_id(row.get("home_team_id"))
    away_id = clean_id(row.get("away_team_id"))
    venue_id = clean_id(row.get("venue_id"))

    # Required identifiers
    if pd.isna(mid):
        add_issue(mid, "MISSING_MATCH_ID")

    if home_id is None:
        add_issue(mid, "MISSING_HOME_TEAM_ID")

    if away_id is None:
        add_issue(mid, "MISSING_AWAY_TEAM_ID")

    if home_id is not None and away_id is not None:
        if home_id == away_id:
            add_issue(mid, "SAME_HOME_AND_AWAY_TEAM")

    # Foreign-key validation
    if home_id is not None and home_id not in team_ids:
        add_issue(mid, "UNKNOWN_HOME_TEAM_REFERENCE", details=home_id)

    if away_id is not None and away_id not in team_ids:
        add_issue(mid, "UNKNOWN_AWAY_TEAM_REFERENCE", details=away_id)

    if venue_id is not None and venue_id not in venue_ids:
        add_issue(mid, "UNKNOWN_VENUE_REFERENCE", "WARNING", venue_id)

    # League and season
    league = str(row.get("league_shortcut", "")).strip().lower()

    if league not in ("bl1", "bl2"):
        add_issue(mid, "INVALID_LEAGUE_SHORTCUT", details=league)

    season = pd.to_numeric(
        pd.Series([row.get("season_start_year")]),
        errors="coerce"
    ).iloc[0]

    if pd.isna(season) or season < 2010 or season > 2025:
        add_issue(mid, "INVALID_SEASON_START_YEAR", details=str(season))

    # Match date
    kickoff = pd.to_datetime(
        row.get("kickoff_utc"),
        errors="coerce",
        utc=True
    )

    if pd.isna(kickoff):
        add_issue(mid, "INVALID_OR_MISSING_KICKOFF_DATE")

    # Score validation
    score_columns = [
        "home_goals_ht",
        "away_goals_ht",
        "home_goals_ft",
        "away_goals_ft"
    ]

    scores = {
        col: pd.to_numeric(
            pd.Series([row.get(col)]),
            errors="coerce"
        ).iloc[0]
        for col in score_columns
    }

    finished = parse_bool(row.get("is_finished"))

    for col, value in scores.items():
        if not pd.isna(value):
            if value < 0:
                add_issue(mid, "NEGATIVE_SCORE", details=f"{col}={value}")

            if value != int(value):
                add_issue(mid, "NON_INTEGER_SCORE", details=f"{col}={value}")

    # Finished matches must have full-time scores
    if finished is True:
        if (
            pd.isna(scores["home_goals_ft"])
            or pd.isna(scores["away_goals_ft"])
        ):
            add_issue(mid, "FINISHED_MATCH_MISSING_FT_SCORE")

    # Half-time scores cannot exceed final scores
    if (
        not pd.isna(scores["home_goals_ht"])
        and not pd.isna(scores["home_goals_ft"])
        and scores["home_goals_ht"] > scores["home_goals_ft"]
    ):
        add_issue(mid, "HOME_HT_SCORE_EXCEEDS_FT_SCORE")

    if (
        not pd.isna(scores["away_goals_ht"])
        and not pd.isna(scores["away_goals_ft"])
        and scores["away_goals_ht"] > scores["away_goals_ft"]
    ):
        add_issue(mid, "AWAY_HT_SCORE_EXCEEDS_FT_SCORE")

    # Attendance
    attendance = pd.to_numeric(
        pd.Series([row.get("attendance")]),
        errors="coerce"
    ).iloc[0]

    if not pd.isna(attendance) and attendance < 0:
        add_issue(mid, "NEGATIVE_ATTENDANCE")

# --------------------------------------------------
# DUPLICATE MATCH IDS
# --------------------------------------------------

duplicate_ids = matches[
    matches["match_id"].duplicated(keep=False)
]["match_id"].dropna().unique()

for mid in duplicate_ids:
    add_issue(mid, "DUPLICATE_MATCH_ID")

# --------------------------------------------------
# OUTPUT
# --------------------------------------------------

issue_df = pd.DataFrame(issues)

if issue_df.empty:
    issue_df = pd.DataFrame(
        columns=["match_id", "issue", "severity", "details"]
    )

issue_df.to_csv(
    BASE / "final_match_quality_issues.csv",
    index=False
)

summary = (
    issue_df.groupby(["issue", "severity"])
    .size()
    .reset_index(name="count")
    if not issue_df.empty
    else pd.DataFrame(columns=["issue", "severity", "count"])
)

summary.to_csv(
    BASE / "final_match_quality_summary.csv",
    index=False
)

affected = issue_df["match_id"].nunique() if not issue_df.empty else 0

print("=" * 75)
print("FINAL MATCH LOGICAL AND FOREIGN-KEY AUDIT")
print("=" * 75)

print("\nTOTAL MATCHES:", len(matches))
print("UNIQUE MATCH IDS:", matches["match_id"].nunique())
print("DUPLICATE MATCH IDS:", len(duplicate_ids))
print("TOTAL ISSUES:", len(issue_df))
print("AFFECTED MATCHES:", affected)

if not issue_df.empty:
    print("\nISSUE BREAKDOWN:")
    print(
        issue_df.groupby(["issue", "severity"])
        .size()
        .to_string()
    )
else:
    print("\nNO MATCH-LEVEL ISSUES FOUND.")

print("\nOUTPUT FILES:")
print("1. final_match_quality_issues.csv")
print("2. final_match_quality_summary.csv")

print("\nSOURCE FILES MODIFIED: NO")
print("=" * 75)
