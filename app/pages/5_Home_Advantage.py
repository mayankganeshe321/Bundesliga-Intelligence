import plotly.express as px
import streamlit as st

from db import query
from ui import guard, section, setup, show_table, where_clause


f = setup(
    "Home Advantage Lab",
    "Home/draw/away splits, the 2020/21 empty-stadium natural experiment, 15-minute goal waves and attendance effects.",
)

where, params = where_clause(f)

splits = query(f"""
    SELECT fm.season_start_year,
           COUNT(*)::int AS matches,
           ROUND(100.0 * COUNT(*) FILTER (WHERE fm.home_goals_ft > fm.away_goals_ft) / COUNT(*), 2) AS home_win_pct,
           ROUND(100.0 * COUNT(*) FILTER (WHERE fm.home_goals_ft = fm.away_goals_ft) / COUNT(*), 2) AS draw_pct,
           ROUND(100.0 * COUNT(*) FILTER (WHERE fm.home_goals_ft < fm.away_goals_ft) / COUNT(*), 2) AS away_win_pct,
           ROUND(AVG(fm.home_goals_ft + fm.away_goals_ft), 2) AS goals_per_match,
           ROUND(AVG(fm.attendance))::int AS avg_attendance
    FROM bundesliga.fact_match fm
    WHERE fm.is_finished AND {where}
    GROUP BY fm.season_start_year
    ORDER BY fm.season_start_year
""", params)
guard(splits)

section("Home advantage over time", "Share of home wins, draws and away wins by season")
if not splits.empty:
    fig = px.line(
        splits, x="season_start_year",
        y=["home_win_pct", "draw_pct", "away_win_pct"],
        markers=True,
        color_discrete_map={
            "home_win_pct": "#16A34A", "draw_pct": "#64748B", "away_win_pct": "#EF4444",
        },
    )
    fig.add_vline(x=2020, line_dash="dash", line_color="#DC2626",
                  annotation_text="COVID 2020/21", annotation_position="top right")
    fig.update_layout(
        height=380, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=8, b=8), font=dict(color="#334155", size=11),
        legend=dict(orientation="h", y=1.02, x=0),
    )
    fig.update_xaxes(gridcolor="#E2E8F0", title="Season start year")
    fig.update_yaxes(gridcolor="#E2E8F0", title="Share of matches (%)")
    st.plotly_chart(fig, use_container_width=True)
    show_table(splits, "home_advantage_by_season", height=320)

section("Empty-stadium comparison (bl1)", "2019/20 vs 2020/21 vs 2021/22 home advantage and attendance")
covid = query("""
    SELECT season_start_year,
           COUNT(*)::int AS matches,
           ROUND(AVG(attendance))::int AS avg_attendance,
           ROUND(AVG(home_goals_ft + away_goals_ft), 2) AS goals_per_match,
           ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft > away_goals_ft) / COUNT(*), 2) AS home_win_pct,
           ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft = away_goals_ft) / COUNT(*), 2) AS draw_pct,
           ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft < away_goals_ft) / COUNT(*), 2) AS away_win_pct
    FROM bundesliga.fact_match
    WHERE league_shortcut = 'bl1' AND is_finished
      AND season_start_year BETWEEN 2019 AND 2021
    GROUP BY season_start_year
    ORDER BY season_start_year
""")
guard(covid)
show_table(covid, "covid_home_advantage")

section(
    "Attendance cohort comparison",
    "The 2020/21 empty-or-unknown attendance group against adjacent Bundesliga seasons",
)
attendance_cohorts = query("""
    WITH cohorts AS (
        SELECT CASE
                   WHEN season_start_year = 2020
                     AND (attendance = 0 OR attendance IS NULL)
                       THEN '2020/21 · empty or unknown'
                   WHEN season_start_year = 2019 THEN '2019/20 · previous season'
                   WHEN season_start_year = 2021 THEN '2021/22 · following season'
               END AS cohort,
               home_goals_ft, away_goals_ft
        FROM bundesliga.fact_match
        WHERE league_shortcut = 'bl1' AND is_finished
          AND season_start_year BETWEEN 2019 AND 2021
          AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
          AND (season_start_year <> 2020 OR attendance = 0 OR attendance IS NULL)
    )
    SELECT cohort, COUNT(*)::int AS matches,
           ROUND(100.0 * COUNT(*) FILTER (
               WHERE home_goals_ft > away_goals_ft
           ) / COUNT(*), 2) AS home_win_pct,
           ROUND(100.0 * COUNT(*) FILTER (
               WHERE home_goals_ft = away_goals_ft
           ) / COUNT(*), 2) AS draw_pct,
           ROUND(100.0 * COUNT(*) FILTER (
               WHERE home_goals_ft < away_goals_ft
           ) / COUNT(*), 2) AS away_win_pct
    FROM cohorts
    GROUP BY cohort
    ORDER BY cohort
""")
guard(attendance_cohorts)
show_table(attendance_cohorts, "attendance_cohorts")

section("Goals by 15-minute interval", "Home vs away goals from fact_goal score progression")
buckets = query(f"""
    SELECT ((COALESCE(g.minute, 0) / 15) * 15) AS minute_bucket,
           COUNT(*) FILTER (
               WHERE ((g.scoring_team_id = fm.home_team_id) <> g.is_own_goal)
           )::int AS home_goals,
           COUNT(*) FILTER (
               WHERE NOT ((g.scoring_team_id = fm.home_team_id) <> g.is_own_goal)
           )::int AS away_goals
    FROM bundesliga.fact_goal g
    JOIN bundesliga.fact_match fm ON fm.match_id = g.match_id
    WHERE fm.is_finished AND g.scoring_team_id IS NOT NULL AND ({where})
    GROUP BY 1
    ORDER BY 1
""", params)
guard(buckets)
if not buckets.empty:
    melted = buckets.melt(
        id_vars="minute_bucket", value_vars=["home_goals", "away_goals"],
        var_name="side", value_name="goals",
    )
    fig = px.bar(
        melted, x="minute_bucket", y="goals", color="side", barmode="group",
        color_discrete_map={"home_goals": "#16A34A", "away_goals": "#EF4444"},
    )
    fig.update_layout(
        height=320, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=8, b=8), font=dict(color="#334155", size=11),
        legend=dict(orientation="h", y=1.02, x=0),
    )
    fig.update_xaxes(gridcolor="#E2E8F0", title="Minute bucket")
    fig.update_yaxes(gridcolor="#E2E8F0", title="Goals")
    st.plotly_chart(fig, use_container_width=True)

section("Stadium attendance and home performance", "Venues with at least 20 recorded matches")
stadiums = query(f"""
    SELECT dv.stadium, dv.city, fm.league_shortcut,
           COUNT(*)::int AS matches,
           ROUND(AVG(fm.attendance))::int AS avg_attendance,
           ROUND(100.0 * COUNT(*) FILTER (WHERE fm.home_goals_ft > fm.away_goals_ft) / COUNT(*), 2) AS home_win_pct,
           ROUND(AVG(fm.home_goals_ft - fm.away_goals_ft), 2) AS avg_home_goal_diff
    FROM bundesliga.fact_match fm
    JOIN bundesliga.dim_venue dv ON dv.venue_id = fm.venue_id
    WHERE fm.is_finished AND fm.attendance IS NOT NULL AND {where}
    GROUP BY dv.stadium, dv.city, fm.league_shortcut
    HAVING COUNT(*) >= 20
    ORDER BY avg_attendance DESC
    LIMIT 25
""", params)
guard(stadiums)
show_table(stadiums, "stadium_attendance", height=380)
