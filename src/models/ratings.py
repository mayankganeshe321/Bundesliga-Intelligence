"""Leakage-free Elo rating engine and training-window parameter search."""

from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
import pandas as pd


INITIAL_RATING = 1500.0
ELO_SCALE = 400.0
TRAIN_START = 2010
TRAIN_END = 2018
TEST_START = 2019
TEST_END = 2025

CANONICAL_MAP = {123: 175, 4437: 398, 1067: 66}


def canonical(team_id):
    """Map legacy OpenLigaDB club IDs to their canonical club identity."""
    return CANONICAL_MAP.get(int(team_id), int(team_id))


def expected_home_score(home_rating, away_rating, home_advantage):
    """Elo expected score for the home side including home advantage."""
    diff = home_rating + home_advantage - away_rating
    return 1.0 / (1.0 + 10.0 ** (-diff / ELO_SCALE))


def actual_home_score(home_goals, away_goals):
    """Convert a final score into 1 / 0.5 / 0 from the home perspective."""
    if home_goals > away_goals:
        return 1.0
    if home_goals < away_goals:
        return 0.0
    return 0.5


def goal_difference_multiplier(home_goals, away_goals):
    """Increase Elo sensitivity for decisive wins."""
    margin = abs(home_goals - away_goals)
    if margin <= 1:
        return 1.0
    if margin == 2:
        return 1.5
    return (11.0 + margin) / 8.0


def _season_participation(matches):
    """Return {(season, league): set(canonical team_id)}."""
    seasons = defaultdict(set)
    for row in matches.itertuples(index=False):
        seasons[(int(row.season_start_year), row.league_shortcut)].add(
            canonical(row.home_team_id)
        )
        seasons[(int(row.season_start_year), row.league_shortcut)].add(
            canonical(row.away_team_id)
        )
    return seasons


def calculate_elo_history(matches, k_factor, home_advantage):
    """Process finished matches in kickoff order and return Elo transitions.

    Matches sharing a kickoff timestamp are resolved against the same
    pre-kickoff rating state, so simultaneously played fixtures never leak
    into one another. Promoted clubs start at the incumbent Bundesliga
    average; all other debutants start at INITIAL_RATING.
    """
    finished = matches.loc[
        matches["is_finished"].astype(bool)
        & matches["home_goals_ft"].notna()
        & matches["away_goals_ft"].notna()
    ].copy()

    finished["kickoff_utc"] = pd.to_datetime(finished["kickoff_utc"], utc=True)
    finished = finished.sort_values(
        ["kickoff_utc", "match_id"], kind="mergesort"
    )

    seasons = _season_participation(matches)
    ratings = defaultdict(lambda: INITIAL_RATING)
    grouped = defaultdict(list)
    for row in finished.itertuples(index=False):
        grouped[row.kickoff_utc].append(row)

    initialized_seasons = set()
    records = []

    for kickoff in sorted(grouped):
        batch = grouped[kickoff]
        year = int(batch[0].season_start_year)

        if (year, "bl1") not in initialized_seasons and year >= 2011:
            promoted = seasons[(year - 1, "bl2")] & seasons[(year, "bl1")]
            incumbents = seasons[(year - 1, "bl1")] & seasons[(year, "bl1")]
            if promoted and incumbents:
                league_average = sum(
                    ratings[team] for team in incumbents
                ) / len(incumbents)
                for team in promoted:
                    ratings[team] = league_average
            initialized_seasons.add((year, "bl1"))
        else:
            initialized_seasons.add((year, "bl1"))

        pending = defaultdict(float)
        batch_rows = []

        for row in batch:
            home_id = canonical(row.home_team_id)
            away_id = canonical(row.away_team_id)
            if home_id == away_id:
                raise ValueError(f"Same canonical team in match {row.match_id}")

            home_before = ratings[home_id]
            away_before = ratings[away_id]
            expected = expected_home_score(
                home_before, away_before, home_advantage
            )
            actual = actual_home_score(row.home_goals_ft, row.away_goals_ft)
            multiplier = goal_difference_multiplier(
                row.home_goals_ft, row.away_goals_ft
            )
            change = k_factor * multiplier * (actual - expected)

            pending[home_id] += change
            pending[away_id] -= change

            batch_rows.append({
                "team_id": int(row.home_team_id),
                "match_id": int(row.match_id),
                "rating_before": home_before,
                "rating_after": home_before + change,
                "rating_change": change,
                "k_factor": float(k_factor),
            })
            batch_rows.append({
                "team_id": int(row.away_team_id),
                "match_id": int(row.match_id),
                "rating_before": away_before,
                "rating_after": away_before - change,
                "rating_change": -change,
                "k_factor": float(k_factor),
            })

        for team_id, change in pending.items():
            ratings[team_id] += change

        records.extend(batch_rows)

    elo = pd.DataFrame(records)
    elo["calculated_at"] = datetime.now(timezone.utc)
    return elo


def side_rating_before(elo, matches, side):
    """Return pre-kickoff ratings for the home or away side, indexed by match_id."""
    team_col = f"{side}_team_id"
    pairs = matches[["match_id", team_col]].rename(columns={team_col: "team_id"})
    merged = elo[["match_id", "team_id", "rating_before"]].merge(
        pairs, on=["match_id", "team_id"], how="inner"
    )
    if len(merged) != len(matches):
        raise ValueError(f"Missing {side} Elo ratings for the given matches")
    return merged.set_index("match_id")["rating_before"].reindex(
        matches["match_id"].to_numpy()
    ).to_numpy(dtype=float)


def fit_parameters(matches, k_grid=None, home_grid=None):
    """Fit K and home-advantage bonus on training seasons only.

    Objective minimizes MSE between Elo expected home score and actual
    home score (1/0.5/0) on 2010-2018 training seasons only.
    Test seasons (2019-2025) are never used.
    """
    train = matches.loc[
        (matches["season_start_year"] >= TRAIN_START)
        & (matches["season_start_year"] <= TRAIN_END)
    ].copy()
    train = train.loc[
        train["is_finished"].astype(bool)
        & train["home_goals_ft"].notna()
        & train["away_goals_ft"].notna()
    ]
    train["kickoff_utc"] = pd.to_datetime(train["kickoff_utc"], utc=True)
    train = train.sort_values(["kickoff_utc", "match_id"], kind="mergesort")

    actual = np.array([
        actual_home_score(h, a)
        for h, a in zip(train["home_goals_ft"], train["away_goals_ft"])
    ])

    if k_grid is None:
        k_grid = list(range(5, 45, 5))
    if home_grid is None:
        home_grid = list(range(0, 141, 20))

    best = None

    for k in k_grid:
        for bonus in home_grid:
            elo = calculate_elo_history(train, float(k), float(bonus))
            home = side_rating_before(elo, train, "home")
            away = side_rating_before(elo, train, "away")
            expected = expected_home_score(home, away, float(bonus))
            mse = float(np.mean((expected - actual) ** 2))
            if best is None or mse < best["mse"]:
                best = {
                    "k_factor": float(k),
                    "home_advantage": float(bonus),
                    "mse": mse,
                }

    # Local refinement around the coarse optimum.
    for k in np.arange(max(1, best["k_factor"] - 5), best["k_factor"] + 5.1, 1):
        for bonus in np.arange(
            max(0, best["home_advantage"] - 20),
            best["home_advantage"] + 20.1,
            5,
        ):
            elo = calculate_elo_history(train, float(k), float(bonus))
            home = side_rating_before(elo, train, "home")
            away = side_rating_before(elo, train, "away")
            expected = expected_home_score(home, away, float(bonus))
            mse = float(np.mean((expected - actual) ** 2))
            if mse < best["mse"]:
                best = {
                    "k_factor": float(k),
                    "home_advantage": float(bonus),
                    "mse": mse,
                }

    return best
