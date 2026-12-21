
import json
from pathlib import Path

import pandas as pd


RAW_DIR = Path("data/raw")
PROCESSED_DIR = Path("data/processed")

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def transform_teams():

    teams = {}

    raw_files = sorted(RAW_DIR.glob("*.json"))

    for file_path in raw_files:

        print(f"Processing: {file_path.name}")

        with file_path.open("r", encoding="utf-8") as file:
            matches = json.load(file)

        for match in matches:

            for side in ["team1", "team2"]:

                team = match.get(side)

                if not team:
                    continue

                team_id = team.get("teamId")

                if team_id is None:
                    continue

                team_record = {
                    "team_id": team_id,
                    "team_name": team.get("teamName"),
                    "short_name": team.get("shortName"),
                    "icon_url": team.get("teamIconUrl"),
                }

                # Keep the latest non-null metadata encountered.
                if team_id not in teams:
                    teams[team_id] = team_record

                else:
                    existing = teams[team_id]

                    for column, value in team_record.items():
                        if value is not None:
                            existing[column] = value

    df = pd.DataFrame(teams.values())

    df = df.sort_values("team_id").reset_index(drop=True)

    output_path = PROCESSED_DIR / "dim_team.csv"

    df.to_csv(output_path, index=False)

    print("\n" + "=" * 60)
    print("TEAM DIMENSION TRANSFORMATION COMPLETED")
    print("=" * 60)

    print(f"Unique teams: {len(df)}")
    print(f"Duplicate team IDs: {df['team_id'].duplicated().sum()}")
    print(f"Missing team names: {df['team_name'].isna().sum()}")
    print(f"Missing short names: {df['short_name'].isna().sum()}")
    print(f"Missing icon URLs: {df['icon_url'].isna().sum()}")

    print("\nFirst 10 teams:")
    print(df.head(10).to_string(index=False))

    print(f"\nSaved: {output_path}")

    return df


if __name__ == "__main__":
    transform_teams()
