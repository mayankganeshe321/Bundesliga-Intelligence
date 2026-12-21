import json
from pathlib import Path

checks = [
    ("bl1", [2010, 2011, 2012, 2013, 2014], "hoffenheim"),
    ("bl2", [2016, 2020], "würzburger"),
]

print("=" * 85)
print("WIKIDATA-BASED TEAM IDENTITY VERIFICATION")
print("=" * 85)

for league, seasons, keyword in checks:
    for season in seasons:
        path = Path(f"data/raw/{league}_{season}.json")

        if not path.exists():
            print(f"\n{league.upper()} {season}: FILE NOT FOUND")
            continue

        with path.open("r", encoding="utf-8") as f:
            matches = json.load(f)

        teams = {}

        for match in matches:
            for key in ("team1", "team2"):
                team = match.get(key) or {}
                name = team.get("teamName", "")

                if keyword in name.casefold():
                    team_id = team.get("teamId")
                    identity = (
                        team_id,
                        name,
                        team.get("wikidataId")
                    )
                    teams[identity] = teams.get(identity, 0) + 1

        print(f"\n{league.upper()} {season}")

        for (team_id, name, wikidata_id), count in sorted(teams.items()):
            print(
                f"TeamID={team_id} | "
                f"Name={name} | "
                f"WikidataID={wikidata_id} | "
                f"Appearances={count}"
            )

print("\nVERIFICATION COMPLETED - NO DATABASE CHANGES")
