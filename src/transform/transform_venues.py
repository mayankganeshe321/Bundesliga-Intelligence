import argparse
import json
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def load_raw_file(file_path):
    with file_path.open("r", encoding="utf-8") as file:
        matches = json.load(file)

    if not isinstance(matches, list):
        raise ValueError(f"Expected a JSON list in {file_path.name}")

    for index, match in enumerate(matches):
        if not isinstance(match, dict):
            raise ValueError(
                f"Invalid match record at index {index} in {file_path.name}"
            )

    return matches


def extract_venues(raw_dir=RAW_DIR, files=None):

    raw_dir = Path(raw_dir)

    if files is None:
        raw_files = sorted(raw_dir.glob("*.json"))
    else:
        raw_files = [
            Path(file) if Path(file).is_absolute() else raw_dir / file
            for file in files
        ]

    if not raw_files:
        raise ValueError(f"No raw JSON files found in {raw_dir}")

    venues = {}

    for file_path in raw_files:

        if not file_path.is_file():
            raise FileNotFoundError(file_path)

        print(f"Processing: {file_path.name}")

        matches = load_raw_file(file_path)

        for match in matches:

            location = match.get("location")

            if location is None:
                continue

            if not isinstance(location, dict):
                raise ValueError(
                    f"Invalid location record in {file_path.name}"
                )

            venue_id = location.get("locationID")

            if venue_id is None:
                continue

            venue_record = {
                "venue_id": venue_id,
                "city": location.get("locationCity"),
                "stadium": location.get("locationStadium"),
            }

            if venue_id not in venues:
                venues[venue_id] = venue_record
            else:
                existing = venues[venue_id]

                for column, value in venue_record.items():
                    if value is not None:
                        existing[column] = value

    columns = ["venue_id", "city", "stadium"]

    df = pd.DataFrame(venues.values(), columns=columns)

    if not df.empty:
        df = df.sort_values("venue_id").reset_index(drop=True)

    return df


def transform_venues(raw_dir=RAW_DIR, output_path=None, files=None):

    if files is not None and output_path is None:
        raise ValueError(
            "An explicit output_path is required when processing selected files."
        )

    df = extract_venues(raw_dir=raw_dir, files=files)

    if output_path is None:
        output_path = PROCESSED_DIR / "dim_venue.csv"

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(output_path, index=False)

    print("\n" + "=" * 60)
    print("VENUE DIMENSION TRANSFORMATION COMPLETED")
    print("=" * 60)

    print(f"Unique venues: {len(df)}")
    print(f"Duplicate venue IDs: {df['venue_id'].duplicated().sum()}")
    print(f"Missing cities: {df['city'].isna().sum()}")
    print(f"Missing stadium names: {df['stadium'].isna().sum()}")
    print(f"Saved: {output_path.resolve()}")

    return df


def main():

    parser = argparse.ArgumentParser(
        description="Transform raw Bundesliga JSON into venue dimension CSV."
    )

    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--files", nargs="+")
    parser.add_argument("--output", type=Path)

    args = parser.parse_args()

    if args.files and args.output is None:
        parser.error("--output is required when --files is used.")

    transform_venues(
        raw_dir=args.raw_dir,
        output_path=args.output,
        files=args.files,
    )


if __name__ == "__main__":
    main()
