import csv
import json
import time
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

OUTPUT_DIR = Path("data/raw/standings")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

LEAGUES = ["bl1", "bl2"]
SEASONS = range(2010, 2026)

REQUIRED_FIELDS = {
    "teamId",
    "teamName",
    "points",
    "opponentGoals",
    "goals",
    "matches",
    "won",
    "lost",
    "draw",
    "goalDiff",
}

manifest = []
success = 0
failed = 0
skipped = 0

print("=" * 75)
print("BUNDESLIGA HISTORICAL STANDINGS DATA COLLECTION")
print("=" * 75)

for league in LEAGUES:
    for season in SEASONS:

        filename = f"{league}_{season}_standings.json"
        output_path = OUTPUT_DIR / filename
        url = f"https://api.openligadb.de/getbltable/{league}/{season}"

        print(f"\n[{league.upper()} {season}]")

        try:
            if output_path.exists():
                with output_path.open("r", encoding="utf-8") as f:
                    data = json.load(f)

                status = "EXISTING_FILE_VALIDATED"
                skipped += 1
                print("Existing file preserved; validating it.")

            else:
                request = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": "Bundesliga-Intelligence/1.0"
                    }
                )

                with urllib.request.urlopen(request, timeout=45) as response:
                    if response.status != 200:
                        raise RuntimeError(
                            f"HTTP status {response.status}"
                        )

                    data = json.loads(
                        response.read().decode("utf-8")
                    )

                status = "DOWNLOADED"

            if not isinstance(data, list):
                raise ValueError("API root is not a list")

            if len(data) == 0:
                raise ValueError("Empty standings response")

            for index, team in enumerate(data):
                if not isinstance(team, dict):
                    raise ValueError(
                        f"Record {index} is not a dictionary"
                    )

                missing = REQUIRED_FIELDS - set(team.keys())

                if missing:
                    raise ValueError(
                        f"Missing fields: {sorted(missing)}"
                    )

            team_ids = [row["teamId"] for row in data]

            if len(team_ids) != len(set(team_ids)):
                raise ValueError("Duplicate team IDs detected")

            if status == "DOWNLOADED":
                temp_path = output_path.with_suffix(".tmp")

                with temp_path.open(
                    "w", encoding="utf-8"
                ) as f:
                    json.dump(
                        data,
                        f,
                        ensure_ascii=False,
                        indent=2
                    )

                temp_path.replace(output_path)
                success += 1

            print("Status:", status)
            print("Teams:", len(data))
            print("Unique team IDs:", len(set(team_ids)))

            manifest.append({
                "league": league,
                "season": season,
                "filename": filename,
                "team_count": len(data),
                "status": status,
                "api_url": url,
                "retrieved_at_utc": datetime.now(
                    timezone.utc
                ).isoformat()
            })

        except Exception as error:
            failed += 1

            print("STATUS: FAILED")
            print("ERROR:", repr(error))

            manifest.append({
                "league": league,
                "season": season,
                "filename": filename,
                "team_count": 0,
                "status": "FAILED",
                "api_url": url,
                "retrieved_at_utc": datetime.now(
                    timezone.utc
                ).isoformat()
            })

        time.sleep(0.35)

manifest_path = OUTPUT_DIR / "standings_download_manifest.csv"

with manifest_path.open(
    "w", newline="", encoding="utf-8-sig"
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=[
            "league",
            "season",
            "filename",
            "team_count",
            "status",
            "api_url",
            "retrieved_at_utc"
        ]
    )
    writer.writeheader()
    writer.writerows(manifest)

print("\n" + "=" * 75)
print("FINAL DOWNLOAD SUMMARY")
print("=" * 75)
print("New downloads:", success)
print("Existing files validated:", skipped)
print("Failures:", failed)
print("Total seasons processed:", len(manifest))
print("Manifest:", manifest_path)

if failed:
    print("\nWARNING: Some seasons failed. Inspect errors before proceeding.")
else:
    print("\nALL 32 STANDINGS SNAPSHOTS VALIDATED.")
