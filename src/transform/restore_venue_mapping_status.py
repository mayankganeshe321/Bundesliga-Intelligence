
import pandas as pd
from pathlib import Path

resolved_path = Path("data/processed/dim_venue_city_resolved.csv")
mapping_path = Path("data/processed/venue_canonical_mapping.csv")

output_path = Path("data/processed/dim_venue_final.csv")
report_path = Path("data/processed/venue_mapping_reconciliation_report.csv")

resolved = pd.read_csv(resolved_path)
mapping = pd.read_csv(mapping_path)

# Validate unique venue IDs before joining
if resolved["venue_id"].duplicated().any():
    raise ValueError("Duplicate venue IDs found in resolved venue data.")

if mapping["venue_id"].duplicated().any():
    raise ValueError("Duplicate venue IDs found in mapping ledger.")

# Keep mapping ledger as the authority for mapping status
ledger = mapping[
    ["venue_id", "canonical_stadium", "mapping_status"]
].copy()

# Rename ledger canonical field for comparison
ledger = ledger.rename(
    columns={"canonical_stadium": "ledger_canonical_stadium"}
)

# Merge mapping information into resolved venue data
final = resolved.merge(
    ledger,
    on="venue_id",
    how="left",
    validate="one_to_one"
)

# Check missing mapping statuses
if final["mapping_status"].isna().any():
    raise ValueError("Some venue IDs have no mapping status in the ledger.")

# Compare canonical stadium values between both files
final["canonical_name_match"] = (
    final["canonical_stadium"].fillna("")
    == final["ledger_canonical_stadium"].fillna("")
)

mismatches = final[~final["canonical_name_match"]]

# Preserve existing canonical_stadium column.
# The ledger is used only to restore mapping_status.
final = final.drop(columns=["ledger_canonical_stadium"])

# Save final dataset
final.to_csv(output_path, index=False)

# Generate reconciliation report
report = pd.DataFrame({
    "metric": [
        "Total venue records",
        "Unique venue IDs",
        "Manually mapped",
        "Unverified",
        "Missing canonical stadiums",
        "Canonical name mismatches",
    ],
    "count": [
        len(final),
        final["venue_id"].nunique(),
        (final["mapping_status"] == "MANUALLY_MAPPED").sum(),
        (final["mapping_status"] == "UNVERIFIED").sum(),
        final["canonical_stadium"].isna().sum(),
        len(mismatches),
    ]
})

report.to_csv(report_path, index=False)

print("=" * 65)
print("VENUE MAPPING STATUS RESTORATION")
print("=" * 65)

print("\nMapping status:")
print(final["mapping_status"].value_counts())

print("\nReconciliation report:")
print(report.to_string(index=False))

print("\nCanonical name mismatches:", len(mismatches))

if len(mismatches) > 0:
    print("\nMismatch details:")
    print(
        mismatches[
            ["venue_id", "canonical_stadium", "mapping_status"]
        ].to_string(index=False)
    )

print("\nFinal dataset:", output_path)
print("Report:", report_path)
