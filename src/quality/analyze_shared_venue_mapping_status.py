
import pandas as pd
import re
from pathlib import Path

INPUT_FILE = Path("data/processed/dim_venue_final.csv")

OUTPUT_FILE = Path(
    "data/processed/shared_venue_mapping_status_audit.csv"
)

df = pd.read_csv(INPUT_FILE)


def normalize_name(value):
    if pd.isna(value):
        return None

    value = str(value).strip().lower()
    value = re.sub(r"[^a-z0-9äöüß]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()

    return value if value else None


df["canonical_key"] = (
    df["canonical_stadium"].apply(normalize_name)
)

df = df.dropna(subset=["canonical_key"])

shared = (
    df.groupby("canonical_key")
    .agg(
        canonical_stadium=("canonical_stadium", "first"),
        venue_count=("venue_id", "nunique"),

        venue_ids=(
            "venue_id",
            lambda x: ", ".join(
                map(str, sorted(set(x)))
            )
        ),

        manually_mapped_count=(
            "mapping_status",
            lambda x: (x == "MANUALLY_MAPPED").sum()
        ),

        unverified_count=(
            "mapping_status",
            lambda x: (x == "UNVERIFIED").sum()
        ),

        source_names=(
            "stadium",
            lambda x: " | ".join(
                sorted(set(x.dropna().astype(str)))
            )
        ),

        cities=(
            "canonical_city",
            lambda x: " | ".join(
                sorted(set(x.dropna().astype(str)))
            )
        ),
    )
    .reset_index(drop=True)
)

shared = shared[
    shared["venue_count"] > 1
].sort_values(
    ["manually_mapped_count", "venue_count"],
    ascending=False
)

shared.to_csv(OUTPUT_FILE, index=False)

print("=" * 70)
print("SHARED VENUE MAPPING STATUS ANALYSIS")
print("=" * 70)

print("\nTotal shared groups:", len(shared))

print("\nGroup classification:")

print(
    "Groups containing manual mappings:",
    (shared["manually_mapped_count"] > 0).sum()
)

print(
    "Groups containing only unverified records:",
    (shared["manually_mapped_count"] == 0).sum()
)

print(
    "Groups containing both statuses:",
    (
        (shared["manually_mapped_count"] > 0)
        & (shared["unverified_count"] > 0)
    ).sum()
)

print("\nDetailed results:")
print(shared.to_string(index=False))

print("\nReport generated:", OUTPUT_FILE)
