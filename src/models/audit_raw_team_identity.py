import json
from pathlib import Path

checks = [
    ("bl1", [2010, 2011, 2012, 2013, 2014], "hoffenheim"),
    ("bl2", [2016, 2020], "würzburger"),
]

print("=" * 80)
print("CORRECTED ORIGINAL API TEAM IDENTITY AUDIT")
print("=" * 80)

for league, seasons, keyword in checks:
    for season in seasons:
        path = Path(f"data/raw/{league}_{season}.json")

        print(f"\n{league.upper()} {season}")

        if not path.exists():
            print("SOURCE FILE NOT FOUND")
            continue

        with path.open("r", encoding="utf-8") as f:
            matches = json.load(f)

        found = {}

        for match in matches:
            for key in ("team1", "team2"):
                team = match.get(key) or {}
                name = team.get("teamName", "")

                if keyword in name.casefold():
                    team_id = team.get("teamId")
                    identity = (team_id, name)
                    found[identity] = found.get(identity, 0) + 1

        if not found:
            print("No matching team found.")

        for (team_id, name), count in sorted(found.items()):
            print(
                f"API TeamId={team_id} | "
                f"TeamName={name} | "
                f"Appearances={count}"
            )

print("\nAUDIT COMPLETED - SOURCE FILES UNCHANGED")
