
from pathlib import Path
import pandas as pd
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[2]

DETAIL_FILE = ROOT / "data/processed/venue_home_team_pair_details.csv"
MATCH_FILE = ROOT / "data/processed/fact_match.csv"
VENUE_FILE = ROOT / "data/processed/dim_venue_final.csv"
TEAM_FILE = ROOT / "data/processed/dim_team.csv"

OUTPUT = ROOT / "data/processed/final_venue_identity_audit.csv"


def normalize(value):
    if pd.isna(value):
        return ""

    value = unicodedata.normalize("NFKD", str(value))
    value = value.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]", "", value.lower())


def unique_values(series):
    return sorted({
        str(x).strip()
        for x in series.dropna()
        if str(x).strip()
    })


def main():

    details = pd.read_csv(DETAIL_FILE)
    matches = pd.read_csv(MATCH_FILE)
    venues = pd.read_csv(VENUE_FILE)
    teams = pd.read_csv(TEAM_FILE)

    matches["kickoff_utc"] = pd.to_datetime(
        matches["kickoff_utc"],
        errors="coerce",
        utc=True
    )

    team_lookup = dict(
        zip(teams["team_id"], teams["team_name"])
    )

    venue_columns = [
        "venue_id",
        "city",
        "canonical_city",
        "stadium",
        "canonical_stadium",
        "mapping_status"
    ]

    venue_lookup = venues[venue_columns].drop_duplicates(
        "venue_id"
    ).set_index("venue_id")

    date_lookup = matches.set_index("match_id")["kickoff_utc"]

    results = []

    pair_columns = [
        "canonical_key",
        "pair_venue_id_a",
        "pair_venue_id_b"
    ]

    for pair_key, group in details.groupby(pair_columns):

        canonical_key, id_a, id_b = pair_key

        a = group[group["record_side"] == "A"].copy()
        b = group[group["record_side"] == "B"].copy()

        va = venue_lookup.loc[id_a]
        vb = venue_lookup.loc[id_b]

        # City comparison
        city_a = normalize(va["canonical_city"])
        city_b = normalize(vb["canonical_city"])

        if city_a and city_b:
            city_status = (
                "SAME_CITY" if city_a == city_b
                else "CITY_CONFLICT"
            )
        else:
            city_status = "MISSING_CITY"

        # Team + season + league comparison
        set_a = set(zip(
            a["season_start_year"],
            a["league_shortcut"],
            a["home_team_id"]
        ))

        set_b = set(zip(
            b["season_start_year"],
            b["league_shortcut"],
            b["home_team_id"]
        ))

        common = set_a & set_b

        common_team_ids = sorted({
            int(team_id) for _, _, team_id in common
        })

        common_team_names = [
            team_lookup.get(tid, f"UNKNOWN_{tid}")
            for tid in common_team_ids
        ]

        # Actual match chronology
        dates_a = pd.to_datetime(
            a["match_id"].map(date_lookup),
            errors="coerce",
            utc=True
        ).dropna()

        dates_b = pd.to_datetime(
            b["match_id"].map(date_lookup),
            errors="coerce",
            utc=True
        ).dropna()

        first_a = dates_a.min() if len(dates_a) else pd.NaT
        last_a = dates_a.max() if len(dates_a) else pd.NaT
        first_b = dates_b.min() if len(dates_b) else pd.NaT
        last_b = dates_b.max() if len(dates_b) else pd.NaT

        date_overlap = (
            pd.notna(first_a)
            and pd.notna(first_b)
            and first_a <= last_b
            and first_b <= last_a
        )

        # Original names
        name_a = str(va["stadium"])
        name_b = str(vb["stadium"])

        name_difference = (
            normalize(name_a) != normalize(name_b)
        )

        # Conservative classification
        if city_status == "CITY_CONFLICT":
            classification = "CITY_CONFLICT_REVIEW"

        elif city_status == "MISSING_CITY":
            classification = "MISSING_CITY_REVIEW"

        elif not common:
            classification = "INSUFFICIENT_HOME_TEAM_EVIDENCE"

        elif name_difference:
            classification = "HISTORICAL_OR_NAMING_REVIEW"

        else:
            classification = "STRONG_DUPLICATE_CANDIDATE"

        results.append({

            "canonical_key": canonical_key,

            "venue_id_a": id_a,
            "venue_id_b": id_b,

            "stadium_name_a": name_a,
            "stadium_name_b": name_b,

            "canonical_city_a": va["canonical_city"],
            "canonical_city_b": vb["canonical_city"],

            "city_status": city_status,

            "mapping_status_a": va["mapping_status"],
            "mapping_status_b": vb["mapping_status"],

            "matches_a": a["match_id"].nunique(),
            "matches_b": b["match_id"].nunique(),

            "first_match_a": first_a,
            "last_match_a": last_a,
            "first_match_b": first_b,
            "last_match_b": last_b,

            "date_range_overlap": date_overlap,

            "common_team_season_league_count": len(common),

            "common_team_names": " | ".join(common_team_names),

            "name_difference": name_difference,

            "classification": classification,

            "merge_approved": False

        })

    result = pd.DataFrame(results)

    result = result.sort_values(
        ["classification", "common_team_season_league_count"],
        ascending=[True, False]
    )

    result.to_csv(OUTPUT, index=False)
    
    # ---------------------------------------------------------
    # GROUP-LEVEL VENUE IDENTITY INVESTIGATION
    # ---------------------------------------------------------

    GROUP_OUTPUT = ROOT / "data/processed/venue_identity_group_audit.csv"

    venues["canonical_key"] = (
        venues["canonical_stadium"].apply(normalize)
    )

    valid_venues = venues[
        venues["canonical_key"] != ""
    ].copy()

    groups = []

    for canonical_key, group in valid_venues.groupby("canonical_key"):

        venue_ids = sorted(group["venue_id"].astype(int).unique())

        pair_group = result[
            result["canonical_key"] == canonical_key
        ]

        cities = unique_values(group["canonical_city"])
        original_names = unique_values(group["stadium"])
        canonical_names = unique_values(group["canonical_stadium"])
        statuses = unique_values(group["mapping_status"])

        missing_city_ids = group[
            group["canonical_city"].isna()
        ]["venue_id"].astype(int).tolist()

        classifications = (
            pair_group["classification"].value_counts().to_dict()
        )

        groups.append({

            "canonical_key": canonical_key,

            "canonical_stadium_names": " | ".join(canonical_names),

            "original_stadium_names": " | ".join(original_names),

            "venue_ids": ",".join(map(str, venue_ids)),

            "venue_id_count": len(venue_ids),

            "canonical_cities": " | ".join(cities),

            "city_count": len(cities),

            "missing_city_venue_ids": ",".join(
                map(str, missing_city_ids)
            ),

            "mapping_statuses": " | ".join(statuses),

            "total_pair_evidence": len(pair_group),

            "strong_duplicate_pairs": classifications.get(
                "STRONG_DUPLICATE_CANDIDATE", 0
            ),

            "missing_city_pairs": classifications.get(
                "MISSING_CITY_REVIEW", 0
            ),

            "historical_naming_pairs": classifications.get(
                "HISTORICAL_OR_NAMING_REVIEW", 0
            ),

            "group_status": (
                "MULTI_CITY_REVIEW" if len(cities) > 1
                else "MISSING_CITY_REVIEW" if missing_city_ids
                else "CANDIDATE_GROUP_REQUIRES_VERIFICATION"
            ),

            "merge_approved": False

        })

    group_result = pd.DataFrame(groups)

    group_result = group_result.sort_values(
        ["venue_id_count", "total_pair_evidence"],
        ascending=False
    )

    group_result.to_csv(GROUP_OUTPUT, index=False)

    print("\n" + "=" * 75)
    print("VENUE IDENTITY GROUP INVESTIGATION")
    print("=" * 75)

    print("Total candidate groups:", len(group_result))
    print(
        "Total venue IDs represented:",
        group_result["venue_id_count"].sum()
    )

    print("\nGROUP STATUS:")
    print(group_result["group_status"].value_counts().to_string())

    print("\nLARGEST 20 GROUPS:")
    print(
        group_result.head(20).to_string(index=False)
    )

    print("\nGROUP REPORT:")
    print(GROUP_OUTPUT.relative_to(ROOT))


    print("=" * 75)
    print("FINAL VENUE IDENTITY INVESTIGATION")
    print("=" * 75)

    print("\nTOTAL PAIRS:", len(result))

    print("\nCLASSIFICATION SUMMARY:")
    print(result["classification"].value_counts().to_string())

    print("\nCITY STATUS:")
    print(result["city_status"].value_counts().to_string())

    print("\nSTRONG DUPLICATE CANDIDATES:")
    print(
        result[
            result["classification"] == "STRONG_DUPLICATE_CANDIDATE"
        ][[
            "venue_id_a",
            "venue_id_b",
            "stadium_name_a",
            "canonical_city_a",
            "common_team_names",
            "common_team_season_league_count"
        ]].to_string(index=False)
    )

    print("\nALL CLASSIFICATIONS SAVED TO:")
    print(OUTPUT.relative_to(ROOT))

    print("\nIMPORTANT: NO VENUE IDS HAVE BEEN MERGED.")

    print("\nAUDIT COMPLETED")


if __name__ == "__main__":
    main()
