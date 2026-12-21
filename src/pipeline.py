"""Bundesliga Match Intelligence: full-snapshot ETL orchestrator."""

import argparse
from pathlib import Path

import pandas as pd

from src.extract.fetch_matches import fetch_seasons
from src.quality.validate_raw import validate_raw_files, print_summary
from src.transform.transform_matches import transform_all_matches
from src.transform.transform_teams import transform_teams
from src.transform.transform_goals import transform_goals


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

LEAGUES = ["bl1", "bl2"]
SEASONS = list(range(2010, 2026))

EXPECTED_COUNTS = {
    "dim_team.csv": ("team_id", 55),
    "dim_venue_final.csv": ("venue_id", 274),
    "fact_match.csv": ("match_id", 9792),
    "fact_goal.csv": ("goal_id", 27983),
}


def fetch_missing_raw_files(refresh=False, delay=1):
    """Fetch missing seasons only when explicitly requested."""
    print("\n[EXTRACTION] Fetching requested season files")

    results = fetch_seasons(
        leagues=LEAGUES,
        seasons=SEASONS,
        raw_dir=RAW_DIR,
        refresh=refresh,
        delay=delay,
    )

    errors = [r for r in results if r["status"] == "ERROR"]
    if errors:
        raise RuntimeError(f"Extraction errors: {errors}")

    return results


def validate_raw_data():
    """Validate all 32 expected raw seasons."""
    print("\n[1/4] RAW DATA VALIDATION")

    results = validate_raw_files(
        raw_dir=RAW_DIR,
        expected_matches=306,
        require_all_finished=True,
    )
    print_summary(results)

    expected_files = {
        f"{league}_{season}.json"
        for league in LEAGUES
        for season in SEASONS
    }
    actual_files = {r["file"] for r in results}

    missing = sorted(expected_files - actual_files)
    failed = [r["file"] for r in results if r["status"] != "PASS"]

    if missing or failed or len(results) != len(expected_files):
        raise RuntimeError(
            f"Raw validation failed. Missing={missing}; failed={failed}"
        )

    return results


def transform_data():
    """Transform in dependency order; preserve curated venue mapping."""
    print("\n[2/4] MATCH TRANSFORMATION")
    matches = transform_all_matches(
        raw_dir=RAW_DIR,
        output_path=PROCESSED_DIR / "fact_match.csv",
    )

    print("\n[3/4] TEAM TRANSFORMATION")
    teams = transform_teams(
        raw_dir=RAW_DIR,
        output_path=PROCESSED_DIR / "dim_team.csv",
    )

    # Do not call transform_venues().
    # dim_venue_final.csv is manually curated and must remain untouched.
    curated_venues = PROCESSED_DIR / "dim_venue_final.csv"
    if not curated_venues.is_file():
        raise FileNotFoundError(
            f"Curated venue dimension missing: {curated_venues}"
        )

    print("\n[4/4] GOAL TRANSFORMATION")
    goal_summary = transform_goals(
        raw_dir=RAW_DIR,
        output_dir=PROCESSED_DIR,
        reference_dir=PROCESSED_DIR,
    )

    return matches, teams, goal_summary


def validate_processed_data():
    """Validate expected full-snapshot row counts and primary keys."""
    print("\nPROCESSED DATA VALIDATION")

    for filename, (key, expected_rows) in EXPECTED_COUNTS.items():
        path = PROCESSED_DIR / filename

        if not path.is_file():
            raise FileNotFoundError(f"Required file missing: {path}")

        df = pd.read_csv(path, low_memory=False)

        if key not in df.columns:
            raise ValueError(f"{filename}: missing key column {key}")

        missing_keys = int(df[key].isna().sum())
        duplicate_keys = int(df[key].duplicated().sum())

        print(
            f"{filename}: rows={len(df):,}, "
            f"expected={expected_rows:,}, "
            f"missing_keys={missing_keys}, "
            f"duplicate_keys={duplicate_keys}"
        )

        if len(df) != expected_rows:
            raise ValueError(
                f"{filename}: expected {expected_rows} rows, found {len(df)}"
            )

        if missing_keys or duplicate_keys:
            raise ValueError(
                f"{filename}: missing keys={missing_keys}, "
                f"duplicate keys={duplicate_keys}"
            )

    print("PROCESSED DATA VALIDATION: PASS")


def load_postgres():
    """Invoke the existing loader only after explicit opt-in."""
    from src.load.load_postgres import main as loader_main
    loader_main()


def run_pipeline(load_database=False):
    print("=" * 72)
    print("BUNDESLIGA MATCH INTELLIGENCE — FULL SNAPSHOT")
    print("=" * 72)

    validate_raw_data()
    transform_data()
    validate_processed_data()

    if load_database:
        print("\nExplicit database load requested.")
        load_postgres()
    else:
        print("\nDatabase load skipped. Use --load-postgres to enable it.")

    print("\nPIPELINE COMPLETED SUCCESSFULLY.")


def main():
    parser = argparse.ArgumentParser(
        description="Run the Bundesliga full-snapshot ETL pipeline."
    )
    parser.add_argument(
        "--mode",
        choices=["full", "incremental"],
        default="full",
        help="Currently implemented mode: full.",
    )
    parser.add_argument(
        "--fetch-missing",
        action="store_true",
        help="Fetch missing raw season files from OpenLigaDB.",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Re-fetch all raw season files. Requires --fetch-missing.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1,
        help="Delay between API requests.",
    )
    parser.add_argument(
        "--load-postgres",
        action="store_true",
        help="Load validated processed data into PostgreSQL.",
    )

    args = parser.parse_args()

    if args.mode == "incremental":
        parser.error(
            "Incremental mode is not implemented yet. "
            "Do not use it until incremental loading is completed."
        )

    if args.refresh and not args.fetch_missing:
        parser.error("--refresh requires --fetch-missing.")

    if args.delay < 0:
        parser.error("--delay cannot be negative.")

    if args.fetch_missing:
        fetch_missing_raw_files(
            refresh=args.refresh,
            delay=args.delay,
        )

    run_pipeline(load_database=args.load_postgres)


if __name__ == "__main__":
    main()
