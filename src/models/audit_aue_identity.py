import json
from pathlib import Path

TARGET_IDS = {66, 1067}

print("=" * 80)
print("ERZGEBIRGE AUE RAW API IDENTITY AUDIT")
print("=" * 80)

for season in range(2010, 2026):
    path = Path(f"data/raw/bl2_{season}.json")

    if not path.exists():
        continue

    with path.open("r", encoding="utf-8") as f:
        matches = json.load(f)

    found = {}

    for match in matches:
        for key in ("team1", "team2"):
            team = match.get(key) or {}

            if team.get("teamId") in TARGET_IDS:
                identity = (
                    team.get("teamId"),
                    team.get("teamName"),
                    team.get("wikidataId")
                )
                found[identity] = found.get(identity, 0) + 1

    for (team_id, name, wikidata), appearances in sorted(found.items()):
        print(
            f"Season={season} | "
            f"TeamID={team_id} | "
            f"Name={name} | "
            f"WikidataID={wikidata} | "
            f"Appearances={appearances}"
        )

print("\nAUDIT COMPLETED - SOURCE FILES UNCHANGED")
