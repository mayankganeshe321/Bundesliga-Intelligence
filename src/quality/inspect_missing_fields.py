
import json
from pathlib import Path

FILES_TO_INSPECT = [
    "bl1_2017.json",
    "bl1_2023.json",
    "bl1_2025.json",
    "bl2_2017.json",
    "bl2_2018.json",
    "bl2_2025.json",
]

RAW_DIR = Path("data/raw")

for filename in FILES_TO_INSPECT:

    path = RAW_DIR / filename

    with path.open("r", encoding="utf-8") as file:
        matches = json.load(file)

    location_present = 0
    location_null = 0
    location_missing = 0

    attendance_present = 0
    attendance_null = 0
    attendance_missing = 0

    for match in matches:

        if "location" not in match:
            location_missing += 1
        elif match["location"] is None:
            location_null += 1
        else:
            location_present += 1

        if "numberOfViewers" not in match:
            attendance_missing += 1
        elif match["numberOfViewers"] is None:
            attendance_null += 1
        else:
            attendance_present += 1

    print("\n" + "=" * 65)
    print(filename)
    print("=" * 65)

    print(
        f"Location: present={location_present}, "
        f"null={location_null}, missing key={location_missing}"
    )

    print(
        f"Attendance: present={attendance_present}, "
        f"null={attendance_null}, missing key={attendance_missing}"
    )

    # Print one example of a match with missing location
    missing_location_match = next(
        (
            match for match in matches
            if not match.get("location")
        ),
        None
    )

    if missing_location_match:   
        print("\nExample match with missing location:")
        print("Match ID:", missing_location_match.get("matchID"))
        print("Teams:",
              missing_location_match.get("team1", {}).get("teamName"),
              "vs",
              missing_location_match.get("team2", {}).get("teamName"))
        print("Location:", missing_location_match.get("location"))
