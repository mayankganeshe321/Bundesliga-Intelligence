import argparse
import json
import time
from pathlib import Path

import requests

BASE_URL = "https://api.openligadb.de"
RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"


def fetch_season(
    league,
    season,
    raw_dir=RAW_DIR,
    refresh=False,
    timeout=30,
    delay=1,
):
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{league}_{season}.json"
    file_path = raw_dir / filename

    if file_path.exists() and not refresh:
        print(f"SKIPPED (already exists): {filename}")
        return {
            "league": league,
            "season": season,
            "status": "SKIPPED",
            "matches": None,
        }

    url = f"{BASE_URL}/getmatchdata/{league}/{season}"

    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()

        matches = response.json()

        if not isinstance(matches, list):
            raise ValueError("API response root is not a list")

        # Preserve the original API response.
        file_path.write_text(
            json.dumps(matches, indent=4, ensure_ascii=False),
            encoding="utf-8",
        )

        finished = sum(
            1 for match in matches
            if match.get("matchIsFinished") is True
        )

        complete = len(matches) == 306 and finished == 306

        print(f"\nLeague: {league}")
        print(f"Season: {season}")
        print(f"Total matches: {len(matches)}")
        print(f"Finished matches: {finished}")
        print(f"Complete season: {complete}")
        print(f"Saved: {file_path}")

        return {
            "league": league,
            "season": season,
            "status": "SUCCESS",
            "matches": len(matches),
            "finished_matches": finished,
            "complete": complete,
        }

    except (requests.exceptions.RequestException, ValueError, OSError) as error:
        print(f"EXTRACTION ERROR: {league} {season} -> {error}")
        return {
            "league": league,
            "season": season,
            "status": "ERROR",
            "error": str(error),
        }

    finally:
        if delay:
            time.sleep(delay)


def fetch_seasons(
    leagues,
    seasons,
    raw_dir=RAW_DIR,
    refresh=False,
    delay=1,
):
    results = []

    for league in leagues:
        for season in seasons:
            result = fetch_season(
                league=league,
                season=season,
                raw_dir=raw_dir,
                refresh=refresh,
                delay=delay,
            )
            results.append(result)

    return results


def main():
    parser = argparse.ArgumentParser(
        description="Fetch Bundesliga and 2. Bundesliga raw match data."
    )
    parser.add_argument(
        "--leagues",
        nargs="+",
        default=["bl1", "bl2"],
    )
    parser.add_argument(
        "--seasons",
        nargs="+",
        type=int,
        default=list(range(2010, 2026)),
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Fetch again even if the raw JSON file already exists.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1,
    )

    args = parser.parse_args()

    results = fetch_seasons(
        leagues=args.leagues,
        seasons=args.seasons,
        refresh=args.refresh,
        delay=args.delay,
    )

    errors = [item for item in results if item["status"] == "ERROR"]

    print("\n========== EXTRACTION SUMMARY ==========")
    print(f"Requested: {len(results)}")
    print(f"Successful: {sum(r['status'] == 'SUCCESS' for r in results)}")
    print(f"Skipped: {sum(r['status'] == 'SKIPPED' for r in results)}")
    print(f"Errors: {len(errors)}")

    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
