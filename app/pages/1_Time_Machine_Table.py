"""Time Machine Table: rebuild the standings as of any matchday from finished matches."""

import plotly.express as px
import streamlit as st

from db import query
from ui import (
    chart_layout, format_season, guard, polish, section, setup, show_table,
    sync_matchday_to_sidebar, team_scope_note,
)


f = setup(
    "Time Machine Table",
    "Reconstruct the exact league standings at any matchday directly from finished match results.",
)

league_options = {"All Competitions": "ALL", "Bundesliga 1": "bl1", "Bundesliga 2": "bl2"}
default_league = "All Competitions" if f["league"] == "ALL" else ("Bundesliga 1" if f["league"] == "bl1" else "Bundesliga 2")
chosen = st.selectbox("Choose competition", list(league_options.keys()), index=list(league_options.keys()).index(default_league), key="tm_league")
league = league_options[chosen]
league_label = chosen

season_options = ["All Seasons"] + list(range(2025, 2009, -1))
default_season = "All Seasons" if f["season"] == "ALL" else int(f["season"])
season_choice = st.selectbox("Choose season", season_options, index=season_options.index(default_season), format_func=lambda x: x if x == "All Seasons" else format_season(x), key="tm_season")
season = "ALL" if season_choice == "All Seasons" else int(season_choice)
season_label = "All Seasons" if season == "ALL" else format_season(season)

matchday_options = ["All Matchdays"] + list(range(1, 35))
default_md = int(f["matchday"]) if f["matchday"] != "ALL" else "All Matchdays"
matchday_choice = st.selectbox("Cut-off matchday", matchday_options, index=matchday_options.index(default_md) if default_md in matchday_options else 0, key="tm_slider", on_change=lambda: sync_matchday_to_sidebar("tm_slider"))
matchday = 34 if matchday_choice == "All Matchdays" else int(matchday_choice)
team_scope_note(f, "full standings remain visible; the selected club is highlighted")

league_filter = "TRUE" if league == "ALL" else "tm.league_shortcut = :league"
season_filter = "TRUE" if season == "ALL" else "tm.season_start_year = :season"
params = {"matchday": int(matchday)}
if league != "ALL": params["league"] = league
if season != "ALL": params["season"] = int(season)

table = query(f"""
    WITH per_team AS (
        SELECT tm.team_id, tm.match_id, tm.kickoff_utc, tm.result,
               tm.goals_scored, tm.goals_conceded,
               CASE WHEN tm.result = 'WIN' THEN 3
                    WHEN tm.result = 'DRAW' THEN 1 ELSE 0 END AS pts
        FROM bundesliga.fact_team_match tm
        WHERE {league_filter}
          AND {season_filter}
          AND tm.matchday <= :matchday
    ),
    totals AS (
        SELECT team_id,
               COUNT(*)::int AS played,
               COUNT(*) FILTER (WHERE result = 'WIN')::int AS won,
               COUNT(*) FILTER (WHERE result = 'DRAW')::int AS drawn,
               COUNT(*) FILTER (WHERE result = 'LOSS')::int AS lost,
               SUM(goals_scored)::int AS goals_for,
               SUM(goals_conceded)::int AS goals_against,
               (SUM(goals_scored) - SUM(goals_conceded))::int AS goal_diff,
               SUM(pts)::int AS points
        FROM per_team
        GROUP BY team_id
    ),
    form AS (
        SELECT team_id,
               ARRAY_TO_STRING(
                   (ARRAY_AGG(result ORDER BY kickoff_utc DESC, match_id DESC))[1:5],
                   ''
               ) AS form_last5
        FROM per_team
        GROUP BY team_id
    )
    SELECT ROW_NUMBER() OVER (
               ORDER BY t.points DESC, t.goal_diff DESC, t.goals_for DESC, dt.team_name
           )::int AS position,
           dt.team_name, t.played, t.won, t.drawn, t.lost,
           t.goals_for, t.goals_against, t.goal_diff, t.points,
           fo.form_last5
    FROM totals t
    JOIN form fo USING (team_id)
    JOIN bundesliga.dim_team dt ON dt.team_id = t.team_id
    ORDER BY position
""", params)
guard(table)

section(
    f"{league_label} - {season_label} - after matchday {matchday}",
    "Standings, goal difference and recent form computed live from the match warehouse",
)
if table.empty:
    st.info("No matches found for this combination.")
else:
    k1, k2, k3, k4 = st.columns(4)
    leader = table.iloc[0]
    k1.metric("Leading Club", leader["team_name"], delta=f"{int(leader['points'])} points")
    k2.metric("Matches Played", f"{int(table['played'].iloc[0])} per club")
    k3.metric("Goals Scored", f"{int(table['goals_for'].sum()):,}")
    k4.metric("Average Goals Per Match", f"{table['goals_for'].sum() / max(table['played'].sum(), 1):.2f}")

    show_table(table, f"table_{league}_{season}_md{matchday}", height=560)

    data = polish(table)
    ordered = data.sort_values("Points", ascending=True)
    fig = px.bar(
        ordered, x="Points", y="Club", orientation="h",
        color="Goal Difference", color_continuous_scale=["#FCA5A5", "#E2E8F0", "#4ADE80"],
        text="Points", hover_data=["Played", "Wins", "Draws", "Losses", "Goals For", "Goals Against"],
    )
    chart_layout(fig, 520, legend=False, left=190, right=60)
    fig.update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False)
    fig.update_traces(textposition="outside", textfont=dict(size=10))
    st.plotly_chart(fig, width="stretch")

    section("Results breakdown by club", "Wins, draws and losses stacked for every club at this cut-off")
    wdl = polish(table).sort_values("Points", ascending=False)
    wdl_melted = wdl.melt(
        id_vars="Club", value_vars=["Wins", "Draws", "Losses"],
        var_name="Outcome", value_name="Matches",
    )
    fig = px.bar(
        wdl_melted, x="Club", y="Matches", color="Outcome", barmode="stack",
        color_discrete_map={"Wins": "#16A34A", "Draws": "#94A3B8", "Losses": "#EF4444"},
    )
    chart_layout(fig, 460, x_angle=-45, bottom=120, left=56)
    st.plotly_chart(fig, width="stretch")
