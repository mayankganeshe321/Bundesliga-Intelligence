
import pandas as pd
import re
from pathlib import Path


# ==================================================
# CONFIGURATION
# ==================================================

INPUT_FILE = Path(
    "data/processed/dim_venue_final.csv"
)

OUTPUT_DIR = Path("data/processed")

SUMMARY_FILE = OUTPUT_DIR / "canonical_venue_audit_summary.csv"
MISSING_FILE = OUTPUT_DIR / "canonical_venue_missing.csv"
UNVERIFIED_FILE = OUTPUT_DIR / "canonical_venue_unverified.csv"
DUPLICATE_ID_FILE = OUTPUT_DIR / "canonical_venue_duplicate_ids.csv"
SHARED_FILE = OUTPUT_DIR / "canonical_venue_shared_ids.csv"
VARIANT_FILE = OUTPUT_DIR / "canonical_venue_name_variants.csv"
CITY_CONFLICT_FILE = OUTPUT_DIR / "canonical_venue_city_conflicts.csv"


# ==================================================
# 1. LOAD DATA
# ==================================================

if not INPUT_FILE.exists():
    raise FileNotFoundError(
        f"Input file not found: {INPUT_FILE}"
    )

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(INPUT_FILE)

print("=" * 70)
print("CANONICAL VENUE MAPPING AUDIT")
print("=" * 70)

print(f"\nTotal records: {len(df)}")


# ==================================================
# 2. VALIDATE REQUIRED COLUMNS
# ==================================================

required_columns = [
    "venue_id",
    "stadium",
    "canonical_stadium",
    "canonical_city",
    "mapping_status",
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
# 3. VALIDATE MAPPING STATUS
# ==================================================

df["mapping_status"] = (
    df["mapping_status"]
    .fillna("STATUS_NOT_DEFINED")
    .astype(str)
    .str.upper()
    .str.strip()
)

allowed_statuses = {
    "MANUALLY_MAPPED",
    "UNVERIFIED",
}

unknown_statuses = set(
    df["mapping_status"].unique()
) - allowed_statuses

if unknown_statuses:
    raise ValueError(
        f"Unexpected mapping statuses found: {unknown_statuses}"
    )

print("\nMapping status distribution:")
print(
    df["mapping_status"]
    .value_counts()
    .to_string()
)


# ==================================================
# 4. NORMALIZE TEXT FOR COMPARISON
# ==================================================

def normalize_name(value):

    if pd.isna(value):
        return None

    value = str(value).strip().lower()

    value = re.sub(
        r"[^a-z0-9äöüß]+",
        " ",
        value
    )

    value = re.sub(
        r"\s+",
        " ",
        value
    ).strip()

    return value if value else None


df["canonical_stadium_key"] = (
    df["canonical_stadium"].apply(normalize_name)
)

df["source_stadium_key"] = (
    df["stadium"].apply(normalize_name)
)


# ==================================================
# 5. DUPLICATE VENUE ID CHECK
# ==================================================

print("\n1. DUPLICATE VENUE IDs")

duplicate_ids = df[
    df["venue_id"].duplicated(keep=False)
].sort_values("venue_id")

print(f"Duplicate records: {len(duplicate_ids)}")

if duplicate_ids.empty:
    print("No duplicate venue IDs found.")

duplicate_ids.to_csv(
    DUPLICATE_ID_FILE,
    index=False
)


# ==================================================
# 6. MISSING CANONICAL STADIUMS
# ==================================================

print("\n2. MISSING CANONICAL STADIUMS")

missing_canonical = df[
    df["canonical_stadium_key"].isna()
].copy()

print(
    f"Missing canonical stadiums: {len(missing_canonical)}"
)

missing_canonical.to_csv(
    MISSING_FILE,
    index=False
)


# ==================================================
# 7. MAPPING STATUS CLASSIFICATION
# ==================================================

print("\n3. MAPPING STATUS AUDIT")

unverified = df[
    df["mapping_status"] == "UNVERIFIED"
].copy()

manually_mapped = df[
    df["mapping_status"] == "MANUALLY_MAPPED"
].copy()

print(
    f"Unverified records: {len(unverified)}"
)

print(
    f"Manually mapped records: {len(manually_mapped)}"
)

unverified.to_csv(
    UNVERIFIED_FILE,
    index=False
)


# ==================================================
# 8. CANONICAL STADIUMS SHARED BY MULTIPLE VENUE IDs
# ==================================================

print("\n4. CANONICAL STADIUMS SHARED BY MULTIPLE IDs")

valid_mapping = df[
    df["canonical_stadium_key"].notna()
].copy()

shared_stadiums = (
    valid_mapping
    .groupby("canonical_stadium_key")
    .agg(
        canonical_stadium=(
            "canonical_stadium",
            "first"
        ),
        venue_count=(
            "venue_id",
            "nunique"
        ),
        venue_ids=(
            "venue_id",
            lambda values: ", ".join(
                map(str, sorted(set(values)))
            )
        ),
        source_names=(
            "stadium",
            lambda values: " | ".join(
                sorted(
                    set(
                        values.dropna().astype(str)
                    )
                )
            )
        ),
        cities=(
            "canonical_city",
            lambda values: " | ".join(
                sorted(
                    set(
                        values.dropna().astype(str)
                    )
                )
            )
        ),
    )
    .reset_index(drop=True)
)

shared_stadiums = shared_stadiums[
    shared_stadiums["venue_count"] > 1
].sort_values(
    "venue_count",
    ascending=False
)

print(
    "Canonical stadiums shared by multiple IDs:",
    len(shared_stadiums)
)

if shared_stadiums.empty:
    print("No shared canonical stadiums found.")
else:
    print(
        shared_stadiums.to_string(index=False)
    )

shared_stadiums.to_csv(
    SHARED_FILE,
    index=False
)


# ==================================================
# 9. POTENTIAL STADIUM NAME VARIANTS
# ==================================================

print("\n5. POTENTIAL STADIUM NAME VARIANTS")

variant_data = df.dropna(
    subset=[
        "source_stadium_key",
        "canonical_stadium_key",
    ]
).copy()

variant_groups = (
    variant_data
    .groupby("canonical_stadium_key")
    .agg(
        canonical_names=(
            "canonical_stadium",
            lambda values: " | ".join(
                sorted(set(values.astype(str)))
            )
        ),
        original_names=(
            "stadium",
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
        source_name_count=(
            "source_stadium_key",
            "nunique"
        ),
    )
    .reset_index()
)

variant_groups = variant_groups[
    variant_groups["source_name_count"] > 1
].sort_values(
    "source_name_count",
    ascending=False
)

print(
    "Potential name-variant groups:",
    len(variant_groups)
)

variant_groups.to_csv(
    VARIANT_FILE,
    index=False
)


# ==================================================
# 10. CANONICAL STADIUM CITY CONFLICTS
# ==================================================

print("\n6. CANONICAL STADIUM CITY CONFLICTS")

valid_city_mapping = df.dropna(
    subset=[
        "canonical_stadium_key",
        "canonical_city",
    ]
).copy()

valid_city_mapping = valid_city_mapping[
    valid_city_mapping["canonical_city"]
    .astype(str)
    .str.strip()
    .ne("")
]

city_conflicts = (
    valid_city_mapping
    .groupby("canonical_stadium_key")
    .agg(
        canonical_stadium=(
            "canonical_stadium",
            "first"
        ),
        city_count=(
            "canonical_city",
            "nunique"
        ),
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
    .reset_index(drop=True)
)

city_conflicts = city_conflicts[
    city_conflicts["city_count"] > 1
]

print(
    "Canonical stadium city conflicts:",
    len(city_conflicts)
)

if city_conflicts.empty:
    print("No canonical stadium city conflicts found.")
else:
    print(
        city_conflicts.to_string(index=False)
    )

city_conflicts.to_csv(
    CITY_CONFLICT_FILE,
    index=False
)


# ==================================================
# 11. FINAL AUDIT SUMMARY
# ==================================================

summary = pd.DataFrame([
    {
        "check": "total_venue_records",
        "count": len(df),
    },
    {
        "check": "unique_venue_ids",
        "count": df["venue_id"].nunique(),
    },
    {
        "check": "duplicate_venue_records",
        "count": len(duplicate_ids),
    },
    {
        "check": "missing_canonical_stadiums",
        "count": len(missing_canonical),
    },
    {
        "check": "unverified_records",
        "count": len(unverified),
    },
    {
        "check": "manually_mapped_records",
        "count": len(manually_mapped),
    },
    {
        "check": "shared_canonical_stadiums",
        "count": len(shared_stadiums),
    },
    {
        "check": "potential_name_variant_groups",
        "count": len(variant_groups),
    },
    {
        "check": "canonical_stadium_city_conflicts",
        "count": len(city_conflicts),
    },
])

summary.to_csv(
    SUMMARY_FILE,
    index=False
)


# ==================================================
# 12. FINAL CONSISTENCY CHECKS
# ==================================================

print("\n7. FINAL CONSISTENCY CHECKS")

print(
    "Mapping status total:",
    len(manually_mapped) + len(unverified)
)

print(
    "Records with canonical stadium:",
    len(valid_mapping)
)

print(
    "Records without canonical stadium:",
    len(missing_canonical)
)

print(
    "Mapping status classification:",
    "PASS"
    if len(manually_mapped) + len(unverified) == len(df)
    else "FAIL"
)


# ==================================================
# 13. PRINT RESULTS
# ==================================================

print("\n" + "=" * 70)
print("FINAL CANONICAL VENUE AUDIT SUMMARY")
print("=" * 70)

print(
    summary.to_string(index=False)
)

print("\nGENERATED REPORTS")

print(f"1. {SUMMARY_FILE}")
print(f"2. {MISSING_FILE}")
print(f"3. {UNVERIFIED_FILE}")
print(f"4. {DUPLICATE_ID_FILE}")
print(f"5. {SHARED_FILE}")
print(f"6. {VARIANT_FILE}")
print(f"7. {CITY_CONFLICT_FILE}")

print("\n" + "=" * 70)
print("CANONICAL VENUE MAPPING AUDIT COMPLETED")
print("=" * 70)
