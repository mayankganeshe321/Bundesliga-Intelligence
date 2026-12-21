
from pathlib import Path
import pandas as pd

INPUT_FILE = Path(
    "data/processed/manual_venue_mapping_review.csv"
)

OUTPUT_FILE = Path(
    "data/processed/changed_venue_names_audit.csv"
)

df = pd.read_csv(INPUT_FILE)

# Extract only records where the canonical name differs
# from the source name after normalization.
changed = df[
    df["mapping_review_category"] == "NAME_CHANGED"
].copy()

# Add review categories.
historical_renames = {
    "Easy-Credit-Stadion",
    "easyCredit-Stadion",
}

changed["review_type"] = changed["stadium"].apply(
    lambda name: (
        "POSSIBLE_HISTORICAL_RENAME"
        if name in historical_renames
        else "SPELLING_OR_NAMING_CHANGE_REVIEW"
    )
)

# Preserve the original fields and add a manual review column.
changed["verification_status"] = "PENDING"
changed["verification_source"] = ""

columns = [
    "venue_id",
    "city",
    "stadium",
    "canonical_stadium",
    "canonical_city",
    "mapping_status",
    "review_type",
    "verification_status",
    "verification_source",
]

changed = changed[columns].sort_values("venue_id")

changed.to_csv(OUTPUT_FILE, index=False)

print("=" * 70)
print("CHANGED VENUE NAME AUDIT")
print("=" * 70)

print(f"\nChanged records: {len(changed)}")

print("\nReview category distribution:")
print(changed["review_type"].value_counts())

print("\nRecords requiring review:")
print(changed.to_string(index=False))

print(f"\nReport saved: {OUTPUT_FILE}")
