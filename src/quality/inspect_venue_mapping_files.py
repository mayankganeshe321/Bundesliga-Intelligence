
import pandas as pd
from pathlib import Path

files = [
    "data/processed/dim_venue.csv",
    "data/processed/dim_venue_standardized.csv",
    "data/processed/venue_canonical_mapping.csv",
    "data/processed/dim_venue_city_resolved.csv",
]

for file in files:
    path = Path(file)

    if not path.exists():
        print(f"\nFILE NOT FOUND: {file}")
        continue

    df = pd.read_csv(path)

    print("\n" + "=" * 80)
    print("FILE:", file)
    print("=" * 80)

    print("\nColumns:")
    print(df.columns.tolist())

    print("\nTotal records:", len(df))

    if "canonical_stadium" in df.columns:
        print(
            "Non-null canonical stadium:",
            df["canonical_stadium"].notna().sum()
        )

    if "mapping_status" in df.columns:
        print("\nMapping status counts:")
        print(df["mapping_status"].value_counts(dropna=False))
    else:
        print("\nMapping status column: NOT FOUND")

    print("\nFirst 5 records:")
    print(df.head().to_string(index=False))
