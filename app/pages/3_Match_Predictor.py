"""Match Predictor: Davidson three-way probabilities and Poisson scoreline matrix."""

import plotly.express as px
import streamlit as st

from db import query
from ui import (
    chart_layout, format_season, guard, polish, section, setup, show_table, where_clause,
)


f = setup(
    "Match Predictor",
    "Win, draw and loss probabilities plus a full scoreline probability heatmap from the fitted Elo and goal model.",
    badge="MODEL INFERENCE - SQL ONLY",
)

section("Season winner predictor (latest season in DB)", "Standings leader and model projection for the latest available season, including projected winner and expected final points.")
latest_season_row = query("SELECT MAX(season_start_year) AS season FROM bundesliga.fact_match")
guard(latest_season_row)
latest_season = int(latest_season_row.iloc[0]["season"])
for lg, lg_label in [("bl1", "Bundesliga 1"), ("bl2", "Bundesliga 2")]:
    season_status = query("""
        SELECT COUNT(*)::int AS total, COUNT(*) FILTER (WHERE is_finished)::int AS finished
        FROM bundesliga.fact_match WHERE league_shortcut=:league AND season_start_year=:season
    """, {"league": lg, "season": latest_season})
    if season_status.empty:
        continue
    total = int(season_status.iloc[0]["total"]); finished = int(season_status.iloc[0]["finished"])
    winner = query("""
        SELECT dt.team_name, ms.points, ms.goal_difference
        FROM bundesliga.mart_standings ms JOIN bundesliga.dim_team dt ON dt.team_id=ms.team_id
        WHERE ms.league_shortcut=:league AND ms.season_start_year=:season
        ORDER BY ms.position LIMIT 1
    """, {"league": lg, "season": latest_season})
    sim_winner = query("""
        SELECT dt.team_name, ROUND((sr.p_title*100)::numeric,2) AS title_pct, sr.expected_points, sr.as_of_matchday, sr.n_sims
        FROM bundesliga.sim_results sr JOIN bundesliga.dim_team dt ON dt.team_id=sr.team_id
        WHERE sr.league_shortcut=:league AND sr.season_start_year=:season
          AND sr.as_of_matchday = (SELECT MAX(as_of_matchday) FROM bundesliga.sim_results WHERE league_shortcut=:league AND season_start_year=:season)
        ORDER BY sr.p_title DESC, sr.expected_points DESC LIMIT 1
    """, {"league": lg, "season": latest_season})
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric(f"{lg_label} {format_season(latest_season)}", "Completed" if total>0 and finished==total else "In progress")
    c2.metric("Matches finished", f"{finished}/{total}")
    if not winner.empty:
        standings_label = "Season winner" if total > 0 and finished == total else "Standings leader"
        c3.metric(standings_label, str(winner.iloc[0]["team_name"]))
        c4.metric("Points (GD)", f"{int(winner.iloc[0]['points'])} ({int(winner.iloc[0]['goal_difference']):+d})")
    else:
        c3.metric("Standings leader", "Not available")
        c4.metric("Points (GD)", "-")
    if not sim_winner.empty:
        c5.metric(
            "Projected winner",
            str(sim_winner.iloc[0]["team_name"]),
            delta=f"{float(sim_winner.iloc[0]['title_pct']):.1f}% title probability",
        )
        st.caption(
            f"{lg_label} model: {float(sim_winner.iloc[0]['expected_points']):.1f} expected final points "
            f"| matchday {int(sim_winner.iloc[0]['as_of_matchday'])} "
            f"| {int(sim_winner.iloc[0]['n_sims']):,} simulations"
        )

st.divider()

base_where, base_params = where_clause(f, alias="fm")
cutoff_row = query(f"""
    SELECT MAX(fm.kickoff_utc) AS cutoff
    FROM bundesliga.fact_match fm
    WHERE fm.is_finished AND {base_where}
""", base_params)
guard(cutoff_row)
cutoff = cutoff_row.iloc[0]["cutoff"]

ratings = query("""
    SELECT DISTINCT ON (er.team_id) er.team_id, dt.team_name,
           ROUND(er.rating_after, 1) AS elo,
           fm.kickoff_utc::date AS rating_date
    FROM bundesliga.elo_rating er
    JOIN bundesliga.fact_match fm ON fm.match_id = er.match_id
    JOIN bundesliga.dim_team dt ON dt.team_id = er.team_id
    WHERE (CAST(:cutoff AS timestamptz) IS NULL OR fm.kickoff_utc <= :cutoff)
    ORDER BY er.team_id, fm.kickoff_utc DESC, fm.match_id DESC
""", {"cutoff": cutoff})
guard(ratings)
if ratings.empty:
    st.info("Elo ratings are not loaded. Run the full pipeline first.")
    st.stop()

canonical = {row["team_name"]: int(row["team_id"]) for _, row in ratings.iterrows()}
elo_order = ratings.sort_values("elo", ascending=False)["team_name"].tolist()
names = sorted(canonical)
all_labels = ["All Clubs"] + names
home_choice = st.selectbox("Home club", all_labels, index=(all_labels.index(f["team_name"]) if f["team_name"] in all_labels else 0), key="mp_home")
away_choice = st.selectbox("Away club", all_labels, key="mp_away")
home = elo_order[0] if home_choice == "All Clubs" else home_choice
away = next((n for n in elo_order if n != home), names[0]) if away_choice == "All Clubs" else away_choice
if home == away:
    st.warning("Home club and Away club cannot be the same. Please choose again.")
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
        SELECT DISTINCT ON (er.team_id) er.team_id, er.rating_after AS elo
        FROM bundesliga.elo_rating er
        JOIN bundesliga.fact_match fm ON fm.match_id = er.match_id
        WHERE (CAST(:cutoff AS timestamptz) IS NULL OR fm.kickoff_utc <= :cutoff)
          AND er.team_id IN (:home_id, :away_id)
        ORDER BY er.team_id, fm.kickoff_utc DESC, fm.match_id DESC
    ),
    calc AS (
        SELECT MAX(CASE WHEN r.team_id = :home_id THEN r.elo END) AS home_elo,
               MAX(CASE WHEN r.team_id = :away_id THEN r.elo END) AS away_elo,
               MAX(p.home_advantage) AS home_advantage,
               MAX(p.davidson_nu) AS davidson_nu,
               MAX(p.home_intercept) AS home_intercept,
               MAX(p.home_elo_coef) AS home_elo_coef,
               MAX(p.away_intercept) AS away_intercept,
               MAX(p.away_elo_coef) AS away_elo_coef
        FROM ratings r CROSS JOIN params p
    ),
    probs AS (
        SELECT *,
               home_elo + home_advantage - away_elo AS diff,
               POWER(10.0, (home_elo + home_advantage - away_elo) / 400.0) AS q
        FROM calc
    )
    SELECT ROUND(home_elo, 1) AS home_elo, ROUND(away_elo, 1) AS away_elo,
           ROUND(diff, 1) AS adjusted_diff,
           ROUND(100.0 * q / (q + 1.0 + davidson_nu * SQRT(q)), 1) AS home_win_pct,
           ROUND(100.0 * davidson_nu * SQRT(q) / (q + 1.0 + davidson_nu * SQRT(q)), 1) AS draw_pct,
           ROUND(100.0 / (q + 1.0 + davidson_nu * SQRT(q)), 1) AS away_win_pct,
           ROUND(EXP(home_intercept + home_elo_coef * diff / 400.0), 2) AS expected_home_goals,
           ROUND(EXP(away_intercept + away_elo_coef * diff / 400.0), 2) AS expected_away_goals
    FROM probs
""", {"cutoff": cutoff, "home_id": canonical[home], "away_id": canonical[away]})
guard(prediction)
if prediction.empty or prediction.iloc[0]["home_elo"] is None:
    st.info("Elo ratings are missing for one of the selected clubs at this cut-off.")
    st.stop()

p = prediction.iloc[0]
home_bonus = p["adjusted_diff"] - (p["home_elo"] - p["away_elo"])
section(
    f"{home} at home versus {away}",
    f"Elo as of {str(cutoff)[:10] if cutoff else 'latest match'} - {p['home_elo']:.1f} vs {p['away_elo']:.1f} - home advantage +{home_bonus:.0f} Elo points",
)
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric(f"{home} win probability", f"{p['home_win_pct']:.1f}%")
k2.metric("Draw probability", f"{p['draw_pct']:.1f}%")
k3.metric(f"{away} win probability", f"{p['away_win_pct']:.1f}%")
k4.metric("Expected home goals", f"{p['expected_home_goals']:.2f}")
k5.metric("Expected away goals", f"{p['expected_away_goals']:.2f}")

prob_data = {
    "Outcome": [f"{home} Win", "Draw", f"{away} Win"],
    "Probability": [float(p["home_win_pct"]), float(p["draw_pct"]), float(p["away_win_pct"])],
}
fig = px.bar(
    prob_data, x="Outcome", y="Probability", color="Outcome", text="Probability",
    color_discrete_map={f"{home} Win": "#16A34A", "Draw": "#94A3B8", f"{away} Win": "#EF4444"},
)
chart_layout(fig, 320, legend=False, top=58)
fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside", textfont=dict(size=11))
fig.update_yaxes(range=[0, max(prob_data["Probability"]) * 1.25], title="Probability (%)")
st.plotly_chart(fig, width="stretch")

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
        SELECT DISTINCT ON (er.team_id) er.team_id, er.rating_after AS elo
        FROM bundesliga.elo_rating er
        JOIN bundesliga.fact_match fm ON fm.match_id = er.match_id
        WHERE (CAST(:cutoff AS timestamptz) IS NULL OR fm.kickoff_utc <= :cutoff)
          AND er.team_id IN (:home_id, :away_id)
        ORDER BY er.team_id, fm.kickoff_utc DESC, fm.match_id DESC
    ),
    calc AS (
        SELECT MAX(CASE WHEN r.team_id = :home_id THEN r.elo END) AS home_elo,
               MAX(CASE WHEN r.team_id = :away_id THEN r.elo END) AS away_elo,
               MAX(p.ha) AS ha, MAX(p.hi) AS hi, MAX(p.hc) AS hc,
               MAX(p.ai) AS ai, MAX(p.ac) AS ac
        FROM ratings r CROSS JOIN params p
    ),
    lam AS (
        SELECT EXP(hi + hc * (home_elo + ha - away_elo) / 400.0) AS lh,
               EXP(ai + ac * (home_elo + ha - away_elo) / 400.0) AS la
        FROM calc
    )
    SELECT h.goals AS home_goals, a.goals AS away_goals,
           ROUND(100.0 * EXP(-lam.lh) * POWER(lam.lh, h.goals) / factorial(h.goals)
                       * EXP(-lam.la) * POWER(lam.la, a.goals) / factorial(a.goals), 2) AS probability_pct
    FROM lam
    CROSS JOIN generate_series(0, 5) h(goals)
    CROSS JOIN generate_series(0, 5) a(goals)
    ORDER BY probability_pct DESC
""", {"cutoff": cutoff, "home_id": canonical[home], "away_id": canonical[away]})
guard(score_grid)
if not score_grid.empty:
    top_scores = polish(score_grid).head(12).copy()
    top_scores["Score"] = top_scores["Home Goals"].astype(str) + " : " + top_scores["Away Goals"].astype(str)
    section("Most likely scorelines", "Top twelve exact-score probabilities from the Poisson goal model")
    fig = px.bar(
        top_scores.sort_values("Probability %", ascending=True),
        x="Probability %", y="Score", orientation="h", text="Probability %",
    )
    chart_layout(fig, 380, legend=False, left=110, right=64)
    fig.update_traces(marker_color="#16A34A", textposition="outside", textfont=dict(size=10))
    fig.update_xaxes(title="Probability (%)")
    st.plotly_chart(fig, width="stretch")

    matrix = score_grid.pivot(index="away_goals", columns="home_goals", values="probability_pct")
    matrix.index = [f"{away} {g}" for g in matrix.index]
    matrix.columns = [f"{home} {g}" for g in matrix.columns]
    section("Scoreline probability heatmap", "Each cell is the probability of an exact score, in percent")
    fig = px.imshow(
        matrix, text_auto=".1f", aspect="auto",
        color_continuous_scale="Greens", labels={"color": "Probability %"},
    )
    chart_layout(fig, 450, legend=False, left=130, top=40, bottom=70)
    fig.update_traces(textfont=dict(size=10))
    fig.update_layout(xaxis_title=f"{home} Goals", yaxis_title=f"{away} Goals")
    st.plotly_chart(fig, width="stretch")

history = query(f"""
    SELECT fm.season_start_year, fm.league_shortcut,
           dt1.team_name AS home_team, dt2.team_name AS away_team,
           fm.home_goals_ft AS home_goals, fm.away_goals_ft AS away_goals,
           ROUND(bp.elo_home_probability::numeric * 100, 1) AS home_prob_pct,
           ROUND(bp.elo_draw_probability::numeric * 100, 1) AS draw_prob_pct,
           ROUND(bp.elo_away_probability::numeric * 100, 1) AS away_prob_pct,
           CASE bp.actual WHEN 0 THEN 'HOME' WHEN 1 THEN 'DRAW' ELSE 'AWAY' END AS actual_outcome
    FROM bundesliga.backtest_predictions bp
    JOIN bundesliga.fact_match fm ON fm.match_id = bp.match_id
    JOIN bundesliga.dim_team dt1 ON dt1.team_id = fm.home_team_id
    JOIN bundesliga.dim_team dt2 ON dt2.team_id = fm.away_team_id
    WHERE fm.is_finished AND {base_where}
    ORDER BY fm.kickoff_utc DESC
    LIMIT 15
""", base_params)
guard(history)
section("Untouched test-season predictions", "Stored probabilities versus actual results matching the active slicers")
show_table(history, "backtest_recent_predictions", height=360)
