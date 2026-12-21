
import json
import time
from pathlib import Path

import requests

BASE_URL = "https://api.openligadb.de"
RAW_DIR = Path("data/raw")

RAW_DIR.mkdir(parents=True, exist_ok=True)


def fetch_season(league, season):

    filename = f"{league}_{season}.json"
    file_path = RAW_DIR / filename

    # Reuse existing raw data instead of calling the API again
    if file_path.exists():
        print(f"SKIPPED (already exists): {filename}")
        return

    url = f"{BASE_URL}/getmatchdata/{league}/{season}"

    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()

        matches = response.json()

        if not isinstance(matches, list):
            print(f"INVALID RESPONSE: {filename}")
            return

        # Save original API response before any transformation
        file_path.write_text(
            json.dumps(matches, indent=4, ensure_ascii=False),
            encoding="utf-8"
        )

        total_matches = len(matches)
        finished_matches = sum(
            1 for match in matches
            if match.get("matchIsFinished") is True
        )

        is_complete = (
            total_matches == 306
            and finished_matches == 306
        )

        print(f"\nLeague: {league}")
        print(f"Season: {season}")
        print(f"Total matches: {total_matches}")
        print(f"Finished matches: {finished_matches}")
        print(f"Complete season: {is_complete}")
        print(f"Saved: {file_path}")

    except requests.exceptions.RequestException as error:
        print(f"API ERROR: {league} {season} -> {error}")

    except (ValueError, OSError) as error:
        print(f"DATA ERROR: {league} {season} -> {error}")

    finally:
        time.sleep(1)


for league in ["bl1", "bl2"]:
    for season in range(2010, 2026):
        fetch_season(league, season)

print("\n========== EXTRACTION FINISHED ==========")
