"""Title Race & Relegation Race: Monte Carlo season projections across matchdays."""

import pandas as pd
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

league_choice = st.selectbox("Choose competition", ["All Competitions", "Bundesliga 1", "Bundesliga 2"], key="tr_league")
league = {"All Competitions": "ALL", "Bundesliga 1": "bl1", "Bundesliga 2": "bl2"}[league_choice]
if f["league"] != "ALL" and league == "ALL":
    league = f["league"]

scope_options = options.loc[options["league_shortcut"] == league] if league != "ALL" else options
seasons = sorted(scope_options["season_start_year"].unique(), reverse=True)
season_choice = st.selectbox("Choose season", ["All Seasons"] + [format_season(y) for y in seasons], key="tr_season")
season = "ALL" if season_choice == "All Seasons" else int(season_choice.split("/")[0])

season_mask = pd.Series(True, index=options.index)
if league != "ALL":
    season_mask &= options["league_shortcut"] == league
if season != "ALL":
    season_mask &= options["season_start_year"] == season
season_scope = options[season_mask]
md_min = int(season_scope["cutoffs"].min()) if not season_scope.empty else 1
md_max = int(season_scope["cutoffs"].max()) if not season_scope.empty else 34
initial_md = min(int(f["matchday"]), md_max) if f["matchday"] != "ALL" else md_max
initial_md = max(initial_md, md_min)
md_options = ["All Matchdays"] + list(range(md_min, md_max + 1))
default_md = int(initial_md) if int(initial_md) in md_options else "All Matchdays"
md_choice = st.selectbox("Cut-off matchday", md_options, index=md_options.index(default_md), key="tr_slider", on_change=lambda: sync_matchday_to_sidebar("tr_slider"))
matchday = md_max if md_choice == "All Matchdays" else int(md_choice)
team_scope_note(f, "full race visible; the selected club is highlighted")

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
    st.info("No simulation snapshot exists for this cut-off.")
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

for (lg, yr), grp in sim.groupby(["league_shortcut", "season_start_year"], sort=True):
    lg_label = "Bundesliga 1" if lg == "bl1" else "Bundesliga 2"
    snap = grp.sort_values(["title_pct", "top4_pct", "expected_points"], ascending=False)
    fav = snap.iloc[0]
    k1, k2, k3, k4 = st.columns(4)
    k1.metric(f"{lg_label} {format_season(yr)} Title Favourite", fav["team_name"])
    k2.metric("Title Probability", f"{float(fav['title_pct']):.1f}%")
    k3.metric("Cut-off Matchday", int(matchday))
    k4.metric("Simulations", f"{int(fav['n_sims']):,}")

    section(
        f"{lg_label} - {format_season(yr)} - Race snapshot (after matchday {matchday})",
        "Who is most likely to win title / finish top-4 / face relegation at this cut-off, shown as a table.",
    )
    show_table(
        snap[["team_name", "expected_points", "title_pct", "top4_pct", "relegation_pct"]].reset_index(drop=True),
        f"race_snapshot_{lg}_{yr}_md{matchday}",
        height=520,
    )

    top = snap.head(10).sort_values("title_pct", ascending=True)
    fig = go.Figure()
    fig.add_trace(go.Bar(y=top["team_name"], x=top["title_pct"], orientation="h", name="Title %", marker_color="#16A34A", text=top["title_pct"].round(1), textposition="outside"))
    fig.add_trace(go.Bar(y=top["team_name"], x=top["top4_pct"], orientation="h", name="Top 4 %", marker_color="#2563EB", text=top["top4_pct"].round(1), textposition="outside"))
    fig.add_trace(go.Bar(y=top["team_name"], x=top["relegation_pct"], orientation="h", name="Relegation %", marker_color="#DC2626", text=top["relegation_pct"].round(1), textposition="outside"))
    fig.update_layout(barmode="group", height=520, margin=dict(l=170, r=50, t=30, b=40), legend=dict(orientation="h", y=1.08, x=0), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    fig.update_xaxes(title="Probability (%)", range=[0, max(100, float(top[["title_pct","top4_pct","relegation_pct"]].max().max()) * 1.15)], gridcolor="#E2E8F0")
    fig.update_yaxes(title="Club", gridcolor="#E2E8F0")
    st.plotly_chart(fig, width="stretch")

    t_grp = trend[(trend["league_shortcut"] == lg) & (trend["season_start_year"] == yr)]
    focus_options = sorted(t_grp["team_name"].unique().tolist())
    default_focus = snap.head(6)["team_name"].tolist()
    if f.get("team_id") is not None and f["team_name"] in focus_options and f["team_name"] not in default_focus:
        default_focus = default_focus[:5] + [f["team_name"]]
    metric_label = st.selectbox("Trend metric", ["All Metrics", "Title Probability %", "Top Four Probability %", "Relegation Probability %"], key=f"tr_metric_{lg}_{yr}")
    focus = st.multiselect("Teams to show in trend chart", ["All Clubs"] + focus_options, default=default_focus, key=f"tr_focus_{lg}_{yr}")
    selected_teams = focus_options if "All Clubs" in focus else focus
    trend_view = polish(t_grp[t_grp["team_name"].isin(selected_teams)])
    section(f"{lg_label} {format_season(yr)} - Probability trend across matchdays ({metric_label})", "Line trend filtered to selected teams so it stays readable.")
    if not trend_view.empty:
        metrics_to_show = ["Title Probability %", "Top Four Probability %", "Relegation Probability %"] if metric_label == "All Metrics" else [metric_label]
        for metric in metrics_to_show:
            fig = px.line(trend_view, x="Matchday", y=metric, color="Club", markers=True, hover_data=["Expected Final Points"])
            chart_layout(fig, 400, top=70)
            fig.update_yaxes(title="Probability (%)", rangemode="tozero")
            fig.update_xaxes(dtick=2, title="Matchday")
            st.plotly_chart(fig, width="stretch")

    points_view = polish(snap).sort_values("Expected Final Points", ascending=True)
    section(f"{lg_label} {format_season(yr)} - Expected final points", f"Mean simulated final points after matchday {matchday} (10,000 simulations).")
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
    st.divider()
