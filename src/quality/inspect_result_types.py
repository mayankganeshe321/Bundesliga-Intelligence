
import json
from pathlib import Path
from collections import Counter

file_path = Path("data/raw/bl2_2010.json")

with file_path.open("r", encoding="utf-8") as file:
    matches = json.load(file)

print("=" * 70)
print("RESULT TYPE INSPECTION: BL2 2010")
print("=" * 70)

# Inspect the first three matches
for match in matches[:3]:

    print(f"\nMatch ID: {match.get('matchID')}")
    print(f"Teams: {match.get('team1', {}).get('teamName')} vs "
          f"{match.get('team2', {}).get('teamName')}")

    print("Match results:")

    for result in match.get("matchResults", []):
        print(result)

# Count all result types across the season
type_counts = Counter()
name_counts = Counter()

for match in matches:
    for result in match.get("matchResults", []):
        type_counts[result.get("resultTypeID")] += 1
        name_counts[result.get("resultName")] += 1

print("\n" + "=" * 70)
print("RESULT TYPE ID COUNTS")
print("=" * 70)

for result_type, count in type_counts.items():
    print(f"ID {result_type}: {count}")

print("\n" + "=" * 70)
print("RESULT NAME COUNTS")
print("=" * 70)

for result_name, count in name_counts.items():
    print(f"{result_name}: {count}")
