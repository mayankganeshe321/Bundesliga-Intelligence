"""Vectorised 10,000-run Monte Carlo season simulation with Poisson goals."""

from datetime import datetime, timezone

import numpy as np
import pandas as pd

from src.models.ratings import ELO_SCALE


N_SIMS = 10_000
RANDOM_SEED = 42


def _cutoff_state(matches, elo, league, season, as_of_matchday):
    """Return (team_ids, starting points/gf/ga, cutoff ratings, remaining fixtures)."""
    season_matches = matches.loc[
        (matches["league_shortcut"] == league)
        & (matches["season_start_year"] == season)
    ].copy()
    season_matches["kickoff_utc"] = pd.to_datetime(
        season_matches["kickoff_utc"], utc=True
    )
    season_matches = season_matches.sort_values(
        ["matchday", "kickoff_utc", "match_id"], kind="mergesort"
    )

    team_ids = np.array(sorted(set(
        season_matches["home_team_id"].tolist()
        + season_matches["away_team_id"].tolist()
    )), dtype=int)
    if len(team_ids) != 18:
        raise ValueError(
            f"Expected 18 teams in {league} {season}, found {len(team_ids)}"
        )
    index = {int(team_id): i for i, team_id in enumerate(team_ids)}

    played = season_matches.loc[
        (season_matches["matchday"] <= as_of_matchday)
        & season_matches["is_finished"].astype(bool)
        & season_matches["home_goals_ft"].notna()
        & season_matches["away_goals_ft"].notna()
    ]
    remaining = season_matches.loc[season_matches["matchday"] > as_of_matchday]

    points = np.zeros(len(team_ids), dtype=float)
    gf = np.zeros(len(team_ids), dtype=float)
    ga = np.zeros(len(team_ids), dtype=float)

    home_idx = played["home_team_id"].map(index).to_numpy(dtype=int)
    away_idx = played["away_team_id"].map(index).to_numpy(dtype=int)
    hg = played["home_goals_ft"].to_numpy(dtype=float)
    ag = played["away_goals_ft"].to_numpy(dtype=float)
    np.add.at(points, home_idx, np.where(hg > ag, 3.0, np.where(hg == ag, 1.0, 0.0)))
    np.add.at(points, away_idx, np.where(ag > hg, 3.0, np.where(hg == ag, 1.0, 0.0)))
    np.add.at(gf, home_idx, hg)
    np.add.at(ga, home_idx, ag)
    np.add.at(gf, away_idx, ag)
    np.add.at(ga, away_idx, hg)

    ratings = np.full(len(team_ids), 1500.0, dtype=float)
    if not played.empty:
        cutoff_time = played["kickoff_utc"].max()
    else:
        cutoff_time = pd.Timestamp(
            f"{season}-08-01", tz="UTC"
        )

    elo_with_time = elo.merge(
        matches[["match_id", "kickoff_utc"]], on="match_id"
    )
    elo_with_time["kickoff_utc"] = pd.to_datetime(
        elo_with_time["kickoff_utc"], utc=True
    )
    eligible = elo_with_time.loc[
        (elo_with_time["kickoff_utc"] <= cutoff_time)
        & elo_with_time["team_id"].isin(index)
    ].sort_values(["kickoff_utc", "match_id"], kind="mergesort")
    if not eligible.empty:
        latest = eligible.groupby("team_id").tail(1)
        for row in latest.itertuples(index=False):
            ratings[index[int(row.team_id)]] = float(row.rating_after)

    return team_ids, points, gf, ga, ratings, remaining


def _vectorised_ranks(points, goal_diff, goals_for):
    """Compute competition ranks (points, GD, GF) without a Python sim loop."""
    n_teams = points.shape[1]
    p_i = points[:, :, None]
    p_j = points[:, None, :]
    gd_i = goal_diff[:, :, None]
    gd_j = goal_diff[:, None, :]
    gf_i = goals_for[:, :, None]
    gf_j = goals_for[:, None, :]
    tie_breaker = np.arange(n_teams)[None, :] < np.arange(n_teams)[:, None]

    better = (
        (p_j > p_i)
        | ((p_j == p_i) & (gd_j > gd_i))
        | ((p_j == p_i) & (gd_j == gd_i) & (gf_j > gf_i))
        | ((p_j == p_i) & (gd_j == gd_i) & (gf_j == gf_i) & tie_breaker)
    )
    return 1 + better.sum(axis=2)


def simulate_season(matches, elo, poisson_params, league, season,
                    as_of_matchday, home_advantage, n_sims=N_SIMS,
                    seed=RANDOM_SEED):
    """Simulate all remaining fixtures n_sims times; return one row per club."""
    team_ids, points0, gf0, ga0, ratings, remaining = _cutoff_state(
        matches, elo, league, season, as_of_matchday
    )
    index = {int(team_id): i for i, team_id in enumerate(team_ids)}
    n_fixtures = len(remaining)

    home_idx = remaining["home_team_id"].map(index).to_numpy(dtype=int)
    away_idx = remaining["away_team_id"].map(index).to_numpy(dtype=int)

    diff = (
        ratings[home_idx] + home_advantage - ratings[away_idx]
    ) / ELO_SCALE
    lam_home = np.exp(np.clip(
        poisson_params["home_intercept"] + poisson_params["home_elo_coef"] * diff,
        -10, 10
    ))
    lam_away = np.exp(np.clip(
        poisson_params["away_intercept"] + poisson_params["away_elo_coef"] * diff,
        -10, 10
    ))

    rng = np.random.default_rng(seed + as_of_matchday)
    if n_fixtures:
        hg = rng.poisson(lam_home[None, :], size=(n_sims, n_fixtures))
        ag = rng.poisson(lam_away[None, :], size=(n_sims, n_fixtures))
    else:
        hg = np.zeros((n_sims, 0), dtype=int)
        ag = np.zeros((n_sims, 0), dtype=int)

    h_points = np.where(hg > ag, 3.0, np.where(hg == ag, 1.0, 0.0))
    a_points = np.where(hg > ag, 0.0, np.where(hg == ag, 1.0, 3.0))

    n_teams = len(team_ids)
    H = np.zeros((n_fixtures, n_teams), dtype=float)
    A = np.zeros((n_fixtures, n_teams), dtype=float)
    H[np.arange(n_fixtures), home_idx] = 1.0
    A[np.arange(n_fixtures), away_idx] = 1.0

    points = points0[None, :] + h_points @ H + a_points @ A
    gf = gf0[None, :] + hg.astype(float) @ H + ag.astype(float) @ A
    ga = ga0[None, :] + ag.astype(float) @ H + hg.astype(float) @ A
    goal_diff = gf - ga

    ranks = _vectorised_ranks(points, goal_diff, gf)
    bottom = n_teams - 2  # rank >= 16 for an 18-team Bundesliga

    rows = []
    run_at = datetime.now(timezone.utc)
    for i, team_id in enumerate(team_ids):
        rows.append({
            "league_shortcut": league,
            "season_start_year": int(season),
            "as_of_matchday": int(as_of_matchday),
            "team_id": int(team_id),
            "expected_points": round(float(points[:, i].mean()), 1),
            "p_title": round(float(np.mean(ranks[:, i] == 1)), 4),
            "p_top4": round(float(np.mean(ranks[:, i] <= 4)), 4),
            "p_relegation": round(float(np.mean(ranks[:, i] >= bottom)), 4),
            "n_sims": int(n_sims),
            "run_at": run_at,
        })
    return pd.DataFrame(rows)
