"""Title Race & Relegation Race: Monte Carlo season projections across matchdays."""

import plotly.express as px
import streamlit as st

from db import query
from ui import (
    chart_layout, format_season, guard, polish, section, setup, show_table,
    sync_matchday_to_sidebar, team_scope_note,
)


f = setup(
    "Title Race & Relegation Race",
    "10,000 vectorised Monte Carlo simulations show how title, top-four and relegation odds evolve after every matchday.",
    badge="10,000 RUNS · MONTE CARLO",
)

options = query("""
    SELECT league_shortcut, season_start_year,
           COUNT(DISTINCT as_of_matchday) AS cutoffs,
           MAX(n_sims) AS n_sims
    FROM bundesliga.sim_results
    GROUP BY 1, 2
    ORDER BY season_start_year DESC, league_shortcut
""")
guard(options)
if options.empty:
    st.info("No simulation results are loaded. Run the full pipeline.")
    st.stop()

leagues = sorted(options["league_shortcut"].unique())
league = f["league"] if f["league"] in leagues else st.selectbox(
    "Choose competition", leagues,
    format_func=lambda x: "Bundesliga 1" if x == "bl1" else "Bundesliga 2",
    key="tr_league",
)
seasons = sorted(
    options.loc[options["league_shortcut"] == league, "season_start_year"].unique(),
    reverse=True,
)
if f["season"] in seasons:
    season = f["season"]
elif len(seasons) > 1:
    season = st.selectbox("Choose season", seasons, format_func=format_season, key="tr_season")
else:
    season = int(seasons[0])
if season not in seasons:
    season = int(seasons[0])
    st.info(f"Simulations for the sidebar selection are not available; showing {format_season(season)}.")

matchdays = query("""
    SELECT DISTINCT as_of_matchday FROM bundesliga.sim_results
    WHERE league_shortcut = :league AND season_start_year = :season
    ORDER BY as_of_matchday
""", {"league": league, "season": int(season)})
guard(matchdays)
md_min = int(matchdays["as_of_matchday"].min())
md_max = int(matchdays["as_of_matchday"].max())
initial_md = min(int(f["matchday"]), md_max) if f["matchday"] != "ALL" else md_max
initial_md = max(initial_md, md_min)
matchday = st.slider(
    "Cut-off matchday", md_min, md_max, initial_md,
    key="tr_slider", on_change=sync_matchday_to_sidebar,
)
team_scope_note(f, "full race visible; the selected club is highlighted")

league_label = "Bundesliga 1" if league == "bl1" else "Bundesliga 2"
sim = query("""
    SELECT sr.league_shortcut, sr.season_start_year, sr.as_of_matchday,
           dt.team_name, dt.team_id, sr.expected_points,
           ROUND((sr.p_title * 100)::numeric, 2) AS title_pct,
           ROUND((sr.p_top4 * 100)::numeric, 2) AS top4_pct,
           ROUND((sr.p_relegation * 100)::numeric, 2) AS relegation_pct,
           sr.n_sims, sr.run_at
    FROM bundesliga.sim_results sr
    JOIN bundesliga.dim_team dt ON dt.team_id = sr.team_id
    WHERE sr.league_shortcut = :league AND sr.season_start_year = :season
    ORDER BY sr.as_of_matchday, sr.p_title DESC
""", {"league": league, "season": int(season)})
guard(sim)

snapshot = sim.loc[sim["as_of_matchday"] == matchday].sort_values("title_pct", ascending=False)
if snapshot.empty:
    st.info("No simulation snapshot exists for this cut-off.")
    st.stop()

k1, k2, k3, k4 = st.columns(4)
k1.metric("Title Favourite", snapshot.iloc[0]["team_name"],
          delta=f"{snapshot.iloc[0]['title_pct']:.1f}% title")
k2.metric("Cut-off Matchday", matchday)
k3.metric("Simulations Per Scenario", f"{int(snapshot.iloc[0]['n_sims']):,}")
k4.metric("Top Four Probability Sum", f"{snapshot['top4_pct'].sum():.1f}%")

for metric, title, subtitle, color in [
    ("title_pct", "Title probability line chart",
     "Chance of finishing first across matchdays for the leading contenders", "#16A34A"),
    ("top4_pct", "Top four probability line chart",
     "Chance of finishing in the UEFA Champions League places across matchdays", "#2563EB"),
    ("relegation_pct", "Relegation probability line chart",
     "Chance of finishing in the bottom three across matchdays", "#DC2626"),
]:
    top_teams = snapshot.sort_values(metric, ascending=False).head(8)["team_name"].tolist()
    if f["team_id"] is not None and f["team_name"] not in top_teams:
        top_teams.append(f["team_name"])
    trend = polish(sim.loc[sim["team_name"].isin(top_teams)])
    col_name = {"title_pct": "Title Probability %",
                "top4_pct": "Top Four Probability %",
                "relegation_pct": "Relegation Probability %"}[metric]
    section(f"{league_label} · {format_season(season)} · {title}", subtitle)
    fig = px.line(
        trend, x="Matchday", y=col_name, color="Club", markers=True,
        hover_data=["Expected Final Points"],
        color_discrete_sequence=[color, "#0EA5E9", "#F59E0B", "#8B5CF6",
                                 "#14B8A6", "#EC4899", "#64748B", "#84CC16"],
    )
    chart_layout(fig, 390, top=92)
    fig.update_traces(line_width=2.2)
    fig.update_yaxes(title="Probability (%)")
    if f["team_id"] is not None:
        for trace in fig.data:
            if trace.name != f["team_name"]:
                trace.opacity = 0.45
    st.plotly_chart(fig, width="stretch")

points_view = polish(snapshot).sort_values("Expected Final Points", ascending=True)
section("Expected final points", f"Mean points at the end of the season after matchday {matchday}")
fig = px.bar(
    points_view, x="Expected Final Points", y="Club", orientation="h",
    color="Expected Final Points", color_continuous_scale=["#FEF08A", "#16A34A"],
    hover_data=["Title Probability %", "Top Four Probability %", "Relegation Probability %"],
)
chart_layout(fig, 500, legend=False, left=190, right=70)
fig.update_layout(coloraxis_showscale=False)
fig.update_traces(text=points_view["Expected Final Points"].round(1), textposition="outside", textfont=dict(size=10))
st.plotly_chart(fig, width="stretch")

section(
    f"Team-wise race snapshot · matchday {matchday}",
    "Title, top-four and relegation probability with expected final points for every club",
)
show_table(
    snapshot[[
        "team_name", "expected_points", "title_pct", "top4_pct", "relegation_pct",
    ]].reset_index(drop=True),
    f"sim_{league}_{season}_md{matchday}",
    height=520,
)
