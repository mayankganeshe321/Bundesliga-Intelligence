"""Central processed-data quality checks for Bundesliga Intelligence."""

import argparse
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "processed"
REPORT_DIR = ROOT / "reports" / "data_quality"

LEAGUES = {"bl1", "bl2"}
SEASONS = set(range(2010, 2026))


def _load_csv(filename):
    path = DATA_DIR / filename
    if not path.is_file():
        raise FileNotFoundError(f"Required DQ input missing: {path}")
    return pd.read_csv(path, low_memory=False)


def _sample_records(df, columns=None, limit=10):
    if df.empty:
        return []
    selected = df if columns is None else df[columns]
    return json.loads(
        selected.head(limit).to_json(orient="records", date_format="iso")
    )


def run_data_quality(data_dir=None, report_dir=None):
    """Run central DQ checks. Reads CSVs and writes reports only."""
    global DATA_DIR, REPORT_DIR

    if data_dir is not None:
        DATA_DIR = Path(data_dir)
    if report_dir is not None:
        REPORT_DIR = Path(report_dir)

    run_id = str(uuid.uuid4())
    checked_at = datetime.now(timezone.utc).isoformat()

    teams = _load_csv("dim_team.csv")
    venues = _load_csv("dim_venue_final.csv")
    matches = _load_csv("fact_match.csv")
    goals = _load_csv("fact_goal.csv")
    reconciliation = _load_csv("match_goal_reconciliation.csv")

    results = []

    def record(name, table, severity, issues, columns=None, note=None):
        count = len(issues)
        details = {
            "run_id": run_id,
            "checked_at": checked_at,
            "sample": _sample_records(issues, columns),
        }
        if note:
            details["note"] = note

        results.append({
            "check_name": name,
            "table_name": table,
            "severity": severity,
            "issue_count": count,
            "details": json.dumps(details, ensure_ascii=False),
            "checked_at": checked_at,
        })

    def null_issues(df, column):
        return df[df[column].isna()]

    def duplicate_issues(df, column):
        return df[df[column].duplicated(keep=False)]

    # 1?3: Dimension integrity
    record(
        "team_primary_key_missing", "dim_team", "ERROR",
        null_issues(teams, "team_id"), ["team_id", "team_name"]
    )
    record(
        "team_primary_key_duplicate", "dim_team", "ERROR",
        duplicate_issues(teams, "team_id"), ["team_id", "team_name"]
    )
    record(
        "team_required_names_missing", "dim_team", "ERROR",
        teams[
            teams["team_name"].isna()
            | teams["team_name"].astype("string").str.strip().eq("")
        ],
        ["team_id", "team_name", "short_name"]
    )

    # 4?5: Venue dimension integrity
    record(
        "venue_primary_key_missing", "dim_venue", "ERROR",
        null_issues(venues, "venue_id"), ["venue_id", "city", "stadium"]
    )
    record(
        "venue_primary_key_duplicate", "dim_venue", "ERROR",
        duplicate_issues(venues, "venue_id"), ["venue_id", "city", "stadium"]
    )

    # 6?11: Match integrity
    record(
        "match_primary_key_missing", "fact_match", "ERROR",
        null_issues(matches, "match_id"), ["match_id"]
    )
    record(
        "match_primary_key_duplicate", "fact_match", "ERROR",
        duplicate_issues(matches, "match_id"), ["match_id"]
    )

    invalid_league = matches[
        ~matches["league_shortcut"].isin(LEAGUES)
        | matches["league_shortcut"].isna()
    ]
    record(
        "match_invalid_league", "fact_match", "ERROR",
        invalid_league, ["match_id", "league_shortcut"]
    )

    invalid_season = matches[
        ~pd.to_numeric(matches["season_start_year"], errors="coerce").isin(SEASONS)
    ]
    record(
        "match_invalid_season", "fact_match", "ERROR",
        invalid_season, ["match_id", "season_start_year"]
    )

    same_teams = matches[
        matches["home_team_id"].eq(matches["away_team_id"])
    ]
    record(
        "match_same_home_away_team", "fact_match", "ERROR",
        same_teams, ["match_id", "home_team_id", "away_team_id"]
    )

    team_ids = set(teams["team_id"].dropna())
    invalid_match_teams = matches[
        ~matches["home_team_id"].isin(team_ids)
        | ~matches["away_team_id"].isin(team_ids)
    ]
    record(
        "match_team_foreign_key_invalid", "fact_match", "ERROR",
        invalid_match_teams,
        ["match_id", "home_team_id", "away_team_id"]
    )

    venue_ids = set(venues["venue_id"].dropna())
    invalid_venues = matches[
        matches["venue_id"].notna()
        & ~matches["venue_id"].isin(venue_ids)
    ]
    record(
        "match_venue_foreign_key_invalid", "fact_match", "ERROR",
        invalid_venues, ["match_id", "venue_id"]
    )

    # 12?15: Match domain and completeness
    score_columns = [
        "home_goals_ht", "away_goals_ht",
        "home_goals_ft", "away_goals_ft",
    ]
    negative_scores = matches[
        matches[score_columns].lt(0).any(axis=1)
    ]
    record(
        "match_negative_score", "fact_match", "ERROR",
        negative_scores, ["match_id"] + score_columns
    )

    finished_missing_score = matches[
        matches["is_finished"].eq(True)
        & (
            matches["home_goals_ft"].isna()
            | matches["away_goals_ft"].isna()
        )
    ]
    record(
        "finished_match_missing_full_time_score",
        "fact_match", "ERROR", finished_missing_score,
        ["match_id", "is_finished", "home_goals_ft", "away_goals_ft"]
    )

    missing_kickoff = matches[matches["kickoff_utc"].isna()]
    record(
        "match_kickoff_missing", "fact_match", "WARNING",
        missing_kickoff, ["match_id", "league_shortcut", "season_start_year"]
    )

    invalid_kickoff = matches[
        matches["kickoff_utc"].notna()
        & pd.to_datetime(matches["kickoff_utc"], errors="coerce", utc=True).isna()
    ]
    record(
        "match_kickoff_invalid", "fact_match", "ERROR",
        invalid_kickoff, ["match_id", "kickoff_utc"]
    )

    # 16?21: Goal event integrity
    record(
        "goal_primary_key_missing", "fact_goal", "ERROR",
        null_issues(goals, "goal_id"), ["goal_id", "match_id"]
    )
    record(
        "goal_primary_key_duplicate", "fact_goal", "ERROR",
        duplicate_issues(goals, "goal_id"), ["goal_id", "match_id"]
    )

    match_ids = set(matches["match_id"].dropna())
    orphan_goals = goals[~goals["match_id"].isin(match_ids)]
    record(
        "goal_match_foreign_key_invalid", "fact_goal", "ERROR",
        orphan_goals, ["goal_id", "match_id"]
    )

    goal_team_columns = ["home_team_id", "away_team_id"]
    invalid_goal_teams = goals[
        ~goals["home_team_id"].isin(team_ids)
        | ~goals["away_team_id"].isin(team_ids)
    ]
    record(
        "goal_match_team_foreign_key_invalid", "fact_goal", "ERROR",
        invalid_goal_teams, ["goal_id", "match_id"] + goal_team_columns
    )

    missing_scoring_team = goals[goals["scoring_team_id"].isna()]
    record(
        "goal_scoring_team_missing", "fact_goal", "WARNING",
        missing_scoring_team, ["goal_id", "match_id", "scoring_team_id"]
    )

    invalid_scoring_team = goals[
        goals["scoring_team_id"].notna()
        & ~goals["scoring_team_id"].isin(team_ids)
    ]
    record(
        "goal_scoring_team_foreign_key_invalid", "fact_goal", "ERROR",
        invalid_scoring_team,
        ["goal_id", "match_id", "scoring_team_id"]
    )

    invalid_goal_context = goals[
        goals["scoring_team_id"].notna()
        & ~(
            goals["scoring_team_id"].eq(goals["home_team_id"])
            | goals["scoring_team_id"].eq(goals["away_team_id"])
        )
    ]
    record(
        "goal_scoring_team_not_in_match", "fact_goal", "ERROR",
        invalid_goal_context,
        ["goal_id", "match_id", "home_team_id", "away_team_id", "scoring_team_id"]
    )

    invalid_minutes = goals[
        pd.to_numeric(goals["match_minute"], errors="coerce").lt(0)
    ]
    record(
        "goal_negative_match_minute", "fact_goal", "ERROR",
        invalid_minutes, ["goal_id", "match_id", "match_minute"]
    )

    negative_goal_scores = goals[
        goals[["score_team1", "score_team2"]].lt(0).any(axis=1)
    ]
    record(
        "goal_negative_score_state", "fact_goal", "ERROR",
        negative_goal_scores,
        ["goal_id", "match_id", "score_team1", "score_team2"]
    )

    # 22?24: Goal-to-match consistency
    match_context = matches[
        ["match_id", "league_shortcut", "season_start_year"]
    ].rename(columns={
        "league_shortcut": "match_league",
        "season_start_year": "match_season",
    })
    goal_context = goals.merge(
        match_context, on="match_id", how="inner"
    )
    context_mismatch = goal_context[
        goal_context["league_shortcut"].ne(goal_context["match_league"])
        | goal_context["season_start_year"].ne(goal_context["match_season"])
    ]
    record(
        "goal_match_league_season_mismatch", "fact_goal", "ERROR",
        context_mismatch,
        ["goal_id", "match_id", "league_shortcut", "season_start_year",
         "match_league", "match_season"]
    )

    bad_goal_count = reconciliation[
        reconciliation["is_finished"].eq(True)
        & ~reconciliation["goal_count_matches_score"].eq(True)
    ]
    record(
        "finished_match_goal_count_reconciliation",
        "fact_goal", "WARNING", bad_goal_count,
        ["match_id", "goal_event_count", "home_goals_ft", "away_goals_ft",
         "goal_count_matches_score"]
    )

    bad_last_score = reconciliation[
        reconciliation["is_finished"].eq(True)
        & ~reconciliation["last_event_score_matches_ft"].eq(True)
    ]
    record(
        "finished_match_last_goal_score_reconciliation",
        "fact_goal", "WARNING", bad_last_score,
        ["match_id", "home_goals_ft", "away_goals_ft",
         "last_event_score_matches_ft"]
    )

    # 25?26: Optional source completeness
    missing_attendance = matches[matches["attendance"].isna()]
    record(
        "match_attendance_missing", "fact_match", "WARNING",
        missing_attendance, ["match_id", "league_shortcut", "season_start_year"]
    )

    missing_venue = matches[matches["venue_id"].isna()]
    record(
        "match_venue_missing", "fact_match", "WARNING",
        missing_venue, ["match_id", "league_shortcut", "season_start_year"]
    )

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    results_df = pd.DataFrame(results)
    results_df.to_csv(REPORT_DIR / "dq_results.csv", index=False)

    json_output = {
        "run_id": run_id,
        "checked_at": checked_at,
        "total_checks": len(results),
        "error_checks": sum(r["severity"] == "ERROR" for r in results),
        "warning_checks": sum(r["severity"] == "WARNING" for r in results),
        "total_issues": sum(r["issue_count"] for r in results),
        "results": [
            {
                **r,
                "details": json.loads(r["details"]),
            }
            for r in results
        ],
    }
    (REPORT_DIR / "dq_results.json").write_text(
        json.dumps(json_output, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    errors = [r for r in results if r["severity"] == "ERROR" and r["issue_count"]]
    warnings = [r for r in results if r["severity"] == "WARNING" and r["issue_count"]]

    print("=" * 75)
    print("BUNDESLIGA CENTRAL DATA QUALITY REPORT")
    print("=" * 75)
    print(f"Run ID: {run_id}")
    print(f"Checks executed: {len(results)}")
    print(f"ERROR checks with issues: {len(errors)}")
    print(f"WARNING checks with issues: {len(warnings)}")
    print(f"Total ERROR issues: {sum(r['issue_count'] for r in errors)}")
    print(f"Total WARNING issues: {sum(r['issue_count'] for r in warnings)}")
    print("-" * 75)

    for result in results:
        status = "PASS" if result["issue_count"] == 0 else "ISSUES"
        print(
            f"{status:7} | {result['severity']:7} | "
            f"{result['check_name']}: {result['issue_count']}"
        )

    print("-" * 75)
    print(f"Reports saved to: {REPORT_DIR}")

    return {
        "run_id": run_id,
        "results": results,
        "has_errors": bool(errors),
        "error_count": sum(r["issue_count"] for r in errors),
        "warning_count": sum(r["issue_count"] for r in warnings),
    }


def main():
    parser = argparse.ArgumentParser(description="Run central Bundesliga DQ checks.")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--report-dir", type=Path, default=REPORT_DIR)
    args = parser.parse_args()

    result = run_data_quality(args.data_dir, args.report_dir)
    if result["has_errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
