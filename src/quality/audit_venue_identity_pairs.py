
from pathlib import Path
from itertools import combinations
import re
import pandas as pd

VENUE_FILE = Path("data/processed/dim_venue_final.csv")
MATCH_FILE = Path("data/processed/fact_match.csv")

PAIR_OUTPUT = Path(
    "data/processed/venue_identity_pair_audit.csv"
)

DETAIL_OUTPUT = Path(
    "data/processed/venue_identity_match_details.csv"
)


def normalize_name(value):
    if pd.isna(value):
        return None

    value = str(value).lower().strip()
    value = re.sub(r"[^a-z0-9]", "", value)

    return value if value else None


# --------------------------------------------------
# 1. LOAD AND VALIDATE
# --------------------------------------------------

venues = pd.read_csv(VENUE_FILE)
matches = pd.read_csv(MATCH_FILE)

required_venue = [
    "venue_id",
    "city",
    "stadium",
    "canonical_stadium",
    "canonical_city",
    "mapping_status"
]

required_match = [
    "match_id",
    "venue_id",
    "season_start_year",
    "league_shortcut",
    "kickoff_utc",
    "matchday",
    "home_team_id",
    "away_team_id"
]

for col in required_venue:
    if col not in venues.columns:
        raise ValueError(f"Missing venue column: {col}")

for col in required_match:
    if col not in matches.columns:
        raise ValueError(f"Missing match column: {col}")


# --------------------------------------------------
# 2. NORMALIZE IDS AND CANONICAL NAMES
# --------------------------------------------------

venues["venue_id"] = pd.to_numeric(
    venues["venue_id"], errors="coerce"
)

matches["venue_id"] = pd.to_numeric(
    matches["venue_id"], errors="coerce"
)

venues = venues.dropna(subset=["venue_id"]).copy()
matches = matches.dropna(subset=["venue_id"]).copy()

venues["venue_id"] = venues["venue_id"].astype(int)
matches["venue_id"] = matches["venue_id"].astype(int)

venues["canonical_key"] = (
    venues["canonical_stadium"].apply(normalize_name)
)

venues = venues.dropna(subset=["canonical_key"])

# One row per venue ID must exist.
if venues["venue_id"].duplicated().any():
    raise ValueError("Duplicate venue IDs found in venue dimension.")

# --------------------------------------------------
# 3. BUILD SEASON USAGE
# --------------------------------------------------

usage = (
    matches.groupby("venue_id")
    .agg(
        seasons=(
            "season_start_year",
            lambda x: set(
                pd.to_numeric(x, errors="coerce")
                .dropna().astype(int)
            )
        ),
        match_count=("match_id", "count")
    )
    .reset_index()
)

venues = venues.merge(
    usage,
    on="venue_id",
    how="left",
    validate="one_to_one"
)

venues["seasons"] = venues["seasons"].apply(
    lambda x: x if isinstance(x, set) else set()
)

venues["match_count"] = (
    venues["match_count"].fillna(0).astype(int)
)

# --------------------------------------------------
# 4. FIND PAIRS WITH OVERLAPPING SEASONS
# --------------------------------------------------

pair_rows = []
detail_rows = []

matches["season_start_year"] = pd.to_numeric(
    matches["season_start_year"], errors="coerce"
)

for canonical_key, group in venues.groupby("canonical_key"):

    records = group.to_dict("records")

    if len(records) < 2:
        continue

    for a, b in combinations(records, 2):

        overlap = sorted(a["seasons"] & b["seasons"])

        if not overlap:
            continue

        pair_rows.append({
            "canonical_key": canonical_key,
            "canonical_stadium_a": a["canonical_stadium"],
            "canonical_stadium_b": b["canonical_stadium"],
            "venue_id_a": a["venue_id"],
            "venue_id_b": b["venue_id"],
            "original_name_a": a["stadium"],
            "original_name_b": b["stadium"],
            "city_a": a["canonical_city"],
            "city_b": b["canonical_city"],
            "status_a": a["mapping_status"],
            "status_b": b["mapping_status"],
            "overlapping_seasons": ", ".join(
                map(str, overlap)
            ),
            "overlap_season_count": len(overlap),
            "matches_a": a["match_count"],
            "matches_b": b["match_count"]
        })

        # Retrieve actual match records for both IDs
        # during their overlapping seasons.
        for venue_id in [a["venue_id"], b["venue_id"]]:

            subset = matches[
                (matches["venue_id"] == venue_id)
                & (
                    matches["season_start_year"].isin(overlap)
                )
            ]

            for _, match in subset.iterrows():

                detail_rows.append({
                    "canonical_key": canonical_key,
                    "venue_id": venue_id,
                    "match_id": match["match_id"],
                    "season_start_year": int(
                        match["season_start_year"]
                    ),
                    "league_shortcut": match["league_shortcut"],
                    "kickoff_utc": match["kickoff_utc"],
                    "matchday": match["matchday"],
                    "home_team_id": match["home_team_id"],
                    "away_team_id": match["away_team_id"]
                })


# --------------------------------------------------
# 5. SAVE RESULTS
# --------------------------------------------------

pair_df = pd.DataFrame(pair_rows)
detail_df = pd.DataFrame(detail_rows)

pair_df.to_csv(PAIR_OUTPUT, index=False)
detail_df.to_csv(DETAIL_OUTPUT, index=False)

# --------------------------------------------------
# 6. SUMMARY
# --------------------------------------------------

print("=" * 70)
print("VENUE IDENTITY PAIR AUDIT")
print("=" * 70)

print("Unique overlapping venue pairs:", len(pair_df))

print(
    "Distinct normalized canonical groups:",
    pair_df["canonical_key"].nunique()
    if not pair_df.empty else 0
)

print(
    "Distinct venue IDs involved:",
    pd.concat([
        pair_df["venue_id_a"],
        pair_df["venue_id_b"]
    ]).nunique()
    if not pair_df.empty else 0
)

print(
    "Match detail records:",
    len(detail_df)
)

print("\nPAIR DETAILS:\n")

if not pair_df.empty:
    print(
        pair_df.sort_values(
            ["canonical_key", "venue_id_a", "venue_id_b"]
        ).to_string(index=False)
    )
else:
    print("No overlapping pairs found.")

print("\nReports generated:")
print(PAIR_OUTPUT)
print(DETAIL_OUTPUT)

print("\nVENUE IDENTITY PAIR AUDIT COMPLETED")
