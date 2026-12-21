
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

DETAIL_FILE = ROOT / "data/processed/venue_home_team_pair_details.csv"
TEAM_FILE = ROOT / "data/processed/dim_team.csv"

OUTPUT_FILE = ROOT / "data/processed/venue_team_league_consistency_audit.csv"


def main():

    details = pd.read_csv(DETAIL_FILE)
    teams = pd.read_csv(TEAM_FILE)

    details["season_start_year"] = pd.to_numeric(
        details["season_start_year"], errors="coerce"
    )

    details["home_team_id"] = pd.to_numeric(
        details["home_team_id"], errors="coerce"
    )

    details = details.dropna(
        subset=["season_start_year", "home_team_id", "league_shortcut"]
    )

    details["season_start_year"] = details["season_start_year"].astype(int)
    details["home_team_id"] = details["home_team_id"].astype(int)

    team_lookup = dict(
        zip(teams["team_id"], teams["team_name"])
    )

    results = []

    pair_columns = [
        "canonical_key",
        "pair_venue_id_a",
        "pair_venue_id_b",
    ]

    for pair_key, group in details.groupby(pair_columns):

        canonical_key, venue_a, venue_b = pair_key

        data_a = group[group["record_side"] == "A"]
        data_b = group[group["record_side"] == "B"]

        # Strict identity: season + league + home team.
        triples_a = set(
            zip(
                data_a["season_start_year"],
                data_a["league_shortcut"],
                data_a["home_team_id"],
            )
        )

        triples_b = set(
            zip(
                data_b["season_start_year"],
                data_b["league_shortcut"],
                data_b["home_team_id"],
            )
        )

        common = sorted(triples_a.intersection(triples_b))

        common_teams = sorted({
            team_id for _, _, team_id in common
        })

        common_team_names = [
            team_lookup.get(team_id, f"UNKNOWN_{team_id}")
            for team_id in common_teams
        ]

        common_seasons = sorted({
            season for season, _, _ in common
        })

        common_leagues = sorted({
            league for _, league, _ in common
        })

        results.append({

            "canonical_key": canonical_key,

            "venue_id_a": venue_a,
            "venue_id_b": venue_b,

            "matches_a": data_a["match_id"].nunique(),
            "matches_b": data_b["match_id"].nunique(),

            "common_team_season_league_count": len(common),

            "common_team_ids": ",".join(map(str, common_teams)),
            "common_team_names": " | ".join(common_team_names),

            "common_seasons": ",".join(map(str, common_seasons)),
            "common_leagues": ",".join(common_leagues),

            "same_team_same_season_same_league": len(common) > 0,

        })

    result = pd.DataFrame(results)

    result = result.sort_values(
        "common_team_season_league_count",
        ascending=False
    )

    result.to_csv(OUTPUT_FILE, index=False)

    print("=" * 70)
    print("VENUE TEAM + LEAGUE CONSISTENCY AUDIT")
    print("=" * 70)

    print("Total pairs:", len(result))

    print(
        "Pairs with strict shared evidence:",
        result["same_team_same_season_same_league"].sum()
    )

    print(
        "Pairs without strict shared evidence:",
        (~result["same_team_same_season_same_league"]).sum()
    )

    print("\nTOP 30 PAIRS:")

    print(result.head(30).to_string(index=False))

    print("\nREPORT GENERATED:")
    print(OUTPUT_FILE.relative_to(ROOT))

    print("\nAUDIT COMPLETED")


if __name__ == "__main__":
    main()
