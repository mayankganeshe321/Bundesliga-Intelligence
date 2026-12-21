
from pathlib import Path
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

PAIR_FILE = ROOT / "data/processed/venue_identity_pair_audit.csv"
DETAIL_FILE = ROOT / "data/processed/venue_identity_match_details.csv"

OUTPUT_SUMMARY = ROOT / "data/processed/venue_home_team_consistency_audit.csv"
OUTPUT_DETAILS = ROOT / "data/processed/venue_home_team_pair_details.csv"


def parse_seasons(value):
    if pd.isna(value):
        return []

    return [
        int(item.strip())
        for item in str(value).split(",")
        if item.strip().isdigit()
    ]


def main():

    pairs = pd.read_csv(PAIR_FILE)
    matches = pd.read_csv(DETAIL_FILE)

    required_pair_columns = [
        "canonical_key",
        "venue_id_a",
        "venue_id_b",
        "overlapping_seasons",
        "canonical_stadium_a",
        "canonical_stadium_b",
        "status_a",
        "status_b",
    ]

    required_match_columns = [
        "canonical_key",
        "venue_id",
        "season_start_year",
        "league_shortcut",
        "home_team_id",
        "away_team_id",
        "match_id",
    ]

    for column in required_pair_columns:
        if column not in pairs.columns:
            raise ValueError(f"Missing pair column: {column}")

    for column in required_match_columns:
        if column not in matches.columns:
            raise ValueError(f"Missing match column: {column}")

    matches["season_start_year"] = pd.to_numeric(
        matches["season_start_year"], errors="coerce"
    )

    matches["home_team_id"] = pd.to_numeric(
        matches["home_team_id"], errors="coerce"
    )

    matches["away_team_id"] = pd.to_numeric(
        matches["away_team_id"], errors="coerce"
    )

    summary_rows = []
    detail_rows = []

    for _, pair in pairs.iterrows():

        key = pair["canonical_key"]
        venue_a = int(pair["venue_id_a"])
        venue_b = int(pair["venue_id_b"])

        seasons = parse_seasons(pair["overlapping_seasons"])

        group = matches[
            (matches["canonical_key"] == key)
            & (matches["season_start_year"].isin(seasons))
        ]

        data_a = group[group["venue_id"] == venue_a].copy()
        data_b = group[group["venue_id"] == venue_b].copy()

        # Compare home-team identity within each overlapping season.
        team_season_a = set(
            zip(
                data_a["season_start_year"].dropna().astype(int),
                data_a["home_team_id"].dropna().astype(int),
            )
        )

        team_season_b = set(
            zip(
                data_b["season_start_year"].dropna().astype(int),
                data_b["home_team_id"].dropna().astype(int),
            )
        )

        common_team_seasons = team_season_a.intersection(
            team_season_b
        )

        common_teams = sorted({
            team_id for _, team_id in common_team_seasons
        })

        leagues_a = set(data_a["league_shortcut"].dropna())
        leagues_b = set(data_b["league_shortcut"].dropna())

        common_leagues = sorted(leagues_a.intersection(leagues_b))

        same_home_team = len(common_team_seasons) > 0

        if same_home_team:
            evidence = "SAME_HOME_TEAM_IN_OVERLAPPING_SEASON"
        else:
            evidence = "NO_SHARED_HOME_TEAM_EVIDENCE"

        summary_rows.append({

            "canonical_key": key,

            "venue_id_a": venue_a,
            "venue_id_b": venue_b,

            "stadium_a": pair["canonical_stadium_a"],
            "stadium_b": pair["canonical_stadium_b"],

            "status_a": pair["status_a"],
            "status_b": pair["status_b"],

            "overlapping_seasons": pair["overlapping_seasons"],

            "matches_a": len(data_a),
            "matches_b": len(data_b),

            "home_teams_a": ",".join(
                map(str, sorted(
                    data_a["home_team_id"].dropna().astype(int).unique()
                ))
            ),

            "home_teams_b": ",".join(
                map(str, sorted(
                    data_b["home_team_id"].dropna().astype(int).unique()
                ))
            ),

            "common_home_teams": ",".join(map(str, common_teams)),

            "common_team_season_count": len(common_team_seasons),

            "common_leagues": ",".join(common_leagues),

            "same_home_team_evidence": same_home_team,

            "evidence_classification": evidence,
        })

        # Preserve pair identity in the detailed output.
        for side, venue_id, data in [
            ("A", venue_a, data_a),
            ("B", venue_b, data_b),
        ]:

            for _, match in data.iterrows():

                detail_rows.append({

                    "canonical_key": key,

                    "pair_venue_id_a": venue_a,
                    "pair_venue_id_b": venue_b,

                    "record_side": side,
                    "venue_id": venue_id,

                    "match_id": match["match_id"],
                    "season_start_year": match["season_start_year"],
                    "league_shortcut": match["league_shortcut"],

                    "home_team_id": match["home_team_id"],
                    "away_team_id": match["away_team_id"],

                })

    summary = pd.DataFrame(summary_rows)
    details = pd.DataFrame(detail_rows)

    summary.to_csv(OUTPUT_SUMMARY, index=False)
    details.to_csv(OUTPUT_DETAILS, index=False)

    print("=" * 70)
    print("VENUE HOME-TEAM CONSISTENCY AUDIT")
    print("=" * 70)

    print(f"Total overlapping pairs: {len(summary)}")

    print(
        "Pairs with shared home-team evidence:",
        summary["same_home_team_evidence"].sum()
    )

    print(
        "Pairs without shared home-team evidence:",
        (~summary["same_home_team_evidence"]).sum()
    )

    print("\nEVIDENCE CLASSIFICATION:")
    print(summary["evidence_classification"].value_counts().to_string())

    print("\nSTRONGER CANDIDATE PAIRS:")
    print(
        summary[
            summary["same_home_team_evidence"]
        ].sort_values(
            ["common_team_season_count", "matches_a"],
            ascending=False
        ).head(30).to_string(index=False)
    )

    print("\nREPORTS GENERATED:")
    print(OUTPUT_SUMMARY.relative_to(ROOT))
    print(OUTPUT_DETAILS.relative_to(ROOT))

    print("\nAUDIT COMPLETED")


if __name__ == "__main__":
    main()
