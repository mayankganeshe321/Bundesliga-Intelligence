
import json
from pathlib import Path

import pandas as pd


RAW_DIR = Path("data/raw")
PROCESSED_DIR = Path("data/processed")

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def transform_venues():

    venues = {}

    raw_files = sorted(RAW_DIR.glob("*.json"))

    for file_path in raw_files:

        print(f"Processing: {file_path.name}")

        with file_path.open("r", encoding="utf-8") as file:
            matches = json.load(file)

        for match in matches:

            location = match.get("location")

            if not location:
                continue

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

    df = pd.DataFrame(venues.values())

    if not df.empty:
        df = df.sort_values("venue_id").reset_index(drop=True)

    output_path = PROCESSED_DIR / "dim_venue.csv"

    df.to_csv(output_path, index=False)

    print("\n" + "=" * 60)
    print("VENUE DIMENSION TRANSFORMATION COMPLETED")
    print("=" * 60)

    print(f"Unique venues: {len(df)}")
    print(f"Duplicate venue IDs: {df['venue_id'].duplicated().sum()}")
    print(f"Missing cities: {df['city'].isna().sum()}")
    print(f"Missing stadium names: {df['stadium'].isna().sum()}")

    print("\nVenue records:")
    print(df.to_string(index=False))

    print(f"\nSaved: {output_path}")

    return df


if __name__ == "__main__":
    transform_venues()
