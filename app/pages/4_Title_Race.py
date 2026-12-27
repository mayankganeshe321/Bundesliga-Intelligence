"""Title Race & Relegation Race: Monte Carlo season projections across matchdays."""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from db import query
from ui import (
    chart_layout, format_season, guard, polish, section, setup, show_table,
    sync_matchday_to_sidebar, team_scope_note,
)


f = setup(
    "Title Race & Relegation Race",
    "10,000 Monte Carlo simulations (vectorized Poisson goals + Elo) show title, top-4 and relegation probabilities after every matchday.",
    badge="10,000 RUNS - MONTE CARLO",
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

snapshot = sim.loc[sim["as_of_matchday"] == matchday].copy()
if snapshot.empty:
    st.info("No simulation snapshot exists for this cut-off.")
    st.stop()
snapshot = snapshot.sort_values(["title_pct", "top4_pct", "expected_points"], ascending=False)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Title Favourite", snapshot.iloc[0]["team_name"])
k2.metric("Title Probability (Favourite)", f"{float(snapshot.iloc[0]['title_pct']):.1f}%")
k3.metric("Cut-off Matchday", int(matchday))
k4.metric("Simulations Per Scenario", f"{int(snapshot.iloc[0]['n_sims']):,}")

section(
    f"{league_label} - {format_season(season)} - Race snapshot (after matchday {matchday})",
    "Easy view: who is most likely to win title / finish top-4 / face relegation at this cut-off.",
)

# Clean grouped-bar snapshot (more readable than dense multi-line chart)
top = snapshot.head(10).copy()
top = top.sort_values("title_pct", ascending=True)
fig = go.Figure()
fig.add_trace(go.Bar(y=top["team_name"], x=top["title_pct"], orientation="h", name="Title %", marker_color="#16A34A", text=top["title_pct"].round(1), textposition="outside"))
fig.add_trace(go.Bar(y=top["team_name"], x=top["top4_pct"], orientation="h", name="Top 4 %", marker_color="#2563EB", text=top["top4_pct"].round(1), textposition="outside"))
fig.add_trace(go.Bar(y=top["team_name"], x=top["relegation_pct"], orientation="h", name="Relegation %", marker_color="#DC2626", text=top["relegation_pct"].round(1), textposition="outside"))
fig.update_layout(barmode="group", height=520, margin=dict(l=170, r=50, t=30, b=40), legend=dict(orientation="h", y=1.08, x=0), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
fig.update_xaxes(title="Probability (%)", range=[0, max(100, float(top[["title_pct","top4_pct","relegation_pct"]].max().max()) * 1.15)], gridcolor="#E2E8F0")
fig.update_yaxes(title="Club", gridcolor="#E2E8F0")
st.plotly_chart(fig, width="stretch")

# Trend chart (formatted, limited teams)
focus_options = snapshot["team_name"].tolist()
default_focus = snapshot.head(6)["team_name"].tolist()
if f.get("team_id") is not None and f["team_name"] in focus_options and f["team_name"] not in default_focus:
    default_focus = default_focus[:5] + [f["team_name"]]
focus = st.multiselect("Teams to show in trend chart", focus_options, default=default_focus, key="tr_focus")

metric_label = st.selectbox("Trend metric", ["Title Probability %", "Top 4 Probability %", "Relegation Probability %"], key="tr_metric")
metric_col = {"Title Probability %": "title_pct", "Top 4 Probability %": "top4_pct", "Relegation Probability %": "relegation_pct"}[metric_label]
trend = sim[sim["team_name"].isin(focus)].copy() if focus else sim[sim["team_name"].isin(default_focus)].copy()
trend = polish(trend)
section(f"Probability trend across matchdays ({metric_label})", "Line trend is filtered to selected teams so it stays readable.")
fig = px.line(trend, x="Matchday", y=metric_label, color="Club", markers=True, hover_data=["Expected Final Points"])
chart_layout(fig, 420, top=70)
fig.update_yaxes(title="Probability (%)", rangemode="tozero")
fig.update_xaxes(dtick=2)
st.plotly_chart(fig, width="stretch")

points_view = polish(snapshot).sort_values("Expected Final Points", ascending=True)
section("Expected final points", f"Mean simulated final points after matchday {matchday} (10,000 simulations).")
fig = px.bar(
    points_view, x="Expected Final Points", y="Club", orientation="h",
    color="Expected Final Points", color_continuous_scale=["#FEF08A", "#16A34A"],
    hover_data=["Title Probability %", "Top Four Probability %", "Relegation Probability %"],
    text="Expected Final Points",
)
chart_layout(fig, 520, legend=False, left=190, right=70)
fig.update_layout(coloraxis_showscale=False)
fig.update_traces(texttemplate="%{text:.1f}", textposition="outside")
st.plotly_chart(fig, width="stretch")

section(
    f"Team-wise race snapshot - matchday {matchday}",
    "Title, top-four and relegation probability with expected final points for every club.",
)
show_table(
    snapshot[["team_name", "expected_points", "title_pct", "top4_pct", "relegation_pct"]].reset_index(drop=True),
    f"sim_{league}_{season}_md{matchday}",
    height=520,
)
