import plotly.express as px
import streamlit as st

from db import has_error, query
from ui import guard, section, setup, show_table, where_clause


f = setup(
    "Match Intelligence Overview",
    "Sixteen seasons of Bundesliga and 2. Bundesliga, rebuilt from raw API data into an audited PostgreSQL warehouse.",
    badge="LIVE WAREHOUSE · 2010–2025",
)

where, params = where_clause(f)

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
    SELECT COUNT(*) FILTER (WHERE severity = 'ERROR' AND issue_count > 0) AS errors,
           COUNT(*) FILTER (WHERE severity = 'WARNING' AND issue_count > 0) AS warnings,
           COUNT(*) AS checks
    FROM bundesliga.dq_results
""")

for df in (summary, teams, quality):
    guard(df)

s = summary.iloc[0]
q = quality.iloc[0]
k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Matches", f"{int(s['matches']):,}")
k2.metric("Finished", f"{int(s['finished']):,}")
k3.metric("Goals", f"{int(s['goals']):,}")
k4.metric("League-Seasons", f"{int(s['league_seasons'])}")
k5.metric("Clubs", f"{int(teams.iloc[0]['teams'])}")
k6.metric("DQ Errors", f"{int(q['errors'])}",
          delta=f"{int(q['checks'])} checks · {int(q['warnings'])} warnings",
          delta_color="inverse" if int(q["errors"]) == 0 else "normal")

st.divider()

section("Latest Elo standings", "Pre-kickoff Elo rating average from the final matchday in the warehouse")
elo_leaders = query("""
    SELECT dt.team_name, fm.league_shortcut, fm.season_start_year,
           ROUND(AVG(er.rating_after), 1) AS elo_rating
    FROM bundesliga.elo_rating er
    JOIN bundesliga.dim_team dt ON dt.team_id = er.team_id
    JOIN bundesliga.fact_match fm ON fm.match_id = er.match_id
    WHERE fm.season_start_year = (SELECT MAX(season_start_year) FROM bundesliga.fact_match)
      AND (:league = 'ALL' OR fm.league_shortcut = :league)
    GROUP BY dt.team_name, fm.league_shortcut, fm.season_start_year
    ORDER BY elo_rating DESC
    LIMIT 12
""", {"league": f["league"]})
guard(elo_leaders)
if not elo_leaders.empty:
    fig = px.bar(
        elo_leaders, x="elo_rating", y="team_name", orientation="h",
        color="elo_rating", color_continuous_scale=["#BAE6FD", "#1D4ED8"],
        hover_data=["league_shortcut", "season_start_year"],
    )
    fig.update_layout(
        height=400, yaxis={"categoryorder": "total ascending"},
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=8, b=8), coloraxis_showscale=False,
        font=dict(color="#334155", size=11),
    )
    fig.update_xaxes(gridcolor="#E2E8F0", title="Elo rating")
    st.plotly_chart(fig, use_container_width=True)

section("Goals per season", "Total goals across both competitions by season")
goal_trend = query("""
    SELECT fm.season_start_year,
           COUNT(*) FILTER (WHERE fm.league_shortcut = 'bl1') AS bl1_matches,
           COUNT(*) FILTER (WHERE fm.league_shortcut = 'bl2') AS bl2_matches,
           SUM(fm.home_goals_ft + fm.away_goals_ft) AS goals,
           ROUND(AVG(fm.home_goals_ft + fm.away_goals_ft), 2) AS goals_per_match
    FROM bundesliga.fact_match fm
    WHERE fm.is_finished AND (:league = 'ALL' OR fm.league_shortcut = :league)
    GROUP BY fm.season_start_year
    ORDER BY fm.season_start_year
""", {"league": f["league"]})
guard(goal_trend)
if not goal_trend.empty:
    fig = px.line(
        goal_trend, x="season_start_year", y="goals", markers=True,
        hover_data=["goals_per_match", "bl1_matches", "bl2_matches"],
    )
    fig.update_traces(line_color="#16A34A", line_width=3, marker_size=7)
    fig.update_layout(
        height=320, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=8, b=8), font=dict(color="#334155", size=11),
    )
    fig.update_xaxes(gridcolor="#E2E8F0", title="Season start year")
    fig.update_yaxes(gridcolor="#E2E8F0", title="Goals")
    st.plotly_chart(fig, use_container_width=True)

section("Latest published table", "Computed standings from the warehouse mart")
latest_season = query("""
    SELECT MAX(season_start_year) AS season FROM bundesliga.mart_standings
    WHERE (:league = 'ALL' OR league_shortcut = :league)
""", {"league": f["league"]})
guard(latest_season)
if latest_season.empty or latest_season.iloc[0]["season"] is None:
    st.info("Standings mart is empty. Run the pipeline to publish standings.")
    st.stop()
season_val = int(latest_season.iloc[0]["season"])
standings = query("""
    SELECT position, dt.team_name, played,
           won AS wins, drawn AS draws, lost AS losses,
           goals_for, goals_against, goal_difference AS goal_diff, points
    FROM bundesliga.mart_standings ms
    JOIN bundesliga.dim_team dt ON dt.team_id = ms.team_id
    WHERE season_start_year = :season AND (:league = 'ALL' OR league_shortcut = :league)
    ORDER BY league_shortcut, position
""", {"season": season_val, "league": f["league"]})
guard(standings)
show_table(standings, "latest_standings")

section("Explore the intelligence layers")
pages = [
    ("1 · Time Machine Table", "Rebuild any table at any matchday with rolling form."),
    ("2 · Team Profile", "Elo trajectory, season splits and goal-minute heatmap."),
    ("3 · Match Predictor", "Three-way Davidson probabilities and Poisson goal forecast."),
    ("4 · Title Race", "10,000-run Monte Carlo title, top-4 and relegation odds."),
    ("5 · Home Advantage", "Home/draw/away splits, COVID season and late drama."),
    ("6 · Data Health", "ETL run log, 47 quality checks and documented warnings."),
    ("7 · Model Report Card", "Honest 2019–2025 backtest, calibration and fitted parameters."),
]
cols = st.columns(4)
for idx, (name, desc) in enumerate(pages):
    with cols[idx % 4]:
        st.markdown(
            f'<div class="block"><div style="font-weight:700;color:#0F172A;font-size:.92rem;">{name}</div>'
            f'<div style="color:#64748B;font-size:.78rem;margin-top:6px;line-height:1.45;">{desc}</div></div>',
            unsafe_allow_html=True,
        )
