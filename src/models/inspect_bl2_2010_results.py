import json
from collections import Counter
from pathlib import Path

path = Path("data/raw/bl2_2010.json")

with path.open("r", encoding="utf-8") as f:
    matches = json.load(f)

print("=" * 75)
print("BL2 2010 RAW MATCH RESULT STRUCTURE")
print("=" * 75)

print("\nFIRST MATCH:")
print("Match ID:", matches[0].get("matchID"))
print("Teams:",
      matches[0]["team1"]["teamName"],
      "vs",
      matches[0]["team2"]["teamName"])

print("\nRaw matchResults:")
print(json.dumps(
    matches[0].get("matchResults", []),
    indent=2,
    ensure_ascii=False
))

print("\nRESULT TYPE DISTRIBUTION:")

type_counts = Counter()

for match in matches:
    for result in match.get("matchResults", []):
        key = (
            result.get("resultTypeID"),
            result.get("resultName"),
            result.get("resultTypeKind")
        )
        type_counts[key] += 1

for key, count in type_counts.items():
    print(key, "=>", count)

print("\nSAMPLE FINISHED MATCHES:")

shown = 0

for match in matches:
    if match.get("matchIsFinished") is True:
        print({
            "matchID": match.get("matchID"),
            "matchResults": match.get("matchResults")
        })
        shown += 1

        if shown == 3:
            break

