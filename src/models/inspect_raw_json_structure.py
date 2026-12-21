import json
from pathlib import Path

path = Path("data/raw/bl1_2011.json")

with path.open("r", encoding="utf-8") as f:
    data = json.load(f)

print("=" * 75)
print("RAW JSON STRUCTURE INSPECTION")
print("=" * 75)

print("Top-level type:", type(data).__name__)

if isinstance(data, list):
    print("Number of records:", len(data))
    if data:
        print("\nFirst record keys:")
        print(list(data[0].keys()) if isinstance(data[0], dict) else type(data[0]))

        print("\nFirst record sample:")
        print(json.dumps(data[0], indent=2, ensure_ascii=False)[:5000])

elif isinstance(data, dict):
    print("Top-level keys:", list(data.keys()))
    print("\nSample:")
    print(json.dumps(data, indent=2, ensure_ascii=False)[:5000])

