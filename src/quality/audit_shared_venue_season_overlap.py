
from pathlib import Path
import pandas as pd

VENUE_FILE = Path(
    "data/processed/dim_venue_final.csv"
)

MATCH_FILE = Path(
    "data/processed/fact_match.csv"
)

OUTPUT_FILE = Path(
    "data/processed/shared_venue_season_overlap_audit.csv"
)

venues = pd.read_csv(VENUE_FILE)
matches = pd.read_csv(MATCH_FILE)

# Normalize IDs
venues["venue_id"] = pd.to_numeric(
    venues["venue_id"], errors="coerce"
)

matches["venue_id"] = pd.to_numeric(
    matches["venue_id"], errors="coerce"
)

# Remove records without venue IDs
matches = matches.dropna(subset=["venue_id"]).copy()

# Create season usage for every venue ID
usage = (
    matches.groupby("venue_id")
    .agg(
        seasons=(
            "season_start_year",
            lambda x: sorted(
                x.dropna().astype(int).unique().tolist()
            )
        ),
        match_count=("match_id", "count")
    )
    .reset_index()
)

# Attach usage to the complete venue dimension
data = venues.merge(
    usage,
    on="venue_id",
    how="left",
    validate="one_to_one"
)

data["match_count"] = data["match_count"].fillna(0)

data["seasons"] = data["seasons"].apply(
    lambda x: x if isinstance(x, list) else []
)

# Only analyse records with canonical stadium names
data = data.dropna(subset=["canonical_stadium"]).copy()

# Group by canonical stadium
rows = []

for canonical, group in data.groupby("canonical_stadium"):

    if len(group) < 2:
        continue

    records = group.sort_values("venue_id")

    for _, row in records.iterrows():

        overlapping_ids = []

        for _, other in records.iterrows():

            if row["venue_id"] == other["venue_id"]:
                continue

            overlap = sorted(
                set(row["seasons"]) & set(other["seasons"])
            )

            if overlap:
                overlapping_ids.append(
                    f'{int(other["venue_id"])}: {overlap}'
                )

        rows.append({
            "canonical_stadium": canonical,
            "venue_id": int(row["venue_id"]),
            "city": row["canonical_city"],
            "original_stadium": row["stadium"],
            "mapping_status": row["mapping_status"],
            "seasons_used": ", ".join(
                map(str, row["seasons"])
            ),
            "match_count": int(row["match_count"]),
            "overlapping_venue_ids": " | ".join(
                overlapping_ids
            ) if overlapping_ids else "NONE"
        })

result = pd.DataFrame(rows)

result.to_csv(OUTPUT_FILE, index=False)

print("=" * 70)
print("SHARED VENUE SEASON OVERLAP AUDIT")
print("=" * 70)

print("Shared canonical records:", len(result))
print(
    "Records with overlapping venue IDs:",
    (result["overlapping_venue_ids"] != "NONE").sum()
)

print("\nDETAILED RESULTS:\n")

print(result.to_string(index=False))

print("\nReport saved:", OUTPUT_FILE)
print("\nAUDIT COMPLETED")
