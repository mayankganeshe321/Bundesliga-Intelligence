
import pandas as pd
from pathlib import Path


# ==================================================
# CONFIGURATION
# ==================================================

INPUT_FILE = Path(
    "data/processed/dim_venue_city_standardized.csv"
)

OUTPUT_DIR = Path("data/processed")

OUTPUT_FILE = OUTPUT_DIR / "dim_venue_city_resolved.csv"

REPORT_FILE = OUTPUT_DIR / "venue_city_conflict_resolution_report.csv"


# ==================================================
# 1. LOAD DATA
# ==================================================

df = pd.read_csv(INPUT_FILE)

print("=" * 70)
print("VENUE CITY CONFLICT RESOLUTION")
print("=" * 70)

print(f"\nTotal venue records: {len(df)}")


# ==================================================
# 2. VALIDATE REQUIRED COLUMNS
# ==================================================

required_columns = [
    "venue_id",
    "city_standardized",
    "canonical_stadium",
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
# 3. CREATE CANONICAL CITY COLUMN
# ==================================================

df["canonical_city"] = df["city_standardized"].copy()

df["city_resolution_status"] = "UNCHANGED"


# ==================================================
# 4. DEFINE VERIFIED GEOGRAPHICAL ALIASES
# ==================================================

city_resolution_mapping = {

    # Hoffenheim is a locality within Sinsheim
    "Hoffenheim": "Sinsheim",

    # Schalke is a district of Gelsenkirchen
    "Schalke": "Gelsenkirchen",

}


# ==================================================
# 5. RESOLVE CITY CONFLICTS
# ==================================================

for original_city, canonical_city in city_resolution_mapping.items():

    mask = (
        df["canonical_city"]
        .astype("string")
        .str.strip()
        .str.casefold()
        == original_city.casefold()
    )

    df.loc[mask, "canonical_city"] = canonical_city

    df.loc[
        mask,
        "city_resolution_status"
    ] = "GEOGRAPHICAL_ALIAS_RESOLVED"


# ==================================================
# 6. GENERATE RESOLUTION REPORT
# ==================================================

report = df[
    [
        "venue_id",
        "city_standardized",
        "canonical_city",
        "canonical_stadium",
        "city_resolution_status",
    ]
].copy()


# ==================================================
# 7. SAVE OUTPUT
# ==================================================

df.to_csv(
    OUTPUT_FILE,
    index=False
)

report.to_csv(
    REPORT_FILE,
    index=False
)


# ==================================================
# 8. CHECK REMAINING CITY CONFLICTS
# ==================================================

print("\nREMAINING MULTIPLE-CITY CONFLICTS")

valid_df = df.dropna(
    subset=[
        "canonical_stadium",
        "canonical_city",
    ]
)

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
]

if conflicts.empty:
    print("No multiple-city conflicts found.")
else:
    print(
        conflicts.to_string(index=False)
    )


# ==================================================
# 9. SUMMARY
# ==================================================

print("\nRESOLUTION SUMMARY")

print(f"Total records: {len(df)}")

print(
    "Geographical aliases resolved:",
    (
        df["city_resolution_status"]
        == "GEOGRAPHICAL_ALIAS_RESOLVED"
    ).sum()
)

print(
    "Missing canonical cities:",
    df["canonical_city"].isna().sum()
)

print(
    "Unique canonical cities:",
    df["canonical_city"].nunique()
)

print("\nOUTPUT FILES")

print(f"Resolved dataset: {OUTPUT_FILE}")
print(f"Resolution report: {REPORT_FILE}")

print("\n" + "=" * 70)
print("CITY CONFLICT RESOLUTION COMPLETED")
print("=" * 70)
