
import pandas as pd
from pathlib import Path


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

INPUT_FILE = Path(
    "data/processed/dim_venue_city_standardized.csv"
)

OUTPUT_DIR = Path("data/processed")

SUMMARY_FILE = OUTPUT_DIR / "venue_city_validation_summary.csv"
MISSING_FILE = OUTPUT_DIR / "venue_missing_cities.csv"
CONFLICT_FILE = OUTPUT_DIR / "venue_city_conflicts_after_standardization.csv"
DUPLICATE_FILE = OUTPUT_DIR / "venue_duplicate_ids.csv"
SUSPICIOUS_FILE = OUTPUT_DIR / "venue_suspicious_cities.csv"


# --------------------------------------------------
# 1. LOAD DATA
# --------------------------------------------------

df = pd.read_csv(INPUT_FILE)

print("=" * 70)
print("VENUE CITY VALIDATION")
print("=" * 70)

print(f"\nTotal records: {len(df)}")


# --------------------------------------------------
# 2. REQUIRED COLUMN CHECK
# --------------------------------------------------

required_columns = [
    "venue_id",
    "city",
    "city_standardized",
    "stadium",
    "city_standardization_status",
]

missing_columns = [
    column for column in required_columns
    if column not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing required columns: {missing_columns}"
    )


# --------------------------------------------------
# 3. DUPLICATE VENUE ID CHECK
# --------------------------------------------------

print("\n1. DUPLICATE VENUE IDs")

duplicate_ids = df[
    df["venue_id"].duplicated(keep=False)
].sort_values("venue_id")

if duplicate_ids.empty:
    print("No duplicate venue IDs found.")
else:
    print(f"Duplicate records: {len(duplicate_ids)}")
    print(duplicate_ids[
        ["venue_id", "city", "city_standardized", "stadium"]
    ].to_string(index=False))

duplicate_ids.to_csv(DUPLICATE_FILE, index=False)


# --------------------------------------------------
# 4. MISSING CITY CHECK
# --------------------------------------------------

print("\n2. MISSING STANDARDIZED CITIES")

missing_cities = df[
    df["city_standardized"].isna()
].copy()

print(f"Missing city records: {len(missing_cities)}")

missing_cities.to_csv(MISSING_FILE, index=False)


# --------------------------------------------------
# 5. MULTIPLE CITIES FOR SAME STADIUM
# --------------------------------------------------

print("\n3. CANONICAL STADIUMS WITH MULTIPLE CITIES")

valid_city_df = df.dropna(
    subset=["city_standardized", "canonical_stadium"]
).copy()

city_conflicts = (
    valid_city_df
    .groupby("canonical_stadium")
    .agg(
        city_count=("city_standardized", "nunique"),
        cities=(
            "city_standardized",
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

city_conflicts = city_conflicts[
    city_conflicts["city_count"] > 1
].sort_values(
    "city_count",
    ascending=False
)

if city_conflicts.empty:
    print("No multiple-city conflicts found.")
else:
    print(f"Conflicting stadiums: {len(city_conflicts)}")

    print(
        city_conflicts.to_string(index=False)
    )

city_conflicts.to_csv(
    CONFLICT_FILE,
    index=False
)


# --------------------------------------------------
# 6. SUSPICIOUS CITY VALUES
# --------------------------------------------------

print("\n4. SUSPICIOUS CITY VALUES")

suspicious_values = [
    "stadt",
    "sorry",
    "unknown",
    "null",
    "none",
    "n/a",
    "na",
]

suspicious_cities = df[
    df["city_standardized"]
    .astype("string")
    .str.strip()
    .str.lower()
    .isin(suspicious_values)
].copy()

print(
    f"Suspicious city records: {len(suspicious_cities)}"
)

if not suspicious_cities.empty:
    print(
        suspicious_cities[
            [
                "venue_id",
                "city",
                "city_standardized",
                "stadium",
            ]
        ].to_string(index=False)
    )

suspicious_cities.to_csv(
    SUSPICIOUS_FILE,
    index=False
)


# --------------------------------------------------
# 7. STANDARDIZATION STATUS SUMMARY
# --------------------------------------------------

print("\n5. STANDARDIZATION STATUS")

status_summary = (
    df["city_standardization_status"]
    .value_counts(dropna=False)
    .rename_axis("status")
    .reset_index(name="record_count")
)

print(status_summary.to_string(index=False))


# --------------------------------------------------
# 8. CREATE VALIDATION SUMMARY
# --------------------------------------------------

summary = pd.DataFrame([
    {
        "check": "total_records",
        "count": len(df),
    },
    {
        "check": "duplicate_venue_records",
        "count": len(duplicate_ids),
    },
    {
        "check": "missing_standardized_cities",
        "count": len(missing_cities),
    },
    {
        "check": "stadiums_with_multiple_cities",
        "count": len(city_conflicts),
    },
    {
        "check": "suspicious_city_records",
        "count": len(suspicious_cities),
    },
    {
        "check": "unique_standardized_cities",
        "count": df["city_standardized"].nunique(),
    },
])

summary.to_csv(
    SUMMARY_FILE,
    index=False
)


# --------------------------------------------------
# 9. FINAL SUMMARY
# --------------------------------------------------

print("\n" + "=" * 70)
print("FINAL VALIDATION SUMMARY")
print("=" * 70)

print(summary.to_string(index=False))

print("\nREPORT FILES GENERATED:")

print(f"1. {SUMMARY_FILE}")
print(f"2. {MISSING_FILE}")
print(f"3. {CONFLICT_FILE}")
print(f"4. {DUPLICATE_FILE}")
print(f"5. {SUSPICIOUS_FILE}")

print("\n" + "=" * 70)
print("VENUE CITY VALIDATION COMPLETED")
print("=" * 70)
