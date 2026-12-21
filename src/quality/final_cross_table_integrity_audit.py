import pandas as pd
from pathlib import Path

BASE = Path("data/processed")

# ==================================================
# 1. LOAD TABLES
# ==================================================

matches = pd.read_csv(BASE / "fact_match.csv")
teams = pd.read_csv(BASE / "dim_team.csv")
venues = pd.read_csv(BASE / "dim_venue_final.csv")
goals = pd.read_csv(BASE / "fact_goal.csv")

issues = []

def add_issue(table, issue, count, details=""):
    issues.append({
        "table": table,
        "issue": issue,
        "count": int(count),
        "details": details
    })

def normalize_id(series):
    def convert(value):
        if pd.isna(value):
            return None
        try:
            return str(int(float(value)))
        except (ValueError, TypeError):
            return str(value).strip()

    return series.map(convert)

# ==================================================
# 2. PRIMARY KEY VALIDATION
# ==================================================

primary_key_checks = [
    ("dim_team", teams, "team_id"),
    ("dim_venue", venues, "venue_id"),
    ("fact_match", matches, "match_id"),
]

for table_name, df, column in primary_key_checks:

    if column not in df.columns:
        add_issue(
            table_name,
            "MISSING_PRIMARY_KEY_COLUMN",
            1,
            column
        )
        continue

    missing = int(df[column].isna().sum())
    duplicates = int(df[column].dropna().duplicated().sum())

    if missing:
        add_issue(
            table_name,
            "MISSING_PRIMARY_KEYS",
            missing,
            column
        )

    if duplicates:
        add_issue(
            table_name,
            "DUPLICATE_PRIMARY_KEYS",
            duplicates,
            column
        )

# ==================================================
# 3. MATCH -> TEAM FOREIGN KEYS
# ==================================================

team_ids = set(
    normalize_id(teams["team_id"]).dropna()
)

home_ids = normalize_id(matches["home_team_id"])
away_ids = normalize_id(matches["away_team_id"])

missing_home_ids = int(home_ids.isna().sum())
missing_away_ids = int(away_ids.isna().sum())

orphan_home = int(
    (home_ids.notna() & ~home_ids.isin(team_ids)).sum()
)

orphan_away = int(
    (away_ids.notna() & ~away_ids.isin(team_ids)).sum()
)

if missing_home_ids:
    add_issue(
        "fact_match",
        "MISSING_HOME_TEAM_REFERENCES",
        missing_home_ids
    )

if missing_away_ids:
    add_issue(
        "fact_match",
        "MISSING_AWAY_TEAM_REFERENCES",
        missing_away_ids
    )

if orphan_home:
    add_issue(
        "fact_match",
        "ORPHAN_HOME_TEAM_REFERENCES",
        orphan_home
    )

if orphan_away:
    add_issue(
        "fact_match",
        "ORPHAN_AWAY_TEAM_REFERENCES",
        orphan_away
    )

# ==================================================
# 4. MATCH -> VENUE FOREIGN KEYS
# ==================================================

venue_ids = set(
    normalize_id(venues["venue_id"]).dropna()
)

match_venue_ids = normalize_id(matches["venue_id"])

missing_venue_ids = int(match_venue_ids.isna().sum())

orphan_venues = int(
    (
        match_venue_ids.notna()
        & ~match_venue_ids.isin(venue_ids)
    ).sum()
)

if orphan_venues:
    add_issue(
        "fact_match",
        "ORPHAN_VENUE_REFERENCES",
        orphan_venues
    )

# Missing venue IDs are a source coverage limitation,
# not an orphan foreign-key reference.

# ==================================================
# 5. GOAL -> MATCH FOREIGN KEYS
# ==================================================

match_ids = set(
    normalize_id(matches["match_id"]).dropna()
)

goal_match_ids = normalize_id(goals["match_id"])

missing_goal_match_ids = int(goal_match_ids.isna().sum())

orphan_goal_matches = int(
    (
        goal_match_ids.notna()
        & ~goal_match_ids.isin(match_ids)
    ).sum()
)

if missing_goal_match_ids:
    add_issue(
        "fact_goal",
        "MISSING_MATCH_REFERENCES",
        missing_goal_match_ids
    )

if orphan_goal_matches:
    add_issue(
        "fact_goal",
        "ORPHAN_MATCH_REFERENCES",
        orphan_goal_matches
    )

# ==================================================
# 6. GOAL PRIMARY KEY VALIDATION
# ==================================================

goal_id_column = next(
    (
        column
        for column in ["goal_id", "goalID"]
        if column in goals.columns
    ),
    None
)

if goal_id_column is None:

    add_issue(
        "fact_goal",
        "GOAL_ID_COLUMN_NOT_FOUND",
        1
    )

else:

    missing_goal_ids = int(goals[goal_id_column].isna().sum())

    duplicate_goal_ids = int(
        goals[goal_id_column]
        .dropna()
        .duplicated()
        .sum()
    )

    if missing_goal_ids:
        add_issue(
            "fact_goal",
            "MISSING_GOAL_IDS",
            missing_goal_ids
        )

    if duplicate_goal_ids:
        add_issue(
            "fact_goal",
            "DUPLICATE_GOAL_IDS",
            duplicate_goal_ids
        )

# ==================================================
# 7. GOAL -> SCORING TEAM VALIDATION
# ==================================================

scoring_column = next(
    (
        column
        for column in ["scoring_team_id", "scoringTeamId"]
        if column in goals.columns
    ),
    None
)

scoring_team_check_performed = False
missing_scoring_team = 0
invalid_scoring_team = 0

if scoring_column is None:

    add_issue(
        "fact_goal",
        "SCORING_TEAM_COLUMN_NOT_FOUND",
        1
    )

else:

    scoring_team_check_performed = True

    # Build an isolated match-to-team reference table.
    match_team_map = matches[
        ["match_id", "home_team_id", "away_team_id"]
    ].copy()

    match_team_map["match_id"] = normalize_id(
        match_team_map["match_id"]
    )

    match_team_map["home_team_id"] = normalize_id(
        match_team_map["home_team_id"]
    )

    match_team_map["away_team_id"] = normalize_id(
        match_team_map["away_team_id"]
    )

    # Rename columns to prevent merge collisions.
    match_team_map = match_team_map.rename(
        columns={
            "home_team_id": "_match_home_team_id",
            "away_team_id": "_match_away_team_id"
        }
    )

    goal_check = goals.copy()

    goal_check["match_id"] = normalize_id(
        goal_check["match_id"]
    )

    goal_check["_scoring_team"] = normalize_id(
        goal_check[scoring_column]
    )

    goal_check = goal_check.merge(
        match_team_map,
        on="match_id",
        how="left",
        validate="many_to_one"
    )

    has_scoring_team = goal_check["_scoring_team"].notna()

    has_match_reference = (
        goal_check["_match_home_team_id"].notna()
        & goal_check["_match_away_team_id"].notna()
    )

    valid_scoring_team = (
        goal_check["_scoring_team"].eq(
            goal_check["_match_home_team_id"]
        )
        | goal_check["_scoring_team"].eq(
            goal_check["_match_away_team_id"]
        )
    )

    missing_scoring_team = int(
        (~has_scoring_team).sum()
    )

    invalid_scoring_team = int(
        (
            has_scoring_team
            & has_match_reference
            & ~valid_scoring_team
        ).sum()
    )

    if missing_scoring_team:
        add_issue(
            "fact_goal",
            "MISSING_SCORING_TEAM",
            missing_scoring_team
        )

    if invalid_scoring_team:
        add_issue(
            "fact_goal",
            "SCORING_TEAM_NOT_IN_MATCH",
            invalid_scoring_team
        )

# ==================================================
# 8. GOAL EVENT COVERAGE
# ==================================================

matches_with_goal_events = int(
    goal_match_ids.dropna().nunique()
)

matches_without_goal_events = (
    len(matches) - matches_with_goal_events
)

# ==================================================
# 9. PREPARE ISSUE REPORT
# ==================================================

issue_df = pd.DataFrame(
    issues,
    columns=[
        "table",
        "issue",
        "count",
        "details"
    ]
)

issue_df.to_csv(
    BASE / "final_cross_table_integrity_issues.csv",
    index=False
)

# ==================================================
# 10. SUMMARY REPORT
# ==================================================

summary = pd.DataFrame([
    ("TOTAL_MATCHES", len(matches)),
    ("TOTAL_TEAMS", len(teams)),
    ("TOTAL_VENUES", len(venues)),
    ("TOTAL_GOAL_EVENTS", len(goals)),
    ("MATCHES_WITH_GOAL_EVENTS", matches_with_goal_events),
    ("MATCHES_WITHOUT_GOAL_EVENTS", matches_without_goal_events),
    ("MATCHES_WITH_MISSING_VENUE_ID", missing_venue_ids),
    ("ORPHAN_VENUE_REFERENCES", orphan_venues),
    ("ORPHAN_HOME_TEAM_REFERENCES", orphan_home),
    ("ORPHAN_AWAY_TEAM_REFERENCES", orphan_away),
    ("ORPHAN_GOAL_MATCH_REFERENCES", orphan_goal_matches),
    ("MISSING_GOAL_MATCH_REFERENCES", missing_goal_match_ids),
    ("MISSING_SCORING_TEAM_EVENTS", missing_scoring_team),
    ("INVALID_SCORING_TEAM_EVENTS", invalid_scoring_team),
    ("SCORING_TEAM_CHECK_PERFORMED", scoring_team_check_performed),
    ("TOTAL_ISSUE_TYPES", len(issue_df))
], columns=["metric", "value"])

summary.to_csv(
    BASE / "final_cross_table_integrity_summary.csv",
    index=False
)

# ==================================================
# 11. FINAL TERMINAL REPORT
# ==================================================

print("=" * 75)
print("FINAL CROSS-TABLE INTEGRITY AUDIT")
print("=" * 75)

print("\nTABLE COUNTS:")
print("Matches:", len(matches))
print("Teams:", len(teams))
print("Venues:", len(venues))
print("Goal events:", len(goals))

print("\nPRIMARY KEY CHECKS:")
print("Unique match IDs:", matches["match_id"].nunique())
print("Unique team IDs:", teams["team_id"].nunique())
print("Unique venue IDs:", venues["venue_id"].nunique())

print("\nFOREIGN KEY CHECKS:")
print("Orphan home team references:", orphan_home)
print("Orphan away team references:", orphan_away)
print("Orphan venue references:", orphan_venues)
print("Orphan goal-to-match references:", orphan_goal_matches)

print("\nGOAL SCORING TEAM CHECK:")
print("Validation performed:", scoring_team_check_performed)
print("Missing scoring team:", missing_scoring_team)
print("Invalid scoring team:", invalid_scoring_team)

print("\nDATA COVERAGE:")
print("Matches with goal events:", matches_with_goal_events)
print("Matches without goal events:", matches_without_goal_events)
print("Matches with missing venue IDs:", missing_venue_ids)

print("\nINTEGRITY ISSUES:")

if issue_df.empty:
    print("NO CROSS-TABLE INTEGRITY ISSUES FOUND.")
else:
    print(issue_df.to_string(index=False))

print("\nOUTPUT FILES:")
print("1. final_cross_table_integrity_issues.csv")
print("2. final_cross_table_integrity_summary.csv")

print("\nSOURCE FILES MODIFIED: NO")
print("=" * 75)
