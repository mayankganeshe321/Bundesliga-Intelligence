
import json
import requests

BASE_URL = "https://api.openligadb.de"

url = f"{BASE_URL}/getmatchdata/bl1/2024"

response = requests.get(url, timeout=30)

response.raise_for_status()

matches = response.json()

print("Total matches:", len(matches))

print("\n========== FIRST 3 MATCHES: RESULT TYPES ==========\n")

for match in matches[:3]:

    print("Match ID:", match["matchID"])

    for result in match.get("matchResults", []):
        print({
            "resultName": result.get("resultName"),
            "resultTypeID": result.get("resultTypeID"),
            "homeScore": result.get("pointsTeam1"),
            "awayScore": result.get("pointsTeam2")
        })

    print("-" * 60)


print("\n========== COMPLETE FIRST MATCH JSON ==========\n")

print(json.dumps(matches[0], indent=4, ensure_ascii=False))
