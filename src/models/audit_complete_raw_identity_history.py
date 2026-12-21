import json
from pathlib import Path
from collections import defaultdict

TARGET_IDS = {123, 175, 398, 4437}
history = defaultdict(lambda: {
    "names": set(),
    "wikidata_ids": set(),
    "appearances": 0,
    "seasons": set(),
    "leagues": set()
})

for league in ("bl1", "bl2"):
    for season in range(2010, 2026):
        path = Path(f"data/raw/{league}_{season}.json")

        if not path.exists():
            continue

        with path.open("r", encoding="utf-8") as f:
            matches = json.load(f)

        for match in matches:
            for key in ("team1", "team2"):
                team = match.get(key) or {}
                team_id = team.get("teamId")

                if team_id not in TARGET_IDS:
                    continue

                record = history[team_id]
                record["names"].add(team.get("teamName"))
                record["appearances"] += 1
                record["seasons"].add(season)
                record["leagues"].add(league)

                wikidata_id = team.get("wikidataId")
                if wikidata_id:
                    record["wikidata_ids"].add(wikidata_id)

print("=" * 85)
print("COMPLETE RAW API IDENTITY HISTORY")
print("=" * 85)

for team_id in sorted(TARGET_IDS):
    record = history[team_id]

    print(f"\nTEAM ID: {team_id}")
    print("Names:", sorted(record["names"]))
    print("Wikidata IDs:", sorted(record["wikidata_ids"]))
    print("Leagues:", sorted(record["leagues"]))
    print("Seasons:", sorted(record["seasons"]))
    print("Total appearances:", record["appearances"])

print("\nAUDIT COMPLETED - RAW FILES UNCHANGED")
