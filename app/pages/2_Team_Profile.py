import plotly.express as px
import streamlit as st

from db import query
from ui import guard, section, setup, show_table


f = setup(
    "Team Profile",
    "Club-level Elo history, season-by-season performance, scoring timing and top marksmen.",
)

teams = query("SELECT team_id, team_name FROM bundesliga.dim_team ORDER BY team_name")
guard(teams)
if f["team_id"] is not None:
    team_id = int(f["team_id"])
    team_name = f["team_name"]
else:
    team_name = st.selectbox("Select club", teams["team_name"].tolist())
    team_id = int(teams.loc[teams["team_name"] == team_name, "team_id"].iloc[0])

elo = query("""
    SELECT fm.kickoff_utc::date AS match_date, fm.season_start_year,
           fm.league_shortcut, er.rating_after AS elo,
           er.rating_change
    FROM bundesliga.elo_rating er
    JOIN bundesliga.fact_match fm ON fm.match_id = er.match_id
    WHERE er.team_id = :team_id
    ORDER BY fm.kickoff_utc, fm.match_id
""", {"team_id": team_id})
guard(elo)

if elo.empty:
    st.info("No Elo history available for this club.")
else:
    current = float(elo["elo"].iloc[-1])
    peak = float(elo["elo"].max())
    k1, k2, k3 = st.columns(3)
    k1.metric("Latest Elo", f"{current:.1f}")
    k2.metric("Peak Elo", f"{peak:.1f}")
    k3.metric("Rating transitions", f"{len(elo):,}")

    section("Elo trajectory", "Every match updates the rating after kickoff, with zero-sum transfers")
    fig = px.line(
        elo, x="match_date", y="elo", color="league_shortcut",
        hover_data=["season_start_year", "rating_change"],
    )
    fig.update_traces(line_width=2)
    fig.update_layout(
        height=360, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=8, b=8), font=dict(color="#334155", size=11),
        legend=dict(orientation="h", y=1.02, x=0),
    )
    fig.update_yaxes(gridcolor="#E2E8F0", title="Elo rating")
    fig.update_xaxes(gridcolor="#E2E8F0", title="Match date")
    st.plotly_chart(fig, use_container_width=True)

season_table = query("""
    SELECT fm.league_shortcut, fm.season_start_year,
           COUNT(*)::int AS matches,
           COUNT(*) FILTER (
               WHERE (fm.home_team_id = :team_id AND fm.home_goals_ft > fm.away_goals_ft)
                  OR (fm.away_team_id = :team_id AND fm.away_goals_ft > fm.home_goals_ft)
           )::int AS wins,
           COUNT(*) FILTER (WHERE fm.home_goals_ft = fm.away_goals_ft)::int AS draws,
           COUNT(*) FILTER (
               WHERE (fm.home_team_id = :team_id AND fm.home_goals_ft < fm.away_goals_ft)
                  OR (fm.away_team_id = :team_id AND fm.away_goals_ft < fm.home_goals_ft)
           )::int AS losses,
           SUM(CASE WHEN fm.home_team_id = :team_id THEN fm.home_goals_ft
                    ELSE fm.away_goals_ft END)::int AS goals_for,
           SUM(CASE WHEN fm.home_team_id = :team_id THEN fm.away_goals_ft
                    ELSE fm.home_goals_ft END)::int AS goals_against,
           SUM(CASE
                 WHEN (fm.home_team_id = :team_id AND fm.home_goals_ft > fm.away_goals_ft)
                   OR (fm.away_team_id = :team_id AND fm.away_goals_ft > fm.home_goals_ft) THEN 3
                 WHEN fm.home_goals_ft = fm.away_goals_ft THEN 1 ELSE 0 END)::int AS points,
           ROUND(AVG(er.rating_after), 1) AS avg_elo
    FROM bundesliga.fact_match fm
    LEFT JOIN bundesliga.elo_rating er
      ON er.match_id = fm.match_id AND er.team_id = :team_id
    WHERE fm.is_finished
      AND (fm.home_team_id = :team_id OR fm.away_team_id = :team_id)
    GROUP BY fm.league_shortcut, fm.season_start_year
    ORDER BY fm.season_start_year DESC, fm.league_shortcut
""", {"team_id": team_id})
guard(season_table)
section("Season record", "Points rebuilt from full-time scores and average post-match Elo")
show_table(season_table, f"team_{team_id}_seasons", height=360)

home_away = query("""
    SELECT match_role,
           COUNT(*)::int AS matches,
           COUNT(*) FILTER (WHERE result = 'WIN')::int AS wins,
           COUNT(*) FILTER (WHERE result = 'DRAW')::int AS draws,
           COUNT(*) FILTER (WHERE result = 'LOSS')::int AS losses,
           SUM(points)::int AS points,
           ROUND(AVG(goals_scored), 2) AS goals_per_match,
           ROUND(AVG(goals_conceded), 2) AS goals_conceded_per_match
    FROM bundesliga.fact_team_match
    WHERE team_id = :team_id AND result <> 'UNKNOWN'
    GROUP BY match_role
    ORDER BY match_role
""", {"team_id": team_id})
guard(home_away)
section("Home vs away record", "Results and scoring rates split by match role")
show_table(home_away, f"team_{team_id}_home_away", height=190)

recent = query("""
    SELECT tm.kickoff_utc::date AS match_date,
           tm.league_shortcut,
           tm.matchday,
           opponent.team_name AS opponent,
           tm.match_role,
           tm.goals_scored || ' - ' || tm.goals_conceded AS score,
           tm.result,
           tm.points
    FROM bundesliga.fact_team_match tm
    JOIN bundesliga.dim_team opponent ON opponent.team_id = tm.opponent_team_id
    WHERE tm.team_id = :team_id AND tm.result <> 'UNKNOWN'
    ORDER BY tm.kickoff_utc DESC, tm.match_id DESC
    LIMIT 10
""", {"team_id": team_id})
guard(recent)
section("Last 10 results", "Most recent finished matches across both competitions")
show_table(recent, f"team_{team_id}_last_10", height=360)

minute_buckets = query("""
    SELECT ((COALESCE(g.minute, 0) / 15) * 15) AS minute_bucket,
           COUNT(*) FILTER (WHERE g.scoring_team_id = :team_id) AS team_goals,
           COUNT(*) FILTER (WHERE g.scoring_team_id IS DISTINCT FROM :team_id) AS opponent_goals,
           COUNT(*) FILTER (WHERE g.is_penalty AND g.scoring_team_id = :team_id) AS penalties
    FROM bundesliga.fact_goal g
    JOIN bundesliga.fact_match fm ON fm.match_id = g.match_id
    WHERE fm.is_finished
      AND (fm.home_team_id = :team_id OR fm.away_team_id = :team_id)
    GROUP BY 1
    ORDER BY 1
""", {"team_id": team_id})
guard(minute_buckets)
section("Scoring by 15-minute interval", "Goals scored and conceded by the club across the match clock")
if not minute_buckets.empty:
    melted = minute_buckets.melt(
        id_vars="minute_bucket",
        value_vars=["team_goals", "opponent_goals"],
        var_name="side", value_name="goals",
    )
    fig = px.bar(
        melted, x="minute_bucket", y="goals", color="side", barmode="group",
        color_discrete_map={"team_goals": "#16A34A", "opponent_goals": "#EF4444"},
    )
    fig.update_layout(
        height=320, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=8, b=8), font=dict(color="#334155", size=11),
        legend=dict(orientation="h", y=1.02, x=0),
    )
    fig.update_xaxes(gridcolor="#E2E8F0", title="Minute bucket")
    fig.update_yaxes(gridcolor="#E2E8F0", title="Goals")
    st.plotly_chart(fig, use_container_width=True)

scorers = query("""
    SELECT COALESCE(g.scorer_name, 'Unknown') AS scorer,
           COUNT(*)::int AS goals,
           COUNT(*) FILTER (WHERE g.is_penalty)::int AS penalties,
           COUNT(*) FILTER (WHERE g.is_own_goal)::int AS own_goals,
           MIN(fm.season_start_year) AS first_season,
           MAX(fm.season_start_year) AS last_season
    FROM bundesliga.fact_goal g
    JOIN bundesliga.fact_match fm ON fm.match_id = g.match_id
    WHERE g.scoring_team_id = :team_id
    GROUP BY 1
    ORDER BY goals DESC, scorer
    LIMIT 15
""", {"team_id": team_id})
guard(scorers)
section("Club top scorers", "Goals attributed to the club in fact_goal")
show_table(scorers, f"team_{team_id}_scorers", height=340)
