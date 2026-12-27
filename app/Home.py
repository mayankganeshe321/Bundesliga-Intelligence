"""Overview landing page: warehouse KPIs, Elo leaders, goal trends and latest table."""

import plotly.express as px
import streamlit as st

from db import query
from ui import (
    chart_layout, format_season, guard, polish, section, setup, show_table, where_clause,
)


f = setup(
    "Match Intelligence Overview",
    "Sixteen seasons of Bundesliga and 2. Bundesliga, rebuilt from cached API data into an audited SQL warehouse.",
    badge="LIVE SQL WAREHOUSE - 2010-2025",
)

where, params = where_clause(f, team=True)
summary = query(f"""
    SELECT COUNT(*) AS matches,
           COUNT(*) FILTER (WHERE fm.is_finished) AS finished,
           COALESCE(SUM(fm.home_goals_ft + fm.away_goals_ft), 0) AS goals,
           COUNT(DISTINCT (fm.league_shortcut, fm.season_start_year)) AS league_seasons
    FROM bundesliga.fact_match fm
    WHERE {where}
""", params)
teams = query("SELECT COUNT(*) AS teams FROM bundesliga.dim_team")
quality = query("""
    SELECT COUNT(*) FILTER (WHERE severity = 'ERROR' AND NOT passed) AS errors,
           COUNT(*) FILTER (WHERE severity = 'WARN' AND NOT passed) AS warnings,
           COUNT(*) AS checks
    FROM bundesliga.dq_results
    WHERE run_id = (SELECT MAX(run_id) FROM bundesliga.dq_results)
""")
for df in (summary, teams, quality):
    guard(df)

s = summary.iloc[0]
q = quality.iloc[0]
k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Matches In View", f"{int(s['matches']):,}")
k2.metric("Completed Matches", f"{int(s['finished']):,}")
k3.metric("Goals Scored", f"{int(s['goals']):,}")
k4.metric("League Seasons", f"{int(s['league_seasons'])}")
k5.metric("Clubs Tracked", f"{int(teams.iloc[0]['teams'])}")
k6.metric("Failed Critical Checks", f"{int(q['errors'])}",
          delta=f"{int(q['checks'])} checks - {int(q['warnings'])} warnings",
          delta_color="inverse" if int(q["errors"]) == 0 else "normal")

st.divider()

section("Season winner predictor (latest season in DB)", "Checks latest available season and shows title winner / projected winner from simulation snapshot.")
latest_season_row = query("SELECT MAX(season_start_year) AS season FROM bundesliga.fact_match")
guard(latest_season_row)
latest_season = int(latest_season_row.iloc[0]["season"])
for lg, lg_label in [("bl1", "Bundesliga 1"), ("bl2", "Bundesliga 2")]:
    season_status = query("""
        SELECT COUNT(*)::int AS total, COUNT(*) FILTER (WHERE is_finished)::int AS finished,
               COUNT(*) FILTER (WHERE is_finished AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL)::int AS scored
        FROM bundesliga.fact_match
        WHERE league_shortcut=:league AND season_start_year=:season
    """, {"league": lg, "season": latest_season})
    if season_status.empty:
        continue
    total = int(season_status.iloc[0]["total"])
    finished = int(season_status.iloc[0]["finished"])
    winner = query("""
        SELECT dt.team_name, ms.points, ms.goal_difference, ms.played
        FROM bundesliga.mart_standings ms
        JOIN bundesliga.dim_team dt ON dt.team_id=ms.team_id
        WHERE ms.league_shortcut=:league AND ms.season_start_year=:season
        ORDER BY ms.position
        LIMIT 1
    """, {"league": lg, "season": latest_season})
    sim_winner = query("""
        SELECT dt.team_name, ROUND((sr.p_title*100)::numeric,2) AS title_pct, sr.expected_points, sr.as_of_matchday, sr.n_sims
        FROM bundesliga.sim_results sr
        JOIN bundesliga.dim_team dt ON dt.team_id=sr.team_id
        WHERE sr.league_shortcut=:league AND sr.season_start_year=:season
          AND sr.as_of_matchday = (SELECT MAX(as_of_matchday) FROM bundesliga.sim_results WHERE league_shortcut=:league AND season_start_year=:season)
        ORDER BY sr.p_title DESC, sr.expected_points DESC
        LIMIT 1
    """, {"league": lg, "season": latest_season})
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(f"{lg_label} {format_season(latest_season)} status", "Completed" if finished == total and total > 0 else "In progress")
    c2.metric("Matches finished", f"{finished}/{total}")
    if not winner.empty:
        c3.metric("Season leader / winner (standings)", str(winner.iloc[0]["team_name"]))
        c4.metric("Points (GD)", f"{int(winner.iloc[0]['points'])} ({int(winner.iloc[0]['goal_difference']):+d})")
    elif not sim_winner.empty:
        c3.metric("Projected winner (simulation)", str(sim_winner.iloc[0]["team_name"]))
        c4.metric("Title probability", f"{float(sim_winner.iloc[0]['title_pct']):.1f}%")
    else:
        c3.metric("Winner in DB", "Not available")
        c4.metric("Prediction", "Not available")
    if not sim_winner.empty:
        st.caption(f"{lg_label} {format_season(latest_season)} simulation (matchday {int(sim_winner.iloc[0]['as_of_matchday'])}, {int(sim_winner.iloc[0]['n_sims']):,} runs): {sim_winner.iloc[0]['team_name']} title {float(sim_winner.iloc[0]['title_pct']):.1f}%, expected points {float(sim_winner.iloc[0]['expected_points']):.1f}.")

st.divider()

section("Strongest clubs by Elo", "Average post-match Elo rating in the latest season matching the active slice")
elo_leaders = query("""
    SELECT dt.team_name, fm.league_shortcut, fm.season_start_year,
           ROUND(AVG(er.rating_after), 1) AS elo_rating
    FROM bundesliga.elo_rating er
    JOIN bundesliga.dim_team dt ON dt.team_id = er.team_id
    JOIN bundesliga.fact_match fm ON fm.match_id = er.match_id
    WHERE fm.season_start_year = (
        SELECT MAX(season_start_year) FROM bundesliga.fact_match
        WHERE (:league = 'ALL' OR league_shortcut = :league)
    )
      AND (:league = 'ALL' OR fm.league_shortcut = :league)
      AND (CAST(:matchday AS smallint) IS NULL OR fm.matchday <= :matchday)
      AND (CAST(:team_id AS integer) IS NULL OR er.team_id = :team_id)
    GROUP BY dt.team_name, fm.league_shortcut, fm.season_start_year
    ORDER BY elo_rating DESC
    LIMIT 12
""", {
    "league": f["league"],
    "matchday": None if f["matchday"] == "ALL" else int(f["matchday"]),
    "team_id": f["team_id"],
})
guard(elo_leaders)
if not elo_leaders.empty:
    data = polish(elo_leaders)
    fig = px.bar(
        data, x="Elo Rating", y="Club", orientation="h",
        color="Elo Rating", color_continuous_scale=["#BAE6FD", "#1D4ED8"],
        hover_data=["Competition", "Season"],
    )
    chart_layout(fig, 420, legend=False, left=190, right=64)
    fig.update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False)
    fig.update_traces(text=data["Elo Rating"].round(1), textposition="outside")
    st.plotly_chart(fig, width="stretch")

section("Goals across seasons", "Total goals by season for the selected competition and club")
goal_trend = query("""
    SELECT fm.season_start_year,
           COUNT(*) FILTER (WHERE fm.league_shortcut = 'bl1') AS bl1_matches,
           COUNT(*) FILTER (WHERE fm.league_shortcut = 'bl2') AS bl2_matches,
           SUM(fm.home_goals_ft + fm.away_goals_ft) AS goals,
           ROUND(AVG(fm.home_goals_ft + fm.away_goals_ft), 2) AS goals_per_match
    FROM bundesliga.fact_match fm
    WHERE fm.is_finished AND (:league = 'ALL' OR fm.league_shortcut = :league)
      AND (CAST(:matchday AS smallint) IS NULL OR fm.matchday <= :matchday)
      AND (CAST(:team_id AS integer) IS NULL OR fm.home_team_id = :team_id OR fm.away_team_id = :team_id)
    GROUP BY fm.season_start_year
    ORDER BY fm.season_start_year
""", {
    "league": f["league"],
    "matchday": None if f["matchday"] == "ALL" else int(f["matchday"]),
    "team_id": f["team_id"],
})
guard(goal_trend)
if not goal_trend.empty:
    data = polish(goal_trend)
    data["Season"] = data["Season"].map(format_season)
    fig = px.line(data, x="Season", y="Goals", markers=True, hover_data=["Goals Per Match"])
    chart_layout(fig, 320, legend=False)
    fig.update_traces(line_color="#16A34A", line_width=3, marker_size=7)
    st.plotly_chart(fig, width="stretch")

latest_season_table = query("""
    SELECT MAX(season_start_year) AS season FROM bundesliga.mart_standings
    WHERE (:league = 'ALL' OR league_shortcut = :league)
""", {"league": f["league"]})
guard(latest_season_table)
if latest_season_table.empty or latest_season_table.iloc[0]["season"] is None:
    st.info("Final standings are not published yet.")
else:
    season_val = int(latest_season_table.iloc[0]["season"])
    standings = query("""
        SELECT ms.position, dt.team_name, ms.played,
               ms.won, ms.drawn, ms.lost,
               ms.goals_for, ms.goals_against, ms.goal_difference, ms.points
        FROM bundesliga.mart_standings ms
        JOIN bundesliga.dim_team dt ON dt.team_id = ms.team_id
        WHERE ms.season_start_year = :season
          AND (:league = 'ALL' OR ms.league_shortcut = :league)
          AND (CAST(:team_id AS integer) IS NULL OR ms.team_id = :team_id)
        ORDER BY ms.league_shortcut, ms.position
    """, {"season": season_val, "league": f["league"], "team_id": f["team_id"]})
    guard(standings)
    section(
        f"Final table - {format_season(season_val)}",
        "Official standings reconstructed from match results in the warehouse",
    )
    show_table(standings, "final_standings", height=520)

section("Explore the intelligence layers", "Seven analyst workspaces driven by the same SQL warehouse")
pages = [
    ("01 - Time Machine Table", "Rebuild any historical table at any matchday."),
    ("02 - Team Profile", "Elo trajectory, splits, streaks and form."),
    ("03 - Match Predictor", "Win, draw and loss odds plus scoreline heatmap."),
    ("04 - Title & Relegation Race", "10,000-run Monte Carlo season projections."),
    ("05 - Home Advantage Lab", "Home, draw and away trends through COVID."),
    ("06 - Data Health", "Pipeline runs, quality checks and validation."),
    ("07 - Model Report Card", "Honest backtest, calibration and diagnostics."),
]
cols = st.columns(4)
for idx, (name, desc) in enumerate(pages):
    with cols[idx % 4]:
        st.markdown(
            f'<div class="block"><div style="font-weight:700;color:#0F172A;font-size:.92rem;">{name}</div>'
            f'<div style="color:#64748B;font-size:.78rem;margin-top:6px;line-height:1.45;">{desc}</div></div>',
            unsafe_allow_html=True,
        )
