"""Build canonical, PDF-compliant warehouse tables from cached raw/processed data."""

import json
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
STANDINGS_DIR = PROJECT_ROOT / "data" / "raw" / "standings"

LEAGUES = pd.DataFrame([
    {"league_shortcut": "bl1", "league_name": "Bundesliga", "tier": 1},
    {"league_shortcut": "bl2", "league_name": "2. Bundesliga", "tier": 2},
])


def _as_nullable_int(series):
    return pd.to_numeric(series, errors="coerce").astype("Int64")


def _to_records(df):
    return df.astype(object).where(pd.notna(df), None).to_dict("records")


def build_dim_team(teams):
    out = pd.DataFrame({
        "team_id": _as_nullable_int(teams["team_id"]).astype(int),
        "team_name": teams["team_name"].fillna("Unknown").astype(str).str.slice(0, 100),
        "short_name": teams["short_name"].fillna(teams["team_name"]).astype(str).str.slice(0, 50),
        "icon_url": teams["icon_url"].astype(str).str.slice(0, 300),
    })
    out.loc[teams["icon_url"].isna(), "icon_url"] = None
    return out.drop_duplicates("team_id")


def build_dim_venue(venues):
    city = venues["canonical_city"].fillna(venues["city_standardized"]).fillna(venues["city"])
    stadium = venues["canonical_stadium"].fillna(venues["stadium"])
    out = venues[[
        "venue_id", "city_key", "stadium_key", "canonical_stadium",
        "city_cleaned", "city_standardized", "city_standardization_status",
        "canonical_city", "city_resolution_status", "mapping_status",
        "canonical_name_match",
    ]].copy()
    out.insert(1, "city", city.astype(str).str.slice(0, 100))
    out.insert(2, "stadium", stadium.astype(str).str.slice(0, 150))
    out.loc[city.isna(), "city"] = None
    out.loc[stadium.isna(), "stadium"] = None
    for col in ["city_key", "stadium_key", "canonical_stadium", "city_cleaned",
                "city_standardized", "city_standardization_status",
                "canonical_city", "city_resolution_status", "mapping_status"]:
        out[col] = out[col].astype(str).str.slice(0, 150)
        out.loc[venues[col].isna(), col] = None
    return out.drop_duplicates("venue_id")


def build_fact_match(matches):
    out = matches.copy()
    for col in ["match_id", "season_start_year", "matchday", "home_team_id",
                "away_team_id", "home_goals_ht", "away_goals_ht",
                "home_goals_ft", "away_goals_ft", "attendance", "venue_id"]:
        out[col] = _as_nullable_int(out[col])
    for col in ["kickoff_utc", "last_update_utc"]:
        out[col] = pd.to_datetime(out[col], utc=True, errors="coerce")
    out["is_finished"] = out["is_finished"].astype(str).str.lower().isin(["true", "1"])
    return out


def build_fact_goal(goals):
    """Map API-oriented goal CSV to canonical fact_goal columns.

    One volunteer-entered placeholder goal (goal_id 4140) has null score
    fields; it is retained with neutral 0-0 score rather than dropped.
    """
    out = pd.DataFrame({
        "goal_id": _as_nullable_int(goals["goal_id"]).astype(int),
        "match_id": _as_nullable_int(goals["match_id"]).astype(int),
        "minute": _as_nullable_int(goals["match_minute"]),
        "scorer_id": _as_nullable_int(goals["goal_getter_id"]),
        "scorer_name": goals["goal_getter_name"].astype(str).str.slice(0, 100),
        "score_home_after": _as_nullable_int(goals["score_team1"]).fillna(0).astype(int),
        "score_away_after": _as_nullable_int(goals["score_team2"]).fillna(0).astype(int),
        "is_penalty": goals["is_penalty"].astype(str).str.lower().isin(["true", "1"]),
        "is_own_goal": goals["is_own_goal"].astype(str).str.lower().isin(["true", "1"]),
        "is_overtime": goals["is_overtime"].astype(str).str.lower().isin(["true", "1"]),
        "league_shortcut": goals["league_shortcut"].astype(str),
        "season_start_year": _as_nullable_int(goals["season_start_year"]).astype(int),
        "home_team_id": _as_nullable_int(goals["home_team_id"]),
        "away_team_id": _as_nullable_int(goals["away_team_id"]),
        "scoring_team_id": _as_nullable_int(goals["scoring_team_id"]),
        "comment": goals["comment"],
    })
    out.loc[goals["goal_getter_name"].isna(), "scorer_name"] = None
    return out.drop_duplicates("goal_id")


def compute_points(frame):
    return (
        3 * (frame["home_goals_ft"] > frame["away_goals_ft"]).astype(int)
        + (frame["home_goals_ft"] == frame["away_goals_ft"]).astype(int)
    )


def build_table_validation(matches, standings_dir=STANDINGS_DIR):
    """Compare the API official table with points rebuilt from fact_match."""
    finished = matches.loc[
        matches["is_finished"]
        & matches["home_goals_ft"].notna()
        & matches["away_goals_ft"].notna()
    ].copy()
    finished["home_points"] = compute_points(finished)
    finished["away_points"] = 3 - finished["home_points"] - (
        finished["home_goals_ft"] == finished["away_goals_ft"]
    ).astype(int)
    finished["home_gd"] = finished["home_goals_ft"] - finished["away_goals_ft"]
    finished["away_gd"] = -finished["home_gd"]

    home = finished[[
        "league_shortcut", "season_start_year", "home_team_id",
        "home_points", "home_goals_ft", "home_gd",
    ]].rename(columns={
        "home_team_id": "team_id", "home_points": "points",
        "home_goals_ft": "gf", "home_gd": "gd",
    })
    away = finished[[
        "league_shortcut", "season_start_year", "away_team_id",
        "away_points", "away_goals_ft", "away_gd",
    ]].rename(columns={
        "away_team_id": "team_id", "away_points": "points",
        "away_goals_ft": "gf", "away_gd": "gd",
    })
    computed = pd.concat([home, away], ignore_index=True).groupby(
        ["league_shortcut", "season_start_year", "team_id"], as_index=False
    ).agg(points=("points", "sum"), gf=("gf", "sum"), gd=("gd", "sum"))
    computed["computed_position"] = (
        computed.sort_values(
            ["points", "gd", "gf", "team_id"], ascending=[False, False, False, True]
        )
        .groupby(["league_shortcut", "season_start_year"])
        .cumcount() + 1
    )

    rows = []
    standings_dir = Path(standings_dir)
    for path in sorted(standings_dir.glob("*_standings.json")):
        official = json.loads(path.read_text(encoding="utf-8"))
        table_unavailable = all(int(entry.get("matches", 1)) == 0 for entry in official)
        for entry in official:
            rows.append({
                "league_shortcut": path.name.split("_")[0],
                "season_start_year": int(path.name.split("_")[1]),
                "team_id": int(entry["teamId"]),
                "official_points": None if table_unavailable else int(entry["points"]),
            })
    official_df = pd.DataFrame(rows)
    if official_df.empty:
        raise FileNotFoundError(f"No official standings found in {standings_dir}")

    merged = official_df.merge(computed, on=[
        "league_shortcut", "season_start_year", "team_id"
    ], how="left")
    merged["computed_points"] = merged["points"].fillna(0).astype(int)
    merged["points_diff"] = (
        merged["computed_points"] - merged["official_points"]
    ).astype("Int64")
    merged["official_position"] = np.nan
    return merged[[
        "league_shortcut", "season_start_year", "team_id",
        "official_points", "computed_points", "points_diff",
        "official_position", "computed_position",
    ]]


def prepare_warehouse(data_dir=PROCESSED_DIR, standings_dir=STANDINGS_DIR):
    """Build all canonical tables in memory from cached files."""
    data_dir = Path(data_dir)
    raw_teams = pd.read_csv(data_dir / "dim_team.csv", low_memory=False)
    raw_venues = pd.read_csv(data_dir / "dim_venue_final.csv", low_memory=False)
    raw_matches = pd.read_csv(data_dir / "fact_match.csv", low_memory=False)
    raw_goals = pd.read_csv(data_dir / "fact_goal.csv", low_memory=False)

    matches = build_fact_match(raw_matches)
    validation = build_table_validation(matches, standings_dir)
    validation.to_csv(data_dir / "table_validation.csv", index=False)

    return {
        "dim_league": LEAGUES,
        "dim_team": build_dim_team(raw_teams),
        "dim_venue": build_dim_venue(raw_venues),
        "fact_match": matches,
        "fact_goal": build_fact_goal(raw_goals),
        "table_validation": validation,
    }
