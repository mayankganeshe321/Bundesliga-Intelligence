
import pandas as pd
import re
from pathlib import Path


# ==================================================
# CONFIGURATION
# ==================================================

INPUT_FILE = Path("data/processed/dim_venue_final.csv")

OUTPUT_FILE = Path(
    "data/processed/manual_venue_mapping_review.csv"
)

SUMMARY_FILE = Path(
    "data/processed/manual_venue_mapping_review_summary.csv"
)


# ==================================================
# 1. LOAD DATA
# ==================================================

df = pd.read_csv(INPUT_FILE)

required_columns = [
    "venue_id",
    "city",
    "stadium",
    "canonical_stadium",
    "canonical_city",
    "mapping_status",
]

missing = [
    col for col in required_columns
    if col not in df.columns
]

if missing:
    raise ValueError(f"Missing columns: {missing}")


# ==================================================
# 2. NORMALIZE NAMES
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


df["source_name_key"] = (
    df["stadium"].apply(normalize_name)
)

df["canonical_name_key"] = (
    df["canonical_stadium"].apply(normalize_name)
)


# ==================================================
# 3. ANALYZE CANONICAL GROUPS
# ==================================================

group_analysis = (
    df.dropna(subset=["canonical_name_key"])
    .groupby("canonical_name_key")
    .agg(
        group_venue_count=("venue_id", "nunique"),

        group_manual_count=(
            "mapping_status",
            lambda x: (x == "MANUALLY_MAPPED").sum()
        ),

        group_unverified_count=(
            "mapping_status",
            lambda x: (x == "UNVERIFIED").sum()
        ),

        group_cities=(
            "canonical_city",
            lambda x: " | ".join(
                sorted(set(x.dropna().astype(str)))
            )
        ),
    )
    .reset_index()
)


# ==================================================
# 4. FILTER MANUALLY MAPPED RECORDS
# ==================================================

manual = df[
    df["mapping_status"] == "MANUALLY_MAPPED"
].copy()

manual = manual.merge(
    group_analysis,
    on="canonical_name_key",
    how="left",
    validate="many_to_one"
)


# ==================================================
# 5. COMPARE SOURCE AND CANONICAL NAMES
# ==================================================

manual["name_changed_after_normalization"] = (
    manual["source_name_key"]
    != manual["canonical_name_key"]
)

manual["mapping_review_category"] = (
    manual["name_changed_after_normalization"]
    .map({
        True: "NAME_CHANGED",
        False: "SAME_AFTER_NORMALIZATION",
    })
)


# ==================================================
# 6. SELECT REVIEW COLUMNS
# ==================================================

review_columns = [
    "venue_id",
    "city",
    "stadium",
    "canonical_stadium",
    "canonical_city",
    "mapping_status",
    "mapping_review_category",
    "group_venue_count",
    "group_manual_count",
    "group_unverified_count",
    "group_cities",
]

review = manual[review_columns].sort_values(
    ["canonical_stadium", "venue_id"]
)

review.to_csv(
    OUTPUT_FILE,
    index=False
)


# ==================================================
# 7. SUMMARY
# ==================================================

summary = pd.DataFrame([
    {
        "metric": "Total manually mapped records",
        "count": len(manual),
    },
    {
        "metric": "Same after normalization",
        "count": (
            manual["mapping_review_category"]
            == "SAME_AFTER_NORMALIZATION"
        ).sum(),
    },
    {
        "metric": "Names changed",
        "count": (
            manual["mapping_review_category"]
            == "NAME_CHANGED"
        ).sum(),
    },
    {
        "metric": "Manual records belonging to shared groups",
        "count": (
            manual["group_venue_count"] > 1
        ).sum(),
    },
    {
        "metric": "Manual records in mixed-status groups",
        "count": (
            (manual["group_manual_count"] > 0)
            & (manual["group_unverified_count"] > 0)
        ).sum(),
    },
])

summary.to_csv(
    SUMMARY_FILE,
    index=False
)


# ==================================================
# 8. PRINT RESULTS
# ==================================================

print("=" * 70)
print("MANUAL VENUE MAPPING REVIEW")
print("=" * 70)

print("\nSUMMARY:")
print(summary.to_string(index=False))

print("\nMANUALLY MAPPED RECORDS:")
print(review.to_string(index=False))

print("\nGenerated reports:")
print(OUTPUT_FILE)
print(SUMMARY_FILE)

print("\nMANUAL VENUE MAPPING REVIEW COMPLETED")
