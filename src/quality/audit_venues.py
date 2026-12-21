
import pandas as pd
import re
from pathlib import Path

INPUT = Path("data/processed/dim_venue.csv")
OUTPUT_DIR = Path("data/processed")

df = pd.read_csv(INPUT)

print("=" * 70)
print("VENUE DATA QUALITY AUDIT")
print("=" * 70)

# 1. Missing information
print("\n1. MISSING INFORMATION")

for column in ["city", "stadium"]:
    missing = df[column].isna().sum()

    print(f"{column}: {missing} missing")

# 2. Normalize names for comparison only.
# Original names will NOT be modified.

def normalize(value):

    if pd.isna(value):
        return None

    value = str(value).lower().strip()
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"[-_.]", "", value)

    return value


df["city_normalized"] = df["city"].apply(normalize)
df["stadium_normalized"] = df["stadium"].apply(normalize)

# 3. Duplicate normalized city + stadium combinations
print("\n2. POTENTIAL DUPLICATE STADIUMS")

valid = df.dropna(
    subset=["city_normalized", "stadium_normalized"]
)

duplicates = valid[
    valid.duplicated(
        subset=["city_normalized", "stadium_normalized"],
        keep=False
    )
].sort_values(
    ["city_normalized", "stadium_normalized", "venue_id"]
)

if duplicates.empty:
    print("No duplicate combinations found.")

else:
    print(
        duplicates[
            ["venue_id", "city", "stadium"]
        ].to_string(index=False)
    )

# 4. Repeated stadium names across different IDs
print("\n3. SAME STADIUM NAME ACROSS DIFFERENT IDs")

stadium_duplicates = valid[
    valid.duplicated(
        subset=["stadium_normalized"],
        keep=False
    )
].sort_values(
    ["stadium_normalized", "venue_id"]
)

if stadium_duplicates.empty:
    print("No repeated stadium names found.")

else:
    print(
        stadium_duplicates[
            ["venue_id", "city", "stadium"]
        ].to_string(index=False)
    )

# 5. Suspicious metadata
print("\n4. SUSPICIOUS VALUES")

suspicious = df[
    df["city"].astype("string").str.lower().isin(
        ["sorry", "stadt", "hamburgt", "leibzig", "leverfkusen"]
    )
    |
    df["stadium"].astype("string").str.lower().isin(
        ["sorry", "stadt"]
    )
]

print(
    suspicious[
        ["venue_id", "city", "stadium"]
    ].to_string(index=False)
)

# 6. Save audit reports
duplicates.to_csv(
    OUTPUT_DIR / "venue_duplicate_candidates.csv",
    index=False
)

suspicious.to_csv(
    OUTPUT_DIR / "venue_suspicious_records.csv",
    index=False
)

print("\n" + "=" * 70)
print("VENUE AUDIT COMPLETED")
print("=" * 70)

print(f"Total venue IDs: {len(df)}")
print(f"Duplicate candidates: {len(duplicates)}")
print(f"Suspicious records: {len(suspicious)}")

print("\nAudit reports saved in data/processed/")
