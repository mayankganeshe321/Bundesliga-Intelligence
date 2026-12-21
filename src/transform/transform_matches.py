
import json
from pathlib import Path

import pandas as pd


RAW_DIR = Path("data/raw")
PROCESSED_DIR = Path("data/processed")

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def normalize_result_name(result):
    """Normalize API result names for historical compatibility."""
    return (
        result.get("resultName") or ""
    ).strip().lower()


def get_full_time_result(match):
    """Identify the official full-time result."""

    results = match.get("matchResults") or []

    # Prefer the result name because historical API records
    # may use resultTypeID = 0 for every result.
    for result in results:
        if normalize_result_name(result) == "endergebnis":
            return result

    # Fallback for modern API records.
    for result in results:
        if result.get("resultTypeID") == 2:
            return result

    return None


def get_half_time_result(match):
    """Identify the half-time result."""

    results = match.get("matchResults") or []

    # Historical and modern result names.
    for result in results:
        if normalize_result_name(result) in {
            "halbzeit",
            "halbzeitergebnis",
        }:
            return result

    # Fallback for modern API records.
    for result in results:
        if result.get("resultTypeID") == 1:
            return result

    return None


def transform_match(match):

    full_time = get_full_time_result(match)
    half_time = get_half_time_result(match)

    if full_time is None:
        raise ValueError(
            f"Full-time result missing for match {match.get('matchID')}"
        )

    team1 = match.get("team1") or {}
    team2 = match.get("team2") or {}
    group = match.get("group") or {}
    location = match.get("location") or {}

    return {
        "match_id": match.get("matchID"),
        "league_shortcut": match.get("leagueShortcut"),
        "season_start_year": match.get("leagueSeason"),
        "matchday": group.get("groupOrderID"),
        "kickoff_utc": match.get("matchDateTimeUTC"),

        "home_team_id": team1.get("teamId"),
        "away_team_id": team2.get("teamId"),

        "home_goals_ht": (
            half_time.get("pointsTeam1")
            if half_time else None
        ),
        "away_goals_ht": (
            half_time.get("pointsTeam2")
            if half_time else None
        ),

        "home_goals_ft": full_time.get("pointsTeam1"),
        "away_goals_ft": full_time.get("pointsTeam2"),

        "is_finished": match.get("matchIsFinished"),
        "attendance": match.get("numberOfViewers"),
        "venue_id": location.get("locationID"),
        "last_update_utc": match.get("lastUpdateDateTime"),
    }


def transform_all_matches():

    raw_files = sorted(RAW_DIR.glob("*.json"))

    if len(raw_files) != 32:
        raise ValueError(
            f"Expected 32 raw files, found {len(raw_files)}"
        )

    transformed_records = []

    for file_path in raw_files:

        print(f"Processing: {file_path.name}")

        with file_path.open("r", encoding="utf-8") as file:
            matches = json.load(file)

        for match in matches:
            transformed_records.append(
                transform_match(match)
            )

    df = pd.DataFrame(transformed_records)

    # Convert timestamps into proper UTC datetime values.
    df["kickoff_utc"] = pd.to_datetime(
        df["kickoff_utc"],
        utc=True,
        errors="coerce"
    )

    df["last_update_utc"] = pd.to_datetime(
        df["last_update_utc"],
        utc=True,
        errors="coerce"
    )

    output_path = PROCESSED_DIR / "fact_match.csv"

    df.to_csv(output_path, index=False)

    print("\n" + "=" * 60)
    print("MATCH TRANSFORMATION COMPLETED")
    print("=" * 60)

    print(f"Total transformed matches: {len(df)}")
    print(f"Unique match IDs: {df['match_id'].nunique()}")
    print(f"Missing half-time scores: {df['home_goals_ht'].isna().sum()}")
    print(f"Missing venue IDs: {df['venue_id'].isna().sum()}")
    print(f"Missing attendance: {df['attendance'].isna().sum()}")
    print(f"Duplicate match IDs: {df['match_id'].duplicated().sum()}")
    print(f"Output file: {output_path}")

    print("\nFirst five transformed records:")
    print(df.head().to_string(index=False))

    return df


if __name__ == "__main__":
    transform_all_matches()
