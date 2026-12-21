
import json
from pathlib import Path

RAW_DIR = Path("data/raw")

EXPECTED_MATCHES = 306

REQUIRED_FIELDS = [
    "matchID",
    "matchDateTimeUTC",
    "leagueShortcut",
    "leagueSeason",
    "team1",
    "team2",
    "matchResults",
    "matchIsFinished",
]

all_files = sorted(RAW_DIR.glob("*.json"))

print("=" * 75)
print("BUNDESLIGA RAW DATA VALIDATION")
print("=" * 75)

total_files = len(all_files)
valid_files = 0
problem_files = 0

for file_path in all_files:

    print(f"\nChecking: {file_path.name}")

    try:
        with file_path.open("r", encoding="utf-8") as file:
            matches = json.load(file)

        if not isinstance(matches, list):
            raise ValueError("JSON root is not a list")

        total_matches = len(matches)

        finished_matches = sum(
            1 for match in matches
            if match.get("matchIsFinished") is True
        )

        match_ids = [
            match.get("matchID")
            for match in matches
        ]

        duplicate_ids = (
            len(match_ids) - len(set(match_ids))
        )

        missing_fields = []

        for index, match in enumerate(matches):
            for field in REQUIRED_FIELDS:
                if field not in match:
                    missing_fields.append(
                        f"Match index {index}: {field}"
                    )

        missing_ft_results = []

        for match in matches:
            if match.get("matchIsFinished") is True:

                has_ft = any(
                result.get("resultTypeID") == 2
                or result.get("resultName", "").strip().lower() == "endergebnis"
                for result in match.get("matchResults", [])
                    )
    
                if not has_ft:
                    missing_ft_results.append(
                        match.get("matchID")
                    )

        checks_passed = (
            total_matches == EXPECTED_MATCHES
            and finished_matches == EXPECTED_MATCHES
            and duplicate_ids == 0
            and len(missing_fields) == 0
            and len(missing_ft_results) == 0
        )

        print(f"Total matches: {total_matches}")
        print(f"Finished matches: {finished_matches}")
        print(f"Duplicate match IDs: {duplicate_ids}")
        print(f"Missing required fields: {len(missing_fields)}")
        print(f"Finished matches without FT result: {len(missing_ft_results)}")

        if checks_passed:
            print("STATUS: PASS")
            valid_files += 1
        else:
            print("STATUS: FAIL")
            problem_files += 1

            if missing_fields:
                print("Missing field examples:", missing_fields[:5])

            if missing_ft_results:
                print("Missing FT result IDs:", missing_ft_results[:5])

    except (json.JSONDecodeError, OSError, ValueError, TypeError) as error:
        print(f"STATUS: ERROR")
        print(f"Reason: {error}")
        problem_files += 1

print("\n" + "=" * 75)
print("FINAL VALIDATION SUMMARY")
print("=" * 75)

print(f"Total files: {total_files}")
print(f"Valid files: {valid_files}")
print(f"Problem files: {problem_files}")

if total_files == 32 and valid_files == 32:
    print("\nALL RAW FILES PASSED VALIDATION.")
else:
    print("\nRAW DATA VALIDATION NEEDS ATTENTION.")
