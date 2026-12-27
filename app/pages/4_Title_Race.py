"""Title Race & Relegation Race: Monte Carlo season projections across matchdays."""

import pandas as pd
import plotly.express as px
import streamlit as st

from db import query
from ui import (
    chart_layout, format_season, guard, polish, section, setup, show_table,
    sync_matchday_to_sidebar,
)


f = setup(
    "Title Race & Relegation Race",
    "10,000 Monte Carlo simulations (vectorized Poisson goals + Elo) show title, top-4 and relegation probabilities after every matchday.",
    badge="10,000 RUNS - MONTE CARLO",
)

season_rows = query("SELECT DISTINCT season_start_year FROM bundesliga.fact_match ORDER BY season_start_year DESC")
guard(season_rows)
all_seasons = [int(y) for y in season_rows["season_start_year"].tolist()]

league_choice = st.selectbox("Choose competition", ["All Competitions", "Bundesliga 1", "Bundesliga 2"], key="tr_league")
league = {"All Competitions": "ALL", "Bundesliga 1": "bl1", "Bundesliga 2": "bl2"}[league_choice]
season_choice = st.selectbox("Choose season", ["All Seasons"] + [format_season(y) for y in all_seasons], key="tr_season")
season = "ALL" if season_choice == "All Seasons" else int(season_choice.split("/")[0])
md_options = ["All Matchdays"] + list(range(1, 35))
default_md = min(int(f["matchday"]), 34) if f["matchday"] != "ALL" else "All Matchdays"
md_choice = st.selectbox(
    "Cut-off matchday", md_options,
    index=md_options.index(default_md) if default_md in md_options else 0,
    key="tr_slider", on_change=lambda: sync_matchday_to_sidebar("tr_slider"),
)
matchday = 34 if md_choice == "All Matchdays" else int(md_choice)

league_where = "TRUE" if league == "ALL" else "sr.league_shortcut = :league"
season_where = "TRUE" if season == "ALL" else "sr.season_start_year = :season"
sim_params = {"matchday": int(matchday)}
if league != "ALL": sim_params["league"] = league
if season != "ALL": sim_params["season"] = int(season)

sim = query(f"""
    SELECT sr.league_shortcut, sr.season_start_year, sr.as_of_matchday,
           dt.team_name, dt.team_id, sr.expected_points,
           ROUND((sr.p_title * 100)::numeric, 2) AS title_pct,
           ROUND((sr.p_top4 * 100)::numeric, 2) AS top4_pct,
           ROUND((sr.p_relegation * 100)::numeric, 2) AS relegation_pct,
           sr.n_sims, sr.run_at
    FROM bundesliga.sim_results sr
    JOIN bundesliga.dim_team dt ON dt.team_id = sr.team_id
    WHERE {league_where} AND {season_where} AND sr.as_of_matchday = :matchday
    ORDER BY sr.league_shortcut, sr.season_start_year, sr.p_title DESC
""", sim_params)
guard(sim)
if sim.empty:
    st.info("No simulation snapshot exists for this competition/season/cut-off. Simulations are available for the latest simulated seasons.")
    st.stop()

trend = query(f"""
    SELECT sr.league_shortcut, sr.season_start_year, sr.as_of_matchday,
           dt.team_name, sr.expected_points,
           ROUND((sr.p_title * 100)::numeric, 2) AS title_pct,
           ROUND((sr.p_top4 * 100)::numeric, 2) AS top4_pct,
           ROUND((sr.p_relegation * 100)::numeric, 2) AS relegation_pct,
           sr.n_sims
    FROM bundesliga.sim_results sr
    JOIN bundesliga.dim_team dt ON dt.team_id = sr.team_id
    WHERE {league_where} AND {season_where}
    ORDER BY sr.league_shortcut, sr.season_start_year, sr.as_of_matchday
""", {k: v for k, v in sim_params.items() if k != "matchday"})
guard(trend)

league_label_map = {"bl1": "Bundesliga 1", "bl2": "Bundesliga 2"}
sim["Race"] = sim.apply(
    lambda r: f"{league_label_map[r['league_shortcut']]} - {format_season(int(r['season_start_year']))} - Race snapshot (after matchday {int(matchday)})",
    axis=1,
)
trend["Race"] = trend.apply(
    lambda r: f"{league_label_map[r['league_shortcut']]} - {format_season(int(r['season_start_year']))}",
    axis=1,
)

races = sim[["Race"]].drop_duplicates()["Race"].tolist()
fav = sim.sort_values(["title_pct", "top4_pct", "expected_points"], ascending=False).iloc[0]
k1, k2, k3, k4 = st.columns(4)
k1.metric("Races In View", len(races))
k2.metric("Title Favourite", fav["team_name"])
k3.metric("Title Probability", f"{float(fav['title_pct']):.1f}%")
k4.metric("Cut-off Matchday", int(matchday))

snapshot_title = races[0] if len(races) == 1 else f"Race snapshot (after matchday {int(matchday)})"
section(snapshot_title, "Who is most likely to win title / finish top-4 / face relegation at this cut-off, shown once as a table.")
show_table(
    sim[["Race", "team_name", "expected_points", "title_pct", "top4_pct", "relegation_pct"]].reset_index(drop=True),
    f"race_snapshot_{league}_{season}_md{matchday}",
    height=max(520, 32 * len(sim) + 80),
)

metric_label = st.selectbox("Trend metric", ["All Metrics", "Title Probability %", "Top Four Probability %", "Relegation Probability %"], key="tr_metric")
focus_options = sorted(trend["team_name"].unique().tolist())
default_focus = sim.sort_values(["title_pct", "top4_pct"], ascending=False).head(6)["team_name"].tolist()
focus = st.multiselect("Teams to show in trend chart", ["All Clubs"] + focus_options, default=default_focus, key="tr_focus")
selected_teams = focus_options if "All Clubs" in focus else focus
trend_view = polish(trend[trend["team_name"].isin(selected_teams)])
section(f"Probability trend across matchdays ({metric_label})", "Line trend shown once across the selected races and teams.")
if not trend_view.empty:
    metrics_to_show = ["Title Probability %", "Top Four Probability %", "Relegation Probability %"] if metric_label == "All Metrics" else [metric_label]
    for metric in metrics_to_show:
        fig = px.line(
            trend_view, x="Matchday", y=metric, color="Club", markers=True,
            line_dash="Race", hover_data=["Race", "Expected Final Points"],
            title=metric,
        )
        chart_layout(fig, 440, top=62, bottom=112)
        fig.update_layout(
            title=dict(font=dict(size=16, color="#0F172A"), x=0),
            legend=dict(
                orientation="h",
                y=-0.30,
                x=0,
                font=dict(size=10),
                bgcolor="rgba(255,255,255,0)",
            ),
            hovermode="x unified",
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
            margin=dict(l=28, r=28, t=62, b=112),
        )
        fig.update_traces(
            mode="lines+markers",
            line_width=3,
            marker_size=7,
            marker_line_width=1,
            marker_line_color="white",
            text=None,
        )
        fig.update_yaxes(
            title="Probability (%)",
            range=[0, 100],
            dtick=20,
            gridcolor="#E2E8F0",
            zerolinecolor="#CBD5E1",
            tickformat=".0f",
            ticksuffix="%",
        )
        fig.update_xaxes(
            dtick=2,
            title="Matchday",
            range=[1, 34],
            gridcolor="#F1F5F9",
            zeroline=False,
        )
        fig.update_layout(hoverlabel=dict(bgcolor="#0F172A", font=dict(color="white", size=11)))
        st.plotly_chart(fig, width="stretch")

points_view = polish(sim).sort_values(["Race", "Expected Final Points"], ascending=True)
section("Expected final points", f"Mean simulated final points after matchday {int(matchday)} (10,000 simulations), shown once.")
fig = px.bar(
    points_view, x="Expected Final Points", y="Club", orientation="h",
    color="Race", barmode="group",
    hover_data=["Race", "Title Probability %", "Top Four Probability %", "Relegation Probability %"],
    text="Expected Final Points",
)
chart_layout(fig, max(560, 30 * len(points_view) + 120), left=190, right=70)
fig.update_traces(texttemplate="%{text:.1f}", textposition="outside")
st.plotly_chart(fig, width="stretch")
