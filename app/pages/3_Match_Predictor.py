import plotly.express as px
import streamlit as st

from db import query
from ui import guard, section, setup, show_table


f = setup(
    "Match Predictor",
    "Three-outcome Davidson probabilities and expected goals from the fitted Elo and Poisson parameters.",
    badge="MODEL INFERENCE · SQL ONLY",
)

teams = query("SELECT team_id, team_name FROM bundesliga.dim_team ORDER BY team_name")
guard(teams)
names = teams["team_name"].tolist()
home = f["team_name"] if f["team_name"] != "ALL" else names[0]
away_idx = next((i for i, n in enumerate(names) if n != home), 1)
away = st.selectbox("Away team", [n for n in names if n != home], index=0)
home = st.selectbox("Home team", names, index=names.index(home) if home in names else 0)
if home == away:
    st.warning("Select two different clubs.")
    st.stop()

prediction = query("""
    WITH params AS (
        SELECT
            MAX(param_value) FILTER (WHERE param_key = 'home_advantage') AS home_advantage,
            MAX(param_value) FILTER (WHERE param_key = 'davidson_nu') AS davidson_nu,
            MAX(param_value) FILTER (WHERE param_key = 'poisson_home_intercept') AS home_intercept,
            MAX(param_value) FILTER (WHERE param_key = 'poisson_home_elo_coef') AS home_elo_coef,
            MAX(param_value) FILTER (WHERE param_key = 'poisson_away_intercept') AS away_intercept,
            MAX(param_value) FILTER (WHERE param_key = 'poisson_away_elo_coef') AS away_elo_coef
        FROM bundesliga.model_params
    ),
    ratings AS (
        SELECT MAX(CASE WHEN dt.team_name = :home THEN m.rating_after END) AS home_elo,
               MAX(CASE WHEN dt.team_name = :away THEN m.rating_after END) AS away_elo
        FROM bundesliga.mart_elo_latest m
        JOIN bundesliga.dim_team dt ON dt.team_id = m.team_id
    ),
    calc AS (
        SELECT r.home_elo, r.away_elo,
               r.home_elo + p.home_advantage - r.away_elo AS diff,
               p.davidson_nu, p.home_intercept, p.home_elo_coef,
               p.away_intercept, p.away_elo_coef
        FROM ratings r CROSS JOIN params p
    ),
    probs AS (
        SELECT *,
               POWER(10.0, diff / 400.0) AS q,
               EXP(home_intercept + home_elo_coef * diff / 400.0) AS lambda_home,
               EXP(away_intercept + away_elo_coef * diff / 400.0) AS lambda_away
        FROM calc
    )
    SELECT ROUND(home_elo, 1) AS home_elo, ROUND(away_elo, 1) AS away_elo,
           ROUND(diff, 1) AS adjusted_diff,
           ROUND(100.0 * q / (q + 1.0 + davidson_nu * SQRT(q)), 1) AS home_win_pct,
           ROUND(100.0 * davidson_nu * SQRT(q) / (q + 1.0 + davidson_nu * SQRT(q)), 1) AS draw_pct,
           ROUND(100.0 / (q + 1.0 + davidson_nu * SQRT(q)), 1) AS away_win_pct,
           ROUND(lambda_home, 2) AS expected_home_goals,
           ROUND(lambda_away, 2) AS expected_away_goals
    FROM probs
""", {"home": home, "away": away})
guard(prediction)
if prediction.empty or prediction.iloc[0]["home_elo"] is None:
    st.info("Elo ratings are not loaded. Run `python -m src.pipeline --mode full`.")
    st.stop()

p = prediction.iloc[0]
section(
    f"{home} (H) vs {away} (A)",
    f"Latest Elo {p['home_elo']:.1f} vs {p['away_elo']:.1f} · home advantage +{p['adjusted_diff'] - (p['home_elo'] - p['away_elo']):.0f} Elo",
)
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric(f"{home} win", f"{p['home_win_pct']:.1f}%")
c2.metric("Draw", f"{p['draw_pct']:.1f}%")
c3.metric(f"{away} win", f"{p['away_win_pct']:.1f}%")
c4.metric("Expected home goals", f"{p['expected_home_goals']:.2f}")
c5.metric("Expected away goals", f"{p['expected_away_goals']:.2f}")

score_grid = query("""
    WITH params AS (
        SELECT
            MAX(param_value) FILTER (WHERE param_key = 'home_advantage') AS ha,
            MAX(param_value) FILTER (WHERE param_key = 'poisson_home_intercept') AS hi,
            MAX(param_value) FILTER (WHERE param_key = 'poisson_home_elo_coef') AS hc,
            MAX(param_value) FILTER (WHERE param_key = 'poisson_away_intercept') AS ai,
            MAX(param_value) FILTER (WHERE param_key = 'poisson_away_elo_coef') AS ac
        FROM bundesliga.model_params
    ),
    ratings AS (
        SELECT MAX(CASE WHEN dt.team_name = :home THEN m.rating_after END) AS home_elo,
               MAX(CASE WHEN dt.team_name = :away THEN m.rating_after END) AS away_elo
        FROM bundesliga.mart_elo_latest m
        JOIN bundesliga.dim_team dt ON dt.team_id = m.team_id
    ),
    lam AS (
        SELECT EXP(p.hi + p.hc * (r.home_elo + p.ha - r.away_elo) / 400.0) AS lh,
               EXP(p.ai + p.ac * (r.home_elo + p.ha - r.away_elo) / 400.0) AS la
        FROM ratings r CROSS JOIN params p
    )
    SELECT h.goals AS home_goals, a.goals AS away_goals,
           ROUND(100.0 * EXP(-lam.lh) * POWER(lam.lh, h.goals) / factorial(h.goals)
                       * EXP(-lam.la) * POWER(lam.la, a.goals) / factorial(a.goals), 2) AS probability_pct
    FROM lam
    CROSS JOIN generate_series(0, 5) h(goals)
    CROSS JOIN generate_series(0, 5) a(goals)
    ORDER BY probability_pct DESC
    LIMIT 12
""", {"home": home, "away": away})
guard(score_grid)
section("Most likely scorelines", "Independent Poisson goal matrix from the training-fitted goal model")
if not score_grid.empty:
    fig = px.bar(
        score_grid.sort_values("probability_pct", ascending=True),
        x="probability_pct",
        y=score_grid["home_goals"].astype(str) + " : " + score_grid["away_goals"].astype(str),
        orientation="h",
        text="probability_pct",
    )
    fig.update_traces(marker_color="#16A34A", textposition="outside")
    fig.update_layout(
        height=340, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=8, b=8), font=dict(color="#334155", size=11),
    )
    fig.update_xaxes(gridcolor="#E2E8F0", title="Probability (%)")
    st.plotly_chart(fig, use_container_width=True)

history = query("""
    SELECT fm.season_start_year, fm.league_shortcut,
           dt1.team_name AS home_team, dt2.team_name AS away_team,
           fm.home_goals_ft AS home_goals, fm.away_goals_ft AS away_goals,
           ROUND(bp.elo_home_probability::numeric * 100, 1) AS home_prob_pct,
           ROUND(bp.elo_draw_probability::numeric * 100, 1) AS draw_prob_pct,
           ROUND(bp.elo_away_probability::numeric * 100, 1) AS away_prob_pct,
           CASE bp.actual WHEN 0 THEN 'HOME' WHEN 1 THEN 'DRAW' ELSE 'AWAY' END AS outcome
    FROM bundesliga.backtest_predictions bp
    JOIN bundesliga.fact_match fm ON fm.match_id = bp.match_id
    JOIN bundesliga.dim_team dt1 ON dt1.team_id = fm.home_team_id
    JOIN bundesliga.dim_team dt2 ON dt2.team_id = fm.away_team_id
    WHERE fm.is_finished
      AND (CAST(:league AS text) IS NULL OR fm.league_shortcut = :league)
      AND (CAST(:season AS smallint) IS NULL OR fm.season_start_year = :season)
      AND (CAST(:team_id AS integer) IS NULL OR fm.home_team_id = :team_id OR fm.away_team_id = :team_id)
    ORDER BY fm.kickoff_utc DESC
    LIMIT 15
""", {
    "league": None if f["league"] == "ALL" else f["league"],
    "season": None if f["season"] == "ALL" else int(f["season"]),
    "team_id": f["team_id"],
})
guard(history)
section("Untouched test-season predictions", "Stored 2019–2025 backtest probabilities vs actual outcomes")
show_table(history, "backtest_recent_predictions", height=360)
