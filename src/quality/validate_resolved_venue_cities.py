
import pandas as pd
from pathlib import Path


# ==================================================
# CONFIGURATION
# ==================================================

INPUT_FILE = Path(
    "data/processed/dim_venue_city_resolved.csv"
)

OUTPUT_DIR = Path("data/processed")

SUMMARY_FILE = OUTPUT_DIR / "resolved_venue_city_validation_summary.csv"
DUPLICATE_FILE = OUTPUT_DIR / "resolved_venue_duplicate_ids.csv"
MISSING_FILE = OUTPUT_DIR / "resolved_venue_missing_cities.csv"
CHANGE_FILE = OUTPUT_DIR / "resolved_venue_city_changes.csv"
CONFLICT_FILE = OUTPUT_DIR / "resolved_venue_remaining_conflicts.csv"
PRESERVATION_FILE = OUTPUT_DIR / "resolved_venue_preservation_check.csv"


# ==================================================
# 1. LOAD DATA
# ==================================================

df = pd.read_csv(INPUT_FILE)

print("=" * 70)
print("RESOLVED VENUE CITY VALIDATION")
print("=" * 70)

print(f"\nTotal records: {len(df)}")


# ==================================================
# 2. CHECK REQUIRED COLUMNS
# ==================================================

required_columns = [
    "venue_id",
    "city_standardized",
    "canonical_city",
    "canonical_stadium",
    "city_resolution_status",
]

missing_columns = [
    column for column in required_columns
    if column not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing required columns: {missing_columns}"
    )


# ==================================================
# 3. DUPLICATE VENUE ID CHECK
# ==================================================

print("\n1. DUPLICATE VENUE IDs")

duplicates = df[
    df["venue_id"].duplicated(keep=False)
].sort_values("venue_id")

print(f"Duplicate records: {len(duplicates)}")

if duplicates.empty:
    print("No duplicate venue IDs found.")

duplicates.to_csv(
    DUPLICATE_FILE,
    index=False
)


# ==================================================
# 4. MISSING CANONICAL CITY CHECK
# ==================================================

print("\n2. MISSING CANONICAL CITIES")

missing_cities = df[
    df["canonical_city"].isna()
].copy()

print(f"Missing canonical cities: {len(missing_cities)}")

missing_cities.to_csv(
    MISSING_FILE,
    index=False
)


# ==================================================
# 5. ORIGINAL VS RESOLVED CITY CHANGES
# ==================================================

print("\n3. CITY STANDARDIZATION CHANGES")

changed_cities = df[
    df["city_standardized"].fillna("<MISSING>")
    !=
    df["canonical_city"].fillna("<MISSING>")
].copy()

print(f"Changed city records: {len(changed_cities)}")

if not changed_cities.empty:
    print(
        changed_cities[
            [
                "venue_id",
                "city_standardized",
                "canonical_city",
                "canonical_stadium",
            ]
        ].to_string(index=False)
    )

changed_cities.to_csv(
    CHANGE_FILE,
    index=False
)


# ==================================================
# 6. REMAINING STADIUM CITY CONFLICTS
# ==================================================

print("\n4. REMAINING MULTIPLE-CITY CONFLICTS")

valid_df = df.dropna(
    subset=[
        "canonical_stadium",
        "canonical_city",
    ]
).copy()

conflicts = (
    valid_df
    .groupby("canonical_stadium")
    .agg(
        city_count=("canonical_city", "nunique"),
        cities=(
            "canonical_city",
            lambda values: " | ".join(
                sorted(set(values.astype(str)))
            )
        ),
        venue_ids=(
            "venue_id",
            lambda values: ", ".join(
                map(str, sorted(set(values)))
            )
        ),
    )
    .reset_index()
)

conflicts = conflicts[
    conflicts["city_count"] > 1
].sort_values(
    "city_count",
    ascending=False
)

print(f"Remaining conflicts: {len(conflicts)}")

if conflicts.empty:
    print("No multiple-city conflicts found.")
else:
    print(conflicts.to_string(index=False))

conflicts.to_csv(
    CONFLICT_FILE,
    index=False
)


# ==================================================
# 7. ALIAS RESOLUTION COUNTS
# ==================================================

print("\n5. GEOGRAPHICAL ALIAS RESOLUTION")

alias_count = (
    df["city_resolution_status"]
    == "GEOGRAPHICAL_ALIAS_RESOLVED"
).sum()

unchanged_count = (
    df["city_resolution_status"]
    == "UNCHANGED"
).sum()

print(f"Aliases resolved: {alias_count}")
print(f"Unchanged records: {unchanged_count}")


# ==================================================
# 8. PRESERVATION CHECK
# ==================================================

print("\n6. DATA PRESERVATION CHECK")

preservation = pd.DataFrame([
    {
        "check": "total_records",
        "value": len(df),
    },
    {
        "check": "unique_venue_ids",
        "value": df["venue_id"].nunique(),
    },
    {
        "check": "duplicate_venue_ids",
        "value": len(duplicates),
    },
    {
        "check": "missing_canonical_cities",
        "value": len(missing_cities),
    },
    {
        "check": "resolved_alias_records",
        "value": alias_count,
    },
])

preservation.to_csv(
    PRESERVATION_FILE,
    index=False
)

print(preservation.to_string(index=False))


# ==================================================
# 9. FINAL VALIDATION SUMMARY
# ==================================================

summary = pd.DataFrame([
    {
        "validation": "total_records",
        "result": len(df),
    },
    {
        "validation": "unique_venue_ids",
        "result": df["venue_id"].nunique(),
    },
    {
        "validation": "duplicate_venue_records",
        "result": len(duplicates),
    },
    {
        "validation": "missing_canonical_cities",
        "result": len(missing_cities),
    },
    {
        "validation": "changed_city_records",
        "result": len(changed_cities),
    },
    {
        "validation": "remaining_city_conflicts",
        "result": len(conflicts),
    },
    {
        "validation": "resolved_alias_records",
        "result": alias_count,
    },
    {
        "validation": "unique_canonical_cities",
        "result": df["canonical_city"].nunique(),
    },
])

summary.to_csv(
    SUMMARY_FILE,
    index=False
)


# ==================================================
# 10. PRINT FINAL RESULTS
# ==================================================

print("\n" + "=" * 70)
print("FINAL VALIDATION SUMMARY")
print("=" * 70)

print(summary.to_string(index=False))

print("\nGENERATED REPORTS")

print(f"1. {SUMMARY_FILE}")
print(f"2. {DUPLICATE_FILE}")
print(f"3. {MISSING_FILE}")
print(f"4. {CHANGE_FILE}")
print(f"5. {CONFLICT_FILE}")
print(f"6. {PRESERVATION_FILE}")

print("\n" + "=" * 70)
print("RESOLVED VENUE CITY VALIDATION COMPLETED")
print("=" * 70)
