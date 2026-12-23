import argparse
import json
import os
import tempfile
import time
from pathlib import Path

import requests

BASE_URL = "https://api.openligadb.de"
RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"


def _write_json(path, payload):
    """Atomically cache an API response as raw JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as handle:
        json.dump(payload, handle, indent=4, ensure_ascii=False)
        temporary_path = handle.name
    os.replace(temporary_path, path)


def _parse_api_datetime(value):
    if not value:
        return None
    from datetime import datetime, timezone

    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def fetch_json(path, timeout=30, retries=3, delay=1):
    """Call one OpenLigaDB endpoint with retries and a polite delay."""
    url = f"{BASE_URL}/{path}"
    last_error = None

    for attempt in range(1, retries + 1):
        try:
            response = requests.get(url, timeout=timeout)
            response.raise_for_status()
            return response.json()
        except (requests.exceptions.RequestException, ValueError) as error:
            last_error = error
            print(f"Attempt {attempt}/{retries} failed: {path} -> {error}")
            if attempt < retries and delay:
                time.sleep(delay * attempt)
        finally:
            if delay:
                time.sleep(delay)

    raise last_error


def fetch_season(
    league,
    season,
    raw_dir=RAW_DIR,
    refresh=False,
    timeout=30,
    delay=1,
    retries=3,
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

    url_path = f"getmatchdata/{league}/{season}"

    try:
        matches = fetch_json(url_path, timeout=timeout, retries=retries, delay=delay)

        if not isinstance(matches, list):
            raise ValueError("API response root is not a list")

        _write_json(file_path, matches)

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


def fetch_standings(
    league,
    season,
    raw_dir=None,
    refresh=False,
    timeout=30,
    delay=1,
    retries=3,
):
    """Cache one official league table (ground truth) response."""
    raw_dir = Path(raw_dir or RAW_DIR) / "standings"
    raw_dir.mkdir(parents=True, exist_ok=True)

    file_path = raw_dir / f"{league}_{season}_standings.json"
    if file_path.exists() and not refresh:
        return {"league": league, "season": season, "status": "SKIPPED"}

    try:
        table = fetch_json(
            f"getbltable/{league}/{season}",
            timeout=timeout,
            retries=retries,
            delay=delay,
        )
        if not isinstance(table, list):
            raise ValueError("API standings response root is not a list")
        file_path.write_text(
            json.dumps(table, indent=4, ensure_ascii=False),
            encoding="utf-8",
        )
        return {
            "league": league,
            "season": season,
            "status": "SUCCESS",
            "teams": len(table),
        }
    except (requests.exceptions.RequestException, ValueError, OSError) as error:
        print(f"STANDINGS EXTRACTION ERROR: {league} {season} -> {error}")
        return {
            "league": league,
            "season": season,
            "status": "ERROR",
            "error": str(error),
        }


def fetch_incremental_matchdays(
    league,
    season,
    raw_dir=RAW_DIR,
    timeout=30,
    delay=1,
    retries=3,
):
    """Refresh only unfinished or API-changed matchdays in a cached season.

    Completed historical seasons are deliberately not passed here by the
    pipeline. The matchday change-date response and refreshed matchday payload
    are both retained under the raw layer for reproducibility.
    """
    raw_dir = Path(raw_dir)
    season_path = raw_dir / f"{league}_{season}.json"
    if not season_path.is_file():
        return fetch_season(
            league, season, raw_dir=raw_dir, timeout=timeout,
            delay=delay, retries=retries,
        )

    matches = json.loads(season_path.read_text(encoding="utf-8"))
    if not isinstance(matches, list):
        raise ValueError(f"Expected a JSON list in {season_path}")

    groups = {}
    for match in matches:
        group = match.get("group") or {}
        group_id = group.get("groupOrderID")
        if group_id is not None:
            groups.setdefault(int(group_id), []).append(match)

    changed_groups = []
    refreshed_match_count = 0
    for group_id, group_matches in sorted(groups.items()):
        unfinished = any(
            match.get("matchIsFinished") is not True
            for match in group_matches
        )
        if unfinished:
            changed = True
        else:
            change_path = (
                f"getlastchangedate/{league}/{season}/{group_id}"
            )
            latest_change = fetch_json(
                change_path, timeout=timeout, retries=retries, delay=delay
            )
            _write_json(
                raw_dir / "metadata" / (
                    f"{league}_{season}_matchday_{group_id}_last_changed.json"
                ),
                latest_change,
            )
            stored_updates = [
                _parse_api_datetime(match.get("lastUpdateDateTime"))
                for match in group_matches
                if match.get("lastUpdateDateTime")
            ]
            stored_latest = max(stored_updates) if stored_updates else None
            api_latest = _parse_api_datetime(latest_change)
            changed = (
                api_latest is not None
                and (stored_latest is None or api_latest > stored_latest)
            )

        if not changed:
            continue

        endpoint = f"getmatchdata/{league}/{season}/{group_id}"
        refreshed = fetch_json(
            endpoint, timeout=timeout, retries=retries, delay=delay
        )
        if not isinstance(refreshed, list):
            raise ValueError(
                f"Expected a JSON list from {endpoint}, "
                f"got {type(refreshed).__name__}"
            )
        _write_json(
            raw_dir / "matchdays" / (
                f"{league}_{season}_matchday_{group_id}.json"
            ),
            refreshed,
        )
        refreshed_ids = {row.get("matchID") for row in refreshed}
        matches = [
            row for row in matches
            if row.get("matchID") not in refreshed_ids
        ]
        matches.extend(refreshed)
        changed_groups.append(group_id)
        refreshed_match_count += len(refreshed)

    if changed_groups:
        matches.sort(
            key=lambda row: (
                (row.get("group") or {}).get("groupOrderID", 0),
                row.get("matchDateTimeUTC") or "",
                row.get("matchID") or 0,
            )
        )
        _write_json(season_path, matches)

    return {
        "league": league,
        "season": season,
        "status": "SUCCESS",
        "changed_matchdays": changed_groups,
        "matches_refreshed": refreshed_match_count,
    }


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
