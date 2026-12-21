import json
import re
import unicodedata
import pandas as pd
from pathlib import Path

RAW_DIR = Path("data/raw")
OUT_DIR = Path("data/processed")

OUT_DIR.mkdir(parents=True, exist_ok=True)

records = []

def normalize_name(value):
    if not value:
        return None

    value = unicodedata.normalize("NFKD", str(value))
    value = value.encode("ascii", "ignore").decode("ascii")
    value = value.lower().strip()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()

# --------------------------------------------------
# EXTRACT HISTORICAL TEAM IDENTITY FROM RAW FILES
# --------------------------------------------------

for file in sorted(RAW_DIR.glob("*.json")):

    with open(file, encoding="utf-8") as f:
        matches = json.load(f)

    for match in matches:
        season = match.get("leagueSeason")
        league = match.get("leagueShortcut")

        for side in ("team1", "team2"):
            team = match.get(side) or {}

            team_id = team.get("teamId")
            team_name = team.get("teamName")
            short_name = team.get("shortName")
            team_icon = team.get("teamIconUrl")

            if team_id is None:
                continue

            records.append({
                "team_id": str(team_id),
                "team_name": team_name,
                "short_name": short_name,
                "normalized_name": normalize_name(team_name),
                "normalized_short_name": normalize_name(short_name),
                "league_shortcut": league,
                "season_start_year": season,
                "source_file": file.name
            })

history = pd.DataFrame(records)

# Remove repeated appearances of the same team in the same season.
history = history.drop_duplicates(
    subset=[
        "team_id",
        "team_name",
        "short_name",
        "league_shortcut",
        "season_start_year"
    ]
)

# --------------------------------------------------
# 1. TEAM ID WITH MULTIPLE HISTORICAL NAMES
# --------------------------------------------------

id_name_summary = (
    history.groupby("team_id")
    .agg(
        distinct_names=(
            "normalized_name",
            lambda x: x.dropna().nunique()
        ),
        distinct_short_names=(
            "normalized_short_name",
            lambda x: x.dropna().nunique()
        ),
        observed_names=(
            "team_name",
            lambda x: " | ".join(sorted(set(x.dropna())))
        ),
        observed_short_names=(
            "short_name",
            lambda x: " | ".join(sorted(set(x.dropna())))
        ),
        leagues=(
            "league_shortcut",
            lambda x: " | ".join(sorted(set(x.dropna())))
        ),
        seasons=(
            "season_start_year",
            lambda x: " | ".join(
                sorted(set(str(v) for v in x.dropna()))
            )
        ),
        appearances=("team_id", "count")
    )
    .reset_index()
)

id_name_summary["identity_status"] = id_name_summary.apply(
    lambda r:
        "MULTIPLE_HISTORICAL_NAMES"
        if r["distinct_names"] > 1
        else (
            "MULTIPLE_SHORT_NAMES"
            if r["distinct_short_names"] > 1
            else "CONSISTENT"
        ),
    axis=1
)

id_name_summary.to_csv(
    OUT_DIR / "team_id_historical_name_audit.csv",
    index=False
)

# --------------------------------------------------
# 2. SAME NORMALIZED NAME WITH MULTIPLE TEAM IDS
# --------------------------------------------------

name_id_summary = (
    history.dropna(subset=["normalized_name"])
    .groupby("normalized_name")
    .agg(
        distinct_team_ids=("team_id", "nunique"),
        team_ids=(
            "team_id",
            lambda x: " | ".join(sorted(set(x)))
        ),
        observed_names=(
            "team_name",
            lambda x: " | ".join(sorted(set(x.dropna())))
        ),
        leagues=(
            "league_shortcut",
            lambda x: " | ".join(sorted(set(x.dropna())))
        ),
        seasons=(
            "season_start_year",
            lambda x: " | ".join(
                sorted(set(str(v) for v in x.dropna()))
            )
        )
    )
    .reset_index()
)

name_id_summary["identity_status"] = name_id_summary[
    "distinct_team_ids"
].apply(
    lambda x: "NAME_USED_BY_MULTIPLE_IDS" if x > 1 else "CONSISTENT"
)

name_id_summary.to_csv(
    OUT_DIR / "team_name_multiple_ids_audit.csv",
    index=False
)

# --------------------------------------------------
# 3. TEAM PARTICIPATION BY SEASON AND LEAGUE
# --------------------------------------------------

season_presence = (
    history.groupby(
        ["team_id", "team_name", "league_shortcut", "season_start_year"],
        dropna=False
    )
    .agg(
        observed_short_names=(
            "short_name",
            lambda x: " | ".join(sorted(set(x.dropna())))
        ),
        match_appearances=("team_id", "count")
    )
    .reset_index()
)

season_presence.to_csv(
    OUT_DIR / "team_season_participation_audit.csv",
    index=False
)

# --------------------------------------------------
# 4. COMPARE HISTORICAL NAMES WITH DIM_TEAM
# --------------------------------------------------

dim_team = pd.read_csv(OUT_DIR / "dim_team.csv")

canonical = dim_team.copy()
canonical["team_id"] = canonical["team_id"].astype(str)
canonical["canonical_normalized_name"] = canonical[
    "team_name"
].apply(normalize_name)

canonical_lookup = canonical.set_index("team_id").to_dict("index")

comparison = []

for team_id, group in history.groupby("team_id"):

    canonical_row = canonical_lookup.get(team_id, {})

    canonical_name = canonical_row.get("team_name")
    canonical_norm = normalize_name(canonical_name)

    historical_names = sorted(
        set(group["normalized_name"].dropna())
    )

    comparison.append({
        "team_id": team_id,
        "canonical_name": canonical_name,
        "historical_names": " | ".join(
            sorted(set(group["team_name"].dropna()))
        ),
        "canonical_name_seen_in_history": (
            canonical_norm in historical_names
            if canonical_norm else False
        ),
        "historical_name_variant_count": len(historical_names),
        "canonical_name_status": (
            "CANONICAL_NAME_NOT_SEEN_IN_RAW_HISTORY"
            if canonical_norm and canonical_norm not in historical_names
            else "CANONICAL_NAME_PRESENT"
        )
    })

comparison_df = pd.DataFrame(comparison)

comparison_df.to_csv(
    OUT_DIR / "team_canonical_name_comparison.csv",
    index=False
)

# --------------------------------------------------
# 5. SUMMARY
# --------------------------------------------------

print("=" * 75)
print("HISTORICAL TEAM IDENTITY AUDIT")
print("=" * 75)

print("\nRAW TEAM OBSERVATIONS:", len(records))
print("UNIQUE TEAM IDS:", history["team_id"].nunique())

print("\nTEAM IDS WITH MULTIPLE HISTORICAL NAMES:")
print(
    (id_name_summary["distinct_names"] > 1).sum()
)

print("TEAM IDS WITH MULTIPLE SHORT NAMES:")
print(
    (id_name_summary["distinct_short_names"] > 1).sum()
)

print("\nNORMALIZED NAMES USED BY MULTIPLE TEAM IDS:")
print(
    (name_id_summary["distinct_team_ids"] > 1).sum()
)

print("\nCANONICAL NAMES NOT FOUND IN RAW HISTORY:")
print(
    (
        comparison_df["canonical_name_status"]
        == "CANONICAL_NAME_NOT_SEEN_IN_RAW_HISTORY"
    ).sum()
)

print("\nIDENTITY STATUS BREAKDOWN:")
print(id_name_summary["identity_status"].value_counts().to_string())

print("\nOUTPUT FILES:")
print("1. team_id_historical_name_audit.csv")
print("2. team_name_multiple_ids_audit.csv")
print("3. team_season_participation_audit.csv")
print("4. team_canonical_name_comparison.csv")

print("\nSOURCE FILES MODIFIED: NO")
print("AUTOMATIC TEAM MERGES: NONE")
print("=" * 75)
