import argparse
import json
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"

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


def validate_file(file_path, expected_matches=EXPECTED_MATCHES,
                  require_all_finished=True):

    file_path = Path(file_path)

    result = {
        "file": file_path.name,
        "status": "ERROR",
        "total_matches": 0,
        "finished_matches": 0,
        "duplicate_ids": 0,
        "missing_fields": [],
        "missing_ft_results": [],
        "errors": [],
    }

    try:
        with file_path.open("r", encoding="utf-8") as file:
            matches = json.load(file)

        if not isinstance(matches, list):
            raise ValueError("JSON root is not a list")

        result["total_matches"] = len(matches)

        match_ids = []

        for index, match in enumerate(matches):

            if not isinstance(match, dict):
                result["errors"].append(
                    f"Match index {index} is not a JSON object"
                )
                continue

            for field in REQUIRED_FIELDS:
                if field not in match or match[field] is None:
                    result["missing_fields"].append(
                        f"Match index {index}: {field}"
                    )

            match_id = match.get("matchID")

            if match_id is not None:
                match_ids.append(match_id)

            if match.get("matchIsFinished") is True:
                result["finished_matches"] += 1

                match_results = match.get("matchResults")

                if not isinstance(match_results, list):
                    result["missing_ft_results"].append(match_id)
                    continue

                has_ft = any(
                    isinstance(item, dict)
                    and (
                        item.get("resultTypeID") == 2
                        or (
                            isinstance(item.get("resultName"), str)
                            and item["resultName"].strip().lower()
                            == "endergebnis"
                        )
                    )
                    for item in match_results
                )

                if not has_ft:
                    result["missing_ft_results"].append(match_id)

        result["duplicate_ids"] = (
            len(match_ids) - len(set(match_ids))
        )

        if expected_matches is not None:
            if result["total_matches"] != expected_matches:
                result["errors"].append(
                    f"Expected {expected_matches} matches, "
                    f"found {result['total_matches']}"
                )

        if (
            require_all_finished
            and result["finished_matches"] != result["total_matches"]
        ):
            result["errors"].append(
                "Not all matches are finished"
            )

        if result["duplicate_ids"] > 0:
            result["errors"].append("Duplicate match IDs found")

        if result["missing_fields"]:
            result["errors"].append("Required fields are missing")

        if result["missing_ft_results"]:
            result["errors"].append(
                "Finished matches without full-time results"
            )

        if result["errors"]:
            result["status"] = "FAIL"
        else:
            result["status"] = "PASS"

    except (json.JSONDecodeError, OSError, ValueError, TypeError) as error:
        result["errors"].append(str(error))
        result["status"] = "ERROR"

    return result


def validate_raw_files(raw_dir=RAW_DIR, files=None,
                       expected_matches=EXPECTED_MATCHES,
                       require_all_finished=True):

    raw_dir = Path(raw_dir)

    if files:
        file_paths = [
            raw_dir / filename
            for filename in files
        ]
    else:
        file_paths = sorted(raw_dir.glob("*.json"))

    results = []

    for file_path in file_paths:
        results.append(
            validate_file(
                file_path,
                expected_matches=expected_matches,
                require_all_finished=require_all_finished,
            )
        )

    return results


def print_summary(results):

    print("=" * 75)
    print("BUNDESLIGA RAW DATA VALIDATION")
    print("=" * 75)

    for result in results:
        print(f"\nChecking: {result['file']}")
        print(f"Total matches: {result['total_matches']}")
        print(f"Finished matches: {result['finished_matches']}")
        print(f"Duplicate match IDs: {result['duplicate_ids']}")
        print(f"Missing required fields: {len(result['missing_fields'])}")
        print(
            "Finished matches without FT result: "
            f"{len(result['missing_ft_results'])}"
        )
        print(f"STATUS: {result['status']}")

        if result["errors"]:
            for error in result["errors"]:
                print(f" - {error}")

        if result["missing_fields"]:
            print("Missing field examples:", result["missing_fields"][:5])

        if result["missing_ft_results"]:
            print(
                "Missing FT result IDs:",
                result["missing_ft_results"][:5],
            )

    passed = sum(r["status"] == "PASS" for r in results)
    failed = sum(r["status"] == "FAIL" for r in results)
    errors = sum(r["status"] == "ERROR" for r in results)

    print("\n" + "=" * 75)
    print("FINAL VALIDATION SUMMARY")
    print("=" * 75)
    print(f"Total files: {len(results)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Errors: {errors}")

    if results and passed == len(results):
        print("\nALL SELECTED RAW FILES PASSED VALIDATION.")
    else:
        print("\nRAW DATA VALIDATION NEEDS ATTENTION.")


def main():

    parser = argparse.ArgumentParser(
        description="Validate raw OpenLigaDB JSON files."
    )

    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=RAW_DIR,
    )

    parser.add_argument(
        "--files",
        nargs="+",
        help="Specific JSON filenames to validate.",
    )

    parser.add_argument(
        "--no-expected-count",
        action="store_true",
        help="Disable the expected match count check.",
    )

    parser.add_argument(
        "--expected-matches",
        type=int,
        default=EXPECTED_MATCHES,
    )

    parser.add_argument(
        "--allow-unfinished",
        action="store_true",
        help="Allow matches that are not yet finished.",
    )

    args = parser.parse_args()

    results = validate_raw_files(
        raw_dir=args.raw_dir,
        files=args.files,
        expected_matches=(
            None if args.no_expected_count
            else args.expected_matches
        ),
        require_all_finished=not args.allow_unfinished,
    )

    print_summary(results)

    if not results or any(
        result["status"] != "PASS"
        for result in results
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
