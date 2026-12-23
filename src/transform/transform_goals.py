import argparse
import json
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_OUT_DIR = PROJECT_ROOT / "data" / "processed"
DEFAULT_REFERENCE_DIR = PROJECT_ROOT / "data" / "processed"

GOAL_COLUMNS = [
    "goal_id", "match_id", "league_shortcut", "season_start_year",
    "home_team_id", "away_team_id", "scoring_team_id",
    "goal_getter_id", "goal_getter_name", "match_minute",
    "score_team1", "score_team2", "is_penalty", "is_own_goal",
    "is_overtime", "comment"
]

MATCH_COLUMNS = [
    "match_id", "league_shortcut", "season_start_year",
    "is_finished", "goal_event_count", "home_goals_ft", "away_goals_ft"
]

ISSUE_COLUMNS = ["match_id", "goal_id", "issue", "details"]

RECONCILIATION_COLUMNS = [
    "match_id", "league_shortcut", "season_start_year",
    "is_finished", "goal_event_count", "home_goals_ft",
    "away_goals_ft", "goal_count_matches_score",
    "last_event_score_matches_ft"
]

INTEGER_COLUMNS = [
    "goal_id", "match_id", "season_start_year",
    "home_team_id", "away_team_id", "scoring_team_id",
    "goal_getter_id", "match_minute", "score_team1", "score_team2"
]


def load_raw_matches(raw_dir):
    files = sorted(raw_dir.glob("*.json"))

    if not files:
        raise FileNotFoundError(
            f"No raw JSON files found in: {raw_dir}"
        )

    all_matches = []

    for file in files:
        with file.open("r", encoding="utf-8") as handle:
            matches = json.load(handle)

        if not isinstance(matches, list):
            raise ValueError(
                f"Expected a JSON list in {file}, got {type(matches).__name__}"
            )

        all_matches.extend(matches)

    return all_matches


def extract_goal_data(matches):
    goal_rows = []
    match_rows = []
    issues = []

    for match in matches:
        match_id = match.get("matchID")
        team1 = (match.get("team1") or {}).get("teamId")
        team2 = (match.get("team2") or {}).get("teamId")
        goals = match.get("goals") or []
        results = match.get("matchResults") or []

        final_result = next(
            (
                result for result in results
                if result.get("resultName") == "Endergebnis"
                or result.get("resultTypeID") == 2
            ),
            None
        )

        ft1 = (final_result or {}).get("pointsTeam1")
        ft2 = (final_result or {}).get("pointsTeam2")

        for index, goal in enumerate(goals, start=1):
            goal_id = goal.get("goalID")

            goal_rows.append({
                "goal_id": goal_id,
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
                    "goal_id": goal_id,
                    "issue": "SCORING_TEAM_NOT_IN_MATCH",
                    "details": str(scoring_team)
                })

            score1 = goal.get("scoreTeam1")
            score2 = goal.get("scoreTeam2")

            if score1 is not None and score2 is not None:
                if int(score1) + int(score2) != index:
                    issues.append({
                        "match_id": match_id,
                        "goal_id": goal_id,
                        "issue": "GOAL_SCORE_SEQUENCE_MISMATCH",
                        "details": f"Event {index}, score {score1}-{score2}"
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

    goals_df = pd.DataFrame(goal_rows, columns=GOAL_COLUMNS)
    matches_df = pd.DataFrame(match_rows, columns=MATCH_COLUMNS)

    goals_df["comment"] = goals_df["comment"].map(
        lambda value: value.strip() if isinstance(value, str) else value
    )

    for column in INTEGER_COLUMNS:
        goals_df[column] = pd.to_numeric(
            goals_df[column], errors="coerce"
        ).astype("Int64")

    return goals_df, matches_df, issues


def validate_goal_ids(goals_df, issues):
    duplicate_mask = goals_df.duplicated(
        subset=["match_id", "goal_id"], keep=False
    )

    for _, row in goals_df[duplicate_mask].iterrows():
        issues.append({
            "match_id": row["match_id"],
            "goal_id": row["goal_id"],
            "issue": "DUPLICATE_MATCH_GOAL_ID",
            "details": "Duplicate goal ID within match"
        })

    missing_mask = goals_df["goal_id"].isna()

    for _, row in goals_df[missing_mask].iterrows():
        issues.append({
            "match_id": row["match_id"],
            "goal_id": None,
            "issue": "MISSING_GOAL_ID",
            "details": "Goal ID is missing"
        })

    return duplicate_mask


def reconcile_matches(matches_df, goals_df, issues):
    reconciliation = []

    goal_groups = {
        match_id: group
        for match_id, group in goals_df.groupby("match_id", dropna=False)
    }

    for _, match in matches_df.iterrows():
        match_id = match["match_id"]
        actual_goals = goal_groups.get(match_id)

        if actual_goals is None:
            actual_goals = goals_df.iloc[0:0]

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

                if (
                    pd.notna(last_goal["score_team1"])
                    and pd.notna(last_goal["score_team2"])
                ):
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

    reconciliation_df = pd.DataFrame(
        reconciliation, columns=RECONCILIATION_COLUMNS
    )

    for _, row in reconciliation_df.iterrows():
        is_finished = (
            pd.notna(row["is_finished"]) and bool(row["is_finished"])
        )

        if not is_finished:
            continue

        if (
            pd.notna(row["goal_count_matches_score"])
            and not bool(row["goal_count_matches_score"])
        ):
            issues.append({
                "match_id": row["match_id"],
                "goal_id": None,
                "issue": "GOAL_COUNT_FT_SCORE_MISMATCH",
                "details": (
                    f'Events={row["goal_event_count"]}, '
                    f'FT={row["home_goals_ft"]}-{row["away_goals_ft"]}'
                )
            })

        if (
            pd.notna(row["last_event_score_matches_ft"])
            and not bool(row["last_event_score_matches_ft"])
        ):
            issues.append({
                "match_id": row["match_id"],
                "goal_id": None,
                "issue": "LAST_GOAL_SCORE_FT_MISMATCH",
                "details": "Last goal score differs from final score"
            })

    return reconciliation_df


def validate_foreign_keys(goals_df, issues, reference_dir):
    match_file = reference_dir / "fact_match.csv"
    team_file = reference_dir / "dim_team.csv"

    if not match_file.exists():
        raise FileNotFoundError(f"Reference file not found: {match_file}")

    if not team_file.exists():
        raise FileNotFoundError(f"Reference file not found: {team_file}")

    fact_matches = pd.read_csv(match_file)
    dim_teams = pd.read_csv(team_file)

    valid_match_ids = set(
        fact_matches["match_id"].dropna().astype(int)
    )
    valid_team_ids = set(
        dim_teams["team_id"].dropna().astype(int)
    )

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


def build_summary(matches_df, goals_df, duplicate_mask,
                  reconciliation_df, issues_df):
    count_mismatch = reconciliation_df[
        "goal_count_matches_score"
    ].map(
        lambda value: pd.notna(value) and not bool(value)
    )

    last_score_mismatch = reconciliation_df[
        "last_event_score_matches_ft"
    ].map(
        lambda value: pd.notna(value) and not bool(value)
    )

    summary = {
        "RAW_MATCHES_PROCESSED": len(matches_df),
        "GOAL_EVENTS_EXTRACTED": len(goals_df),
        "UNIQUE_GOAL_IDS": goals_df["goal_id"].nunique(),
        "MISSING_GOAL_IDS": int(goals_df["goal_id"].isna().sum()),
        "DUPLICATE_GOAL_ROWS": int(duplicate_mask.sum()),
        "MATCHES_WITH_GOAL_COUNT_MISMATCH": int(count_mismatch.sum()),
        "MATCHES_WITH_LAST_SCORE_MISMATCH": int(last_score_mismatch.sum()),
        "TOTAL_QUALITY_ISSUES": len(issues_df)
    }

    return pd.DataFrame(
        list(summary.items()), columns=["check", "count"]
    )


def transform_goals(raw_dir, output_dir, reference_dir):
    raw_dir = Path(raw_dir).expanduser().resolve()
    output_dir = Path(output_dir).expanduser().resolve()
    reference_dir = Path(reference_dir).expanduser().resolve()

    if not raw_dir.is_dir():
        raise NotADirectoryError(f"Raw directory not found: {raw_dir}")

    matches = load_raw_matches(raw_dir)

    goals_df, matches_df, issues = extract_goal_data(matches)

    duplicate_mask = validate_goal_ids(goals_df, issues)

    reconciliation_df = reconcile_matches(
        matches_df, goals_df, issues
    )

    validate_foreign_keys(
        goals_df, issues, reference_dir
    )

    issues_df = pd.DataFrame(issues, columns=ISSUE_COLUMNS)

    summary_df = build_summary(
        matches_df, goals_df, duplicate_mask,
        reconciliation_df, issues_df
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    goals_df.to_csv(output_dir / "fact_goal.csv", index=False)
    reconciliation_df.to_csv(
        output_dir / "match_goal_reconciliation.csv", index=False
    )
    issues_df.to_csv(
        output_dir / "goal_data_quality_issues.csv", index=False
    )
    summary_df.to_csv(
        output_dir / "goal_data_quality_summary.csv", index=False
    )

    print("=" * 65)
    print("GOAL TRANSFORMATION COMPLETED")
    print("=" * 65)
    print(summary_df.to_string(index=False))

    print("\nISSUE BREAKDOWN:")
    if issues_df.empty:
        print("No issues detected.")
    else:
        print(issues_df["issue"].value_counts().to_string())

    print("\nOUTPUT DIRECTORY:")
    print(output_dir)

    for filename in [
        "fact_goal.csv",
        "match_goal_reconciliation.csv",
        "goal_data_quality_issues.csv",
        "goal_data_quality_summary.csv"
    ]:
        print(f"- {output_dir / filename}")

    return summary_df


def main():
    parser = argparse.ArgumentParser(
        description="Transform Bundesliga raw goal events into processed CSV files."
    )

    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=DEFAULT_RAW_DIR,
        help="Directory containing raw match JSON files."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Directory where transformed CSV files will be written."
    )
    parser.add_argument(
        "--reference-dir",
        type=Path,
        default=DEFAULT_REFERENCE_DIR,
        help="Directory containing fact_match.csv and dim_team.csv."
    )

    args = parser.parse_args()

    transform_goals(
        raw_dir=args.raw_dir,
        output_dir=args.output_dir,
        reference_dir=args.reference_dir
    )


if __name__ == "__main__":
    main()
