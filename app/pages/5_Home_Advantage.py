"""Home Advantage Lab: home, draw and away shares with the 2020/21 empty-stadium experiment."""

import plotly.express as px
import streamlit as st

from db import query
from ui import (
    chart_layout, format_season, guard, polish, section, setup, show_table,
    team_choices,
)


f = setup(
    "Home Advantage Lab",
    "How much home advantage is worth in German football, and what happened when stadiums stood empty in 2020/21.",
)

teams = query("SELECT team_id, team_name FROM bundesliga.dim_team ORDER BY team_name")
guard(teams)
canonical = team_choices(teams)
club_choice = st.selectbox("Club", ["All Clubs"] + sorted(canonical), key="ha_club")
club_id = None if club_choice == "All Clubs" else int(canonical[club_choice])
season_rows = query("SELECT DISTINCT season_start_year FROM bundesliga.fact_match ORDER BY season_start_year DESC")
guard(season_rows)
season_options = ["All Seasons"] + [format_season(int(y)) for y in season_rows["season_start_year"].tolist()]
season_choice = st.selectbox("Season", season_options, key="ha_season")
page_season = None if season_choice == "All Seasons" else int(season_choice.split("/")[0])

conditions = ["TRUE"]
params = {}
if f["league"] != "ALL":
    conditions.append("fm.league_shortcut = :league")
    params["league"] = f["league"]
if page_season is not None:
    conditions.append("fm.season_start_year = :season")
    params["season"] = int(page_season)
if f["matchday"] != "ALL":
    conditions.append("fm.matchday <= :matchday")
    params["matchday"] = int(f["matchday"])
if club_id is not None:
    conditions.append("(fm.home_team_id = :team_id OR fm.away_team_id = :team_id)")
    params["team_id"] = club_id
where = " AND ".join(conditions)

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

section("Home advantage over time", "Season-wise home win, draw and away win shares with 2020/21 highlighted")
if not splits.empty:
    view = polish(splits)
    season_ticks = [int(y) for y in view["Season"]]
    season_text = [format_season(y) for y in season_ticks]
    fig = px.line(
        view, x="Season",
        y=["Home Win %", "Draw %", "Away Win %"],
        markers=True,
        color_discrete_map={"Home Win %": "#16A34A", "Draw %": "#64748B", "Away Win %": "#EF4444"},
    )
    fig.add_vline(x=2020, line_dash="dash", line_color="#DC2626",
                  annotation_text="Empty stadiums · 2020/21", annotation_position="top right")
    if page_season is not None and int(page_season) != 2020:
        fig.add_vline(x=int(page_season), line_dash="dot", line_color="#0F172A",
                      annotation_text="Selected season", annotation_position="bottom right")
    chart_layout(fig, 400, x_angle=-45, bottom=100)
    fig.update_xaxes(tickmode="array", tickvals=season_ticks, ticktext=season_text, title="Season")
    fig.update_yaxes(title="Share of matches (%)")
    st.plotly_chart(fig, width="stretch")

    melted = view.melt(
        id_vars="Season", value_vars=["Home Win %", "Draw %", "Away Win %"],
        var_name="Outcome", value_name="Share (%)",
    )
    fig = px.bar(
        melted, x="Season", y="Share (%)", color="Outcome", barmode="group",
        color_discrete_map={"Home Win %": "#16A34A", "Draw %": "#94A3B8", "Away Win %": "#EF4444"},
    )
    chart_layout(fig, 400, x_angle=-45, bottom=100)
    fig.update_xaxes(tickmode="array", tickvals=season_ticks, ticktext=season_text, title="Season")
    fig.update_yaxes(title="Share of matches (%)")
    st.plotly_chart(fig, width="stretch")
    show_table(splits, "home_advantage_by_season", height=320)

covid_league = f["league"] if f["league"] != "ALL" else "bl1"
covid_label = "Bundesliga 1" if covid_league == "bl1" else "Bundesliga 2"
covid = query("""
    SELECT season_start_year,
           COUNT(*)::int AS matches,
           ROUND(AVG(attendance))::int AS avg_attendance,
           ROUND(AVG(home_goals_ft + away_goals_ft), 2) AS goals_per_match,
           ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft > away_goals_ft) / COUNT(*), 2) AS home_win_pct,
           ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft = away_goals_ft) / COUNT(*), 2) AS draw_pct,
           ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft < away_goals_ft) / COUNT(*), 2) AS away_win_pct
    FROM bundesliga.fact_match
    WHERE league_shortcut = :league AND is_finished
      AND season_start_year BETWEEN 2019 AND 2021
      AND (CAST(:team_id AS integer) IS NULL OR home_team_id = :team_id OR away_team_id = :team_id)
    GROUP BY season_start_year
    ORDER BY season_start_year
""", {"league": covid_league, "team_id": club_id})
guard(covid)
section(
    f"Before, during and after COVID · {covid_label}",
    "2019/20 with fans, 2020/21 behind closed doors and 2021/22 with fans returning",
)
if not covid.empty:
    covid_view = polish(covid)
    covid_view["Season"] = covid_view["Season"].map(format_season)
    melted = covid_view.melt(
        id_vars=["Season", "Average Attendance", "Matches", "Goals Per Match"],
        value_vars=["Home Win %", "Draw %", "Away Win %"],
        var_name="Outcome", value_name="Share (%)",
    )
    fig = px.bar(
        melted, x="Season", y="Share (%)", color="Outcome", barmode="group",
        text="Share (%)",
        color_discrete_map={"Home Win %": "#16A34A", "Draw %": "#94A3B8", "Away Win %": "#EF4444"},
        hover_data=["Average Attendance", "Goals Per Match", "Matches"],
    )
    chart_layout(fig, 380, top=60)
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside", textfont=dict(size=9))
    fig.update_yaxes(title="Share of matches (%)")
    st.plotly_chart(fig, width="stretch")

    fig = px.bar(
        covid_view, x="Season", y="Average Attendance", color="Season",
        text="Average Attendance",
        color_discrete_map={"2019/20": "#CBD5E1", "2020/21": "#DC2626", "2021/22": "#16A34A"},
    )
    chart_layout(fig, 320, legend=False, top=60)
    fig.update_traces(texttemplate="%{text:,.0f}", textposition="outside", textfont=dict(size=10))
    st.plotly_chart(fig, width="stretch")

section(
    "Empty-stadium cohort comparison",
    "Matches with zero or unknown attendance in 2020/21 versus the seasons immediately before and after",
)
attendance_cohorts = query("""
    WITH cohorts AS (
        SELECT CASE
                   WHEN season_start_year = 2020
                     AND (attendance = 0 OR attendance IS NULL)
                       THEN 'During COVID · empty or unknown'
                   WHEN season_start_year = 2019 THEN 'Before COVID · 2019/20'
                   WHEN season_start_year = 2021 THEN 'After COVID · 2021/22'
               END AS cohort,
               home_goals_ft, away_goals_ft
        FROM bundesliga.fact_match
        WHERE league_shortcut = :league AND is_finished
          AND season_start_year BETWEEN 2019 AND 2021
          AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
          AND (season_start_year <> 2020 OR attendance = 0 OR attendance IS NULL)
          AND (CAST(:team_id AS integer) IS NULL OR home_team_id = :team_id OR away_team_id = :team_id)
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
    WHERE cohort IS NOT NULL
    GROUP BY cohort
    ORDER BY cohort
""", {"league": covid_league, "team_id": club_id})
guard(attendance_cohorts)
if not attendance_cohorts.empty:
    cohort_view = polish(attendance_cohorts)
    melted = cohort_view.melt(
        id_vars=["Attendance Group", "Matches"],
        value_vars=["Home Win %", "Draw %", "Away Win %"],
        var_name="Outcome", value_name="Share (%)",
    )
    fig = px.bar(
        melted, x="Attendance Group", y="Share (%)", color="Outcome", barmode="group",
        text="Share (%)",
        color_discrete_map={"Home Win %": "#16A34A", "Draw %": "#94A3B8", "Away Win %": "#EF4444"},
        hover_data=["Matches"],
    )
    chart_layout(fig, 400, x_angle=-20, bottom=110, top=60)
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside", textfont=dict(size=9))
    fig.update_yaxes(title="Share of matches (%)")
    st.plotly_chart(fig, width="stretch")

section("Goals by 15-minute interval", "Home versus away goals across the match clock")
buckets = query(f"""
    SELECT ((COALESCE(g.minute, 0) / 15) * 15) AS minute_bucket,
           COUNT(*) FILTER (
               WHERE ((g.scoring_team_id = fm.home_team_id) <> g.is_own_goal)
           )::int AS home_goals_bucket,
           COUNT(*) FILTER (
               WHERE NOT ((g.scoring_team_id = fm.home_team_id) <> g.is_own_goal)
           )::int AS away_goals_bucket
    FROM bundesliga.fact_goal g
    JOIN bundesliga.fact_match fm ON fm.match_id = g.match_id
    WHERE fm.is_finished AND g.scoring_team_id IS NOT NULL AND ({where})
    GROUP BY 1
    ORDER BY 1
""", params)
guard(buckets)
if not buckets.empty:
    melted = polish(buckets).melt(
        id_vars="Minute Interval", value_vars=["Home Goals", "Away Goals"],
        var_name="Side", value_name="Goals",
    )
    fig = px.bar(
        melted, x="Minute Interval", y="Goals", color="Side", barmode="group",
        color_discrete_map={"Home Goals": "#16A34A", "Away Goals": "#EF4444"},
    )
    chart_layout(fig, 320)
    fig.update_xaxes(title="Match Minute")
    st.plotly_chart(fig, width="stretch")

section("Stadium attendance and home performance", "Stadiums with at least 20 recorded matches")
stadiums = query(f"""
    SELECT dv.canonical_stadium AS stadium, dv.canonical_city AS city, fm.league_shortcut,
           COUNT(*)::int AS matches,
           ROUND(AVG(fm.attendance))::int AS avg_attendance,
           ROUND(100.0 * COUNT(*) FILTER (WHERE fm.home_goals_ft > fm.away_goals_ft) / COUNT(*), 2) AS home_win_pct,
           ROUND(AVG(fm.home_goals_ft - fm.away_goals_ft), 2) AS avg_home_goal_diff
    FROM bundesliga.fact_match fm
    JOIN bundesliga.dim_venue dv ON dv.venue_id = fm.venue_id
    WHERE fm.is_finished AND fm.attendance IS NOT NULL AND {where}
    GROUP BY dv.canonical_stadium, dv.canonical_city, fm.league_shortcut
    HAVING COUNT(*) >= 20
    ORDER BY avg_attendance DESC
    LIMIT 25
""", params)
guard(stadiums)
if not stadiums.empty:
    st_view = polish(stadiums)
    fig = px.scatter(
        st_view, x="Average Attendance", y="Home Win %", size="Matches",
        color="Competition", hover_name="Stadium",
        hover_data=["City", "Average Home Goal Difference", "Matches"],
        size_max=22,
    )
    chart_layout(fig, 400)
    fig.update_xaxes(title="Average Attendance")
    fig.update_yaxes(title="Home Win %")
    st.plotly_chart(fig, width="stretch")
    show_table(stadiums, "stadium_attendance", height=360)
