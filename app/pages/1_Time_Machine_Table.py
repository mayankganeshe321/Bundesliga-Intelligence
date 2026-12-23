import plotly.express as px
import streamlit as st

from db import query
from ui import guard, section, setup, show_table


f = setup(
    "Time Machine Table",
    "Rebuild the league table at any historical matchday directly from finished match rows — no stored snapshots.",
)

league = f["league"] if f["league"] != "ALL" else st.selectbox("Competition", ["bl1", "bl2"])
season = f["season"] if f["season"] != "ALL" else st.selectbox(
    "Season", list(range(2025, 2009, -1))
)
matchday = st.slider(
    "Cut-off matchday", 1, 34,
    int(f["matchday"]) if f["matchday"] != "ALL" else 34,
)

table = query("""
    WITH per_team AS (
        SELECT tm.team_id, tm.match_id, tm.kickoff_utc, tm.result,
               tm.goals_scored, tm.goals_conceded,
               CASE WHEN tm.result = 'WIN' THEN 3
                    WHEN tm.result = 'DRAW' THEN 1 ELSE 0 END AS pts
        FROM bundesliga.fact_team_match tm
        WHERE tm.league_shortcut = :league
          AND tm.season_start_year = :season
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
""", {"league": league, "season": int(season), "matchday": int(matchday)})
guard(table)

section(
    f"{league.upper()} {season} — table after matchday {matchday}",
    "Points, goal difference and recent form (newest first) computed on the fly from PostgreSQL",
)
if table.empty:
    st.info("No matches found for this combination.")
else:
    show_table(table, f"table_{league}_{season}_md{matchday}", height=560)
    fig = px.bar(
        table.sort_values("points", ascending=True),
        x="points", y="team_name", orientation="h",
        color="goal_diff", color_continuous_scale=["#FCA5A5", "#E2E8F0", "#4ADE80"],
        text="points",
    )
    fig.update_layout(
        height=520, yaxis={"categoryorder": "total ascending"},
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=8, b=8), font=dict(color="#334155", size=11),
        coloraxis_showscale=False,
    )
    fig.update_traces(textposition="outside")
    fig.update_xaxes(gridcolor="#E2E8F0", title="Points")
    st.plotly_chart(fig, use_container_width=True)
