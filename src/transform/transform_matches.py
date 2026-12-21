import argparse
import json
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def normalize_result_name(result):
    """Normalize API result names for historical compatibility."""
    return (result.get("resultName") or "").strip().lower()


def get_full_time_result(match):
    """Identify the official full-time result."""
    results = match.get("matchResults") or []

    for result in results:
        if normalize_result_name(result) == "endergebnis":
            return result

    for result in results:
        if result.get("resultTypeID") == 2:
            return result

    return None


def get_half_time_result(match):
    """Identify the half-time result."""
    results = match.get("matchResults") or []

    for result in results:
        if normalize_result_name(result) in {
            "halbzeit",
            "halbzeitergebnis",
        }:
            return result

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
            half_time.get("pointsTeam1") if half_time else None
        ),
        "away_goals_ht": (
            half_time.get("pointsTeam2") if half_time else None
        ),
        "home_goals_ft": full_time.get("pointsTeam1"),
        "away_goals_ft": full_time.get("pointsTeam2"),
        "is_finished": match.get("matchIsFinished"),
        "attendance": match.get("numberOfViewers"),
        "venue_id": location.get("locationID"),
        "last_update_utc": match.get("lastUpdateDateTime"),
    }


def load_raw_file(file_path):
    """Load and validate the basic structure of one raw JSON file."""
    with Path(file_path).open("r", encoding="utf-8") as file:
        matches = json.load(file)

    if not isinstance(matches, list):
        raise ValueError(
            f"JSON root is not a list: {Path(file_path).name}"
        )

    return matches


def transform_all_matches(
    raw_dir=RAW_DIR,
    output_path=None,
    files=None,
):
    """
    Transform all raw files or a selected subset.

    A selected subset requires an explicit output_path to prevent
    accidental overwriting of the complete fact_match.csv.
    """
    raw_dir = Path(raw_dir)

    if files is not None and output_path is None:
        raise ValueError(
            "An explicit output_path is required when transforming "
            "selected files."
        )

    if files is None:
        raw_files = sorted(raw_dir.glob("*.json"))
    else:
        raw_files = [raw_dir / filename for filename in files]

    if not raw_files:
        raise ValueError(f"No raw JSON files found in {raw_dir}")

    transformed_records = []

    for file_path in raw_files:
        if not file_path.exists():
            raise FileNotFoundError(
                f"Raw file not found: {file_path}"
            )

        print(f"Processing: {file_path.name}")

        matches = load_raw_file(file_path)

        for index, match in enumerate(matches):
            if not isinstance(match, dict):
                raise ValueError(
                    f"Invalid match object in {file_path.name}, "
                    f"index {index}"
                )

            transformed_records.append(transform_match(match))

    df = pd.DataFrame(transformed_records)

    df["kickoff_utc"] = pd.to_datetime(
        df["kickoff_utc"],
        utc=True,
        errors="coerce",
    )

    df["last_update_utc"] = pd.to_datetime(
        df["last_update_utc"],
        utc=True,
        errors="coerce",
    )

    if output_path is None:
        output_path = PROCESSED_DIR / "fact_match.csv"
    else:
        output_path = Path(output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)

    print("\n" + "=" * 60)
    print("MATCH TRANSFORMATION COMPLETED")
    print("=" * 60)
    print(f"Files processed: {len(raw_files)}")
    print(f"Total transformed matches: {len(df)}")
    print(f"Unique match IDs: {df['match_id'].nunique()}")
    print(
        f"Missing half-time scores: "
        f"{df['home_goals_ht'].isna().sum()}"
    )
    print(f"Missing venue IDs: {df['venue_id'].isna().sum()}")
    print(f"Missing attendance: {df['attendance'].isna().sum()}")
    print(
        f"Duplicate match IDs: "
        f"{df['match_id'].duplicated().sum()}"
    )
    print(f"Output file: {output_path}")

    return df


def main():
    parser = argparse.ArgumentParser(
        description="Transform raw OpenLigaDB match JSON into fact_match."
    )

    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=RAW_DIR,
    )

    parser.add_argument(
        "--files",
        nargs="+",
        help="Specific raw JSON filenames to transform.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        help="Explicit output CSV path. Required with --files.",
    )

    args = parser.parse_args()

    if args.files and args.output is None:
        parser.error("--output is required when using --files")

    transform_all_matches(
        raw_dir=args.raw_dir,
        output_path=args.output,
        files=args.files,
    )


if __name__ == "__main__":
    main()
