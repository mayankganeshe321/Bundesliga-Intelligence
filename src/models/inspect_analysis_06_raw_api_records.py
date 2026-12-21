import json
from pathlib import Path

TARGET_IDS = {
    19901, 55349, 55463, 64059, 66924,
    77263, 19469, 59306, 59348
}

found = {}

for path in Path("data/raw").glob("bl[12]_*.json"):
    with path.open("r", encoding="utf-8-sig") as f:
        data = json.load(f)

    records = data if isinstance(data, list) else [data]

    for record in records:
        if not isinstance(record, dict):
            continue

        mid = record.get("matchID", record.get("matchId"))

        if mid is not None and int(mid) in TARGET_IDS:
            found[int(mid)] = (path.name, record)

output = []

for mid in sorted(TARGET_IDS):
    if mid not in found:
        continue

    filename, match = found[mid]
    goals = match.get("goals") or []

    item = {
        "match_id": mid,
        "source_file": filename,
        "match_date": match.get("matchDateTime"),
        "home_team": (match.get("team1") or {}).get("teamName"),
        "away_team": (match.get("team2") or {}).get("teamName"),
        "match_results": match.get("matchResults"),
        "goals_in_original_api_order": goals
    }

    output.append(item)

    print("\n" + "=" * 85)
    print("MATCH:", mid, "| SOURCE:", filename)
    print("TEAMS:", item["home_team"], "vs", item["away_team"])
    print("FINAL RESULTS:", json.dumps(item["match_results"], ensure_ascii=False))

    for index, goal in enumerate(goals):
        print(
            f"API_INDEX={index} | "
            f"GOAL_ID={goal.get('goalID')} | "
            f"MINUTE={goal.get('matchMinute')} | "
            f"SCORE={goal.get('scoreTeam1')}-{goal.get('scoreTeam2')} | "
            f"SCORER={goal.get('goalGetterName')} | "
            f"OWN_GOAL={goal.get('isOwnGoal')} | "
            f"COMMENT={goal.get('comment')}"
        )

Path("reports/analysis_06").mkdir(parents=True, exist_ok=True)

out_path = Path("reports/analysis_06/raw_api_nine_matches.json")
out_path.write_text(
    json.dumps(output, indent=2, ensure_ascii=False),
    encoding="utf-8"
)

print("\n" + "=" * 85)
print("FOUND:", len(found), "/", len(TARGET_IDS))
print("SAVED:", out_path)
