import json
import urllib.request
from pathlib import Path

import pandas as pd

standings_path = Path(
    "data/raw/standings/bl2_2010_standings.json"
)

match_path = Path("data/raw/bl2_2010.json")

url = "https://api.openligadb.de/getbltable/bl2/2010"

def fetch_json(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Bundesliga-Intelligence/1.0"}
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))

with standings_path.open("r", encoding="utf-8") as f:
    saved = json.load(f)

live = fetch_json(url)

with match_path.open("r", encoding="utf-8") as f:
    matches = json.load(f)

print("=" * 75)
print("BL2 2010 API ANOMALY RECHECK")
print("=" * 75)

print("\n1. SAVED VS LIVE STANDINGS")

print("Saved teams:", len(saved))
print("Live teams:", len(live))

saved_zero = sum(
    1 for t in saved
    if t["matches"] == 0 and t["points"] == 0
)

live_zero = sum(
    1 for t in live
    if t["matches"] == 0 and t["points"] == 0
)

print("Saved all-zero teams:", saved_zero)
print("Live all-zero teams:", live_zero)

print("\n2. LIVE API SAMPLE")

for team in live[:3]:
    print({
        "teamId": team["teamId"],
        "teamName": team["teamName"],
        "matches": team["matches"],
        "points": team["points"],
        "goals": team["goals"],
        "opponentGoals": team["opponentGoals"]
    })

print("\n3. MATCH DATA CHECK")

finished = [
    m for m in matches
    if m.get("matchIsFinished") is True
]

print("Raw match records:", len(matches))
print("Finished matches:", len(finished))

home_goals = 0
away_goals = 0
missing_scores = 0

for match in finished:
    results = match.get("matchResults", [])

    ft = [
        r for r in results
        if r.get("resultTypeID") == 2
    ]

    if not ft:
        missing_scores += 1
        continue

    home_goals += ft[0]["pointsTeam1"]
    away_goals += ft[0]["pointsTeam2"]

print("Missing FT scores:", missing_scores)
print("Total home goals:", home_goals)
print("Total away goals:", away_goals)
print("Combined goals:", home_goals + away_goals)

print("\n4. SAVED/LIVE EXACT MATCH")

same = saved == live
print("Identical JSON content:", same)

print("\nRECHECK COMPLETE.")
