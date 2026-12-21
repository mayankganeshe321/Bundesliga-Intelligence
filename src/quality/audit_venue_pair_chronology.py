
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

DETAIL_FILE = ROOT / "data/processed/venue_home_team_pair_details.csv"
MATCH_FILE = ROOT / "data/processed/fact_match.csv"
VENUE_FILE = ROOT / "data/processed/dim_venue_final.csv"

SUMMARY_OUT = ROOT / "data/processed/venue_pair_chronology_audit.csv"
DETAIL_OUT = ROOT / "data/processed/venue_pair_chronology_details.csv"


def clean_values(series):
    values = series.dropna().astype(str).str.strip()
    return sorted(set(v for v in values if v and v.lower() != "nan"))


def main():

    details = pd.read_csv(DETAIL_FILE)
    matches = pd.read_csv(MATCH_FILE)
    venues = pd.read_csv(VENUE_FILE)

    # Attach actual kickoff dates to pair-specific match records.
    match_dates = matches[["match_id", "kickoff_utc"]].drop_duplicates(
        subset=["match_id"]
    )

    details = details.merge(
        match_dates,
        on="match_id",
        how="left",
        validate="many_to_one"
    )

    details["kickoff_utc"] = pd.to_datetime(
        details["kickoff_utc"],
        errors="coerce",
        utc=True
    )

    # Attach venue metadata.
    venue_columns = [
        "venue_id",
        "city",
        "canonical_city",
        "stadium",
        "canonical_stadium",
        "mapping_status"
    ]

    available_columns = [
        col for col in venue_columns if col in venues.columns
    ]

    venue_lookup = venues[available_columns].drop_duplicates(
        subset=["venue_id"]
    )

    details = details.merge(
        venue_lookup,
        on="venue_id",
        how="left",
        validate="many_to_one"
    )

    summaries = []

    pair_columns = [
        "canonical_key",
        "pair_venue_id_a",
        "pair_venue_id_b"
    ]

    for pair_key, group in details.groupby(pair_columns):

        canonical_key, venue_a, venue_b = pair_key

        a = group[group["record_side"] == "A"].copy()
        b = group[group["record_side"] == "B"].copy()

        dates_a = a["kickoff_utc"].dropna()
        dates_b = b["kickoff_utc"].dropna()

        min_a = dates_a.min() if len(dates_a) else pd.NaT
        max_a = dates_a.max() if len(dates_a) else pd.NaT
        min_b = dates_b.min() if len(dates_b) else pd.NaT
        max_b = dates_b.max() if len(dates_b) else pd.NaT

        date_ranges_overlap = (
            pd.notna(min_a)
            and pd.notna(max_a)
            and pd.notna(min_b)
            and pd.notna(max_b)
            and min_a <= max_b
            and min_b <= max_a
        )

        cities_a = clean_values(a["canonical_city"])
        cities_b = clean_values(b["canonical_city"])

        stadiums_a = clean_values(a["stadium"])
        stadiums_b = clean_values(b["stadium"])

        canonical_a = clean_values(a["canonical_stadium"])
        canonical_b = clean_values(b["canonical_stadium"])

        common_city = sorted(set(cities_a) & set(cities_b))
        common_stadium = sorted(set(canonical_a) & set(canonical_b))

        common_team_season_league = set(
            zip(
                a["season_start_year"],
                a["league_shortcut"],
                a["home_team_id"]
            )
        ) & set(
            zip(
                b["season_start_year"],
                b["league_shortcut"],
                b["home_team_id"]
            )
        )

        summaries.append({

            "canonical_key": canonical_key,

            "venue_id_a": venue_a,
            "venue_id_b": venue_b,

            "matches_a": a["match_id"].nunique(),
            "matches_b": b["match_id"].nunique(),

            "first_match_a": min_a,
            "last_match_a": max_a,

            "first_match_b": min_b,
            "last_match_b": max_b,

            "date_ranges_overlap": date_ranges_overlap,

            "cities_a": " | ".join(cities_a),
            "cities_b": " | ".join(cities_b),

            "common_cities": " | ".join(common_city),

            "city_consistency": (
                "SAME_CITY"
                if common_city
                else "NO_COMMON_CITY_OR_MISSING_DATA"
            ),

            "source_stadium_names_a": " | ".join(stadiums_a),
            "source_stadium_names_b": " | ".join(stadiums_b),

            "canonical_stadiums_a": " | ".join(canonical_a),
            "canonical_stadiums_b": " | ".join(canonical_b),

            "common_canonical_stadium": " | ".join(common_stadium),

            "common_team_season_league_count": len(
                common_team_season_league
            ),

            "mapping_status_a": " | ".join(
                clean_values(a["mapping_status"])
            ),

            "mapping_status_b": " | ".join(
                clean_values(b["mapping_status"])
            ),

        })

    summary = pd.DataFrame(summaries)

    summary = summary.sort_values(
        ["city_consistency", "common_team_season_league_count"],
        ascending=[True, False]
    )

    # Keep all individual match records, now with dates and venue metadata.
    detailed = details.sort_values(
        ["canonical_key", "pair_venue_id_a",
         "pair_venue_id_b", "kickoff_utc"]
    )

    summary.to_csv(SUMMARY_OUT, index=False)
    detailed.to_csv(DETAIL_OUT, index=False)

    print("=" * 75)
    print("VENUE PAIR CHRONOLOGY AND GEOGRAPHICAL AUDIT")
    print("=" * 75)

    print("Total venue pairs:", len(summary))
    print("Total pair-specific records:", len(detailed))

    print("\nDATE RANGE OVERLAP:")
    print(summary["date_ranges_overlap"].value_counts(dropna=False))

    print("\nCITY CONSISTENCY:")
    print(summary["city_consistency"].value_counts(dropna=False))

    print("\nPAIRS WITH COMMON CITY:")
    print((summary["city_consistency"] == "SAME_CITY").sum())

    print("\nPAIRS WITHOUT COMMON CITY:")
    print((summary["city_consistency"] != "SAME_CITY").sum())

    print("\nTOP 30 PAIRS:")
    print(summary.head(30).to_string(index=False))

    print("\nFILES GENERATED:")
    print(SUMMARY_OUT.relative_to(ROOT))
    print(DETAIL_OUT.relative_to(ROOT))

    print("\nAUDIT COMPLETED")


if __name__ == "__main__":
    main()
