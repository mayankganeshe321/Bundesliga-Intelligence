
from pathlib import Path
import pandas as pd

VENUE_FILE = Path(
    "data/processed/changed_venue_names_audit.csv"
)

MATCH_FILE = Path(
    "data/processed/fact_match.csv"
)

OUTPUT_FILE = Path(
    "data/processed/changed_venue_season_audit.csv"
)

# --------------------------------------------------
# 1. LOAD DATA
# --------------------------------------------------

venues = pd.read_csv(VENUE_FILE)
matches = pd.read_csv(MATCH_FILE)

print("=" * 70)
print("CHANGED VENUE SEASON AUDIT")
print("=" * 70)

# --------------------------------------------------
# 2. VALIDATE REQUIRED COLUMNS
# --------------------------------------------------

required_venue_columns = [
    "venue_id",
    "stadium",
    "canonical_stadium"
]

required_match_columns = [
    "match_id",
    "league_shortcut",
    "season_start_year",
    "venue_id"
]

for column in required_venue_columns:
    if column not in venues.columns:
        raise ValueError(
            f"Missing column in venue file: {column}"
        )

for column in required_match_columns:
    if column not in matches.columns:
        raise ValueError(
            f"Missing column in match file: {column}"
        )

# --------------------------------------------------
# 3. NORMALIZE VENUE IDs
# --------------------------------------------------

venues["venue_id"] = pd.to_numeric(
    venues["venue_id"],
    errors="coerce"
)

matches["venue_id"] = pd.to_numeric(
    matches["venue_id"],
    errors="coerce"
)

matches = matches.dropna(
    subset=["venue_id"]
).copy()

# --------------------------------------------------
# 4. GROUP MATCHES BY VENUE
# --------------------------------------------------

season_usage = (
    matches.groupby("venue_id")
    .agg(
        seasons_used=(
            "season_start_year",
            lambda x: sorted(
                x.dropna().astype(int).unique().tolist()
            )
        ),
        leagues_used=(
            "league_shortcut",
            lambda x: sorted(
                x.dropna().astype(str).unique().tolist()
            )
        ),
        match_count=("match_id", "count")
    )
    .reset_index()
)

# --------------------------------------------------
# 5. MERGE VENUE AND SEASON INFORMATION
# --------------------------------------------------

result = venues.merge(
    season_usage,
    on="venue_id",
    how="left",
    validate="one_to_one"
)

result["seasons_used"] = result[
    "seasons_used"
].apply(
    lambda x: ", ".join(map(str, x))
    if isinstance(x, list)
    else "NO MATCHES FOUND"
)

result["leagues_used"] = result[
    "leagues_used"
].apply(
    lambda x: ", ".join(x)
    if isinstance(x, list)
    else "NO MATCHES FOUND"
)

result["match_count"] = (
    result["match_count"]
    .fillna(0)
    .astype(int)
)

# --------------------------------------------------
# 6. SAVE AUDIT REPORT
# --------------------------------------------------

result = result.sort_values("venue_id")

result.to_csv(
    OUTPUT_FILE,
    index=False
)

# --------------------------------------------------
# 7. DISPLAY RESULTS
# --------------------------------------------------

print("\nVENUE SEASON DETAILS:\n")

print(
    result[
        [
            "venue_id",
            "stadium",
            "canonical_stadium",
            "seasons_used",
            "leagues_used",
            "match_count"
        ]
    ].to_string(index=False)
)

print("\n" + "=" * 70)

print("SUMMARY")
print("Total changed venue records:", len(result))

print(
    "Venue IDs with matches:",
    (result["match_count"] > 0).sum()
)

print(
    "Venue IDs without matches:",
    (result["match_count"] == 0).sum()
)

print(
    "Total matches represented:",
    result["match_count"].sum()
)

print("\nReport saved:", OUTPUT_FILE)

print("\nCHANGED VENUE SEASON AUDIT COMPLETED")
