
import pandas as pd
from pathlib import Path


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

INPUT_FILE = Path("data/processed/venue_canonical_mapping.csv")
OUTPUT_DIR = Path("data/processed")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 1. LOAD DATA
# --------------------------------------------------

df = pd.read_csv(INPUT_FILE)

print("=" * 70)
print("CANONICAL VENUE MAPPING VALIDATION")
print("=" * 70)

print(f"\nTotal records: {len(df)}")


# --------------------------------------------------
# 2. CHECK DUPLICATE VENUE IDs
# --------------------------------------------------

print("\n1. DUPLICATE VENUE IDs")

duplicate_ids = df[df.duplicated(subset=["venue_id"], keep=False)]

if duplicate_ids.empty:
    print("No duplicate venue IDs found.")
else:
    print(duplicate_ids.to_string(index=False))


# --------------------------------------------------
# 3. CHECK CANONICAL STADIUMS WITH MULTIPLE CITIES
# --------------------------------------------------

print("\n2. CANONICAL STADIUMS WITH MULTIPLE CITIES")

valid = df.dropna(subset=["canonical_stadium", "city"]).copy()

city_counts = (
    valid.groupby("canonical_stadium")["city"]
    .nunique()
    .reset_index(name="unique_city_count")
)

multiple_cities = city_counts[
    city_counts["unique_city_count"] > 1
]

if multiple_cities.empty:
    print("No multiple-city conflicts found.")
else:
    for stadium in multiple_cities["canonical_stadium"]:
        print(f"\nStadium: {stadium}")

        records = valid[
            valid["canonical_stadium"] == stadium
        ]

        print(
            records[["venue_id", "city", "stadium"]]
            .to_string(index=False)
        )


# --------------------------------------------------
# 4. CHECK MISSING CANONICAL STADIUMS
# --------------------------------------------------

print("\n3. MISSING CANONICAL STADIUMS")

missing_canonical = df[
    df["canonical_stadium"].isna()
]

print(f"Missing canonical stadiums: {len(missing_canonical)}")


# --------------------------------------------------
# 5. CHECK MAPPING STATUS
# --------------------------------------------------

print("\n4. MAPPING STATUS")

print(
    df["mapping_status"]
    .value_counts(dropna=False)
    .to_string()
)


# --------------------------------------------------
# 6. CHECK CANONICAL STADIUM DUPLICATES
# --------------------------------------------------

print("\n5. CANONICAL STADIUMS SHARED BY MULTIPLE VENUE IDs")

canonical_duplicates = df[
    df.duplicated(
        subset=["canonical_stadium"],
        keep=False
    )
    & df["canonical_stadium"].notna()
].sort_values(["canonical_stadium", "venue_id"])

if canonical_duplicates.empty:
    print("No shared canonical stadium names.")
else:
    print(
        canonical_duplicates[
            ["venue_id", "city", "stadium", "canonical_stadium"]
        ].to_string(index=False)
    )


# --------------------------------------------------
# 7. GENERATE VALIDATION REPORT
# --------------------------------------------------

summary = {
    "total_records": len(df),
    "duplicate_venue_ids": len(duplicate_ids),
    "multiple_city_conflicts": len(multiple_cities),
    "missing_canonical_stadiums": len(missing_canonical),
    "manually_mapped": (
        df["mapping_status"] == "MANUALLY_MAPPED"
    ).sum(),
    "unverified": (
        df["mapping_status"] == "UNVERIFIED"
    ).sum(),
}

summary_df = pd.DataFrame(
    list(summary.items()),
    columns=["validation_check", "result"]
)

summary_df.to_csv(
    OUTPUT_DIR / "venue_validation_summary.csv",
    index=False
)

canonical_duplicates.to_csv(
    OUTPUT_DIR / "venue_canonical_duplicates.csv",
    index=False
)

multiple_cities.to_csv(
    OUTPUT_DIR / "venue_city_conflicts.csv",
    index=False
)


# --------------------------------------------------
# 8. FINAL OUTPUT
# --------------------------------------------------

print("\n" + "=" * 70)
print("VALIDATION SUMMARY")
print("=" * 70)

for check, result in summary.items():
    print(f"{check}: {result}")

print("\nReports saved:")
print("- venue_validation_summary.csv")
print("- venue_canonical_duplicates.csv")
print("- venue_city_conflicts.csv")

print("\n" + "=" * 70)
print("VENUE MAPPING VALIDATION COMPLETED")
print("=" * 70)
