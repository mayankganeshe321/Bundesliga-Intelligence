"""Team Profile: Elo history, cumulative points, splits, streaks and recent form."""

import plotly.express as px
import streamlit as st

from db import query
from ui import (
    chart_layout, format_season, guard, polish, section, setup, show_table,
    team_choices,
)


f = setup(
    "Team Profile",
    "Club strength over sixteen seasons: Elo trajectory, cumulative points, home/away splits, results and unbeaten runs.",
)

teams = query("SELECT team_id, team_name FROM bundesliga.dim_team ORDER BY team_name")
guard(teams)
canonical = team_choices(teams)
club_options = ["All Clubs"] + sorted(canonical)
club_choice = st.selectbox("Club", club_options, key="tp_club")
season_rows = query("SELECT DISTINCT season_start_year FROM bundesliga.fact_match ORDER BY season_start_year DESC")
guard(season_rows)
season_options = ["All Seasons"] + [format_season(int(y)) for y in season_rows["season_start_year"].tolist()]
season_choice = st.selectbox("Season", season_options, key="tp_season")
page_season = None if season_choice == "All Seasons" else int(season_choice.split("/")[0])

if club_choice == "All Clubs":
    default_elo = query("SELECT team_id FROM bundesliga.mart_elo_latest ORDER BY rating_after DESC LIMIT 1")
    team_id = int(default_elo.iloc[0]["team_id"]) if not default_elo.empty else list(canonical.values())[0]
    team_name = next((n for n, cid in canonical.items() if cid == team_id), sorted(canonical)[0])
    cum_team_id = None
    st.caption(f"All Clubs selected - club panels show top-Elo club {team_name}; cumulative points show league totals.")
else:
    team_id = int(canonical[club_choice])
    team_name = club_choice
    cum_team_id = team_id


def page_where(alias, team_filter=False):
    conditions = ["TRUE"]
    params = {}
    if f["league"] != "ALL":
        conditions.append(f"{alias}.league_shortcut = :league")
        params["league"] = f["league"]
    if page_season is not None:
        conditions.append(f"{alias}.season_start_year = :season")
        params["season"] = int(page_season)
    if f["matchday"] != "ALL":
        conditions.append(f"{alias}.matchday <= :matchday")
        params["matchday"] = int(f["matchday"])
    if team_filter:
        if alias == "tm":
            conditions.append("tm.team_id = :team_id")
        else:
            conditions.append(f"({alias}.home_team_id = :team_id OR {alias}.away_team_id = :team_id)")
        params["team_id"] = int(team_id)
    return " AND ".join(conditions), params


col_where, col_params = page_where("tm", team_filter=True)
ft_where, ft_params = page_where("fm", team_filter=True)
elo_params = {"team_id": team_id, **ft_params}

current = query(f"""
    SELECT ROUND(er.rating_after, 1) AS elo,
           fm.kickoff_utc::date AS match_date
    FROM bundesliga.elo_rating er
    JOIN bundesliga.fact_match fm ON fm.match_id = er.match_id
    WHERE er.team_id = :team_id AND {ft_where}
    ORDER BY fm.kickoff_utc DESC, fm.match_id DESC
    LIMIT 1
""", elo_params)
guard(current)

elo = query(f"""
    SELECT fm.kickoff_utc::date AS match_date, fm.season_start_year,
           fm.league_shortcut, er.rating_after AS elo, er.rating_change
    FROM bundesliga.elo_rating er
    JOIN bundesliga.fact_match fm ON fm.match_id = er.match_id
    WHERE er.team_id = :team_id AND {ft_where}
    ORDER BY fm.kickoff_utc, fm.match_id
""", elo_params)
guard(elo)

if elo.empty:
    st.info("No matches or Elo ratings match the active slicers for this club.")
else:
    current_elo = float(current.iloc[0]["elo"]) if not current.empty else float(elo["elo"].iloc[-1])
    peak_elo = float(elo["elo"].max())
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Current Elo Rating", f"{current_elo:.1f}")
    k2.metric("Peak Elo Rating", f"{peak_elo:.1f}")
    k3.metric("Matches In View", f"{len(elo):,}")
    k4.metric("Latest Rating Date", str(current.iloc[0]["match_date"]) if not current.empty else "-")

    elo_view = polish(elo)
    elo_view["Season"] = elo_view["Season"].map(format_season)
    section(
        f"{team_name} - Elo rating trajectory",
        "Post-match Elo rating across the selected seasons and competitions (Elo formula: R' = R + K * G * (S - E), K=14, home advantage=60, G=goal-diff multiplier).",
    )
    fig = px.line(
        elo_view, x="Match Date", y="Elo Rating", color="Competition",
        hover_data=["Season", "Elo Change"],
    )
    chart_layout(fig, 360)
    fig.update_traces(line_width=2)
    st.plotly_chart(fig, width="stretch")

cum_where, cum_params = page_where("tm", team_filter=False)
cum_conditions = [cum_where, "tm.result <> 'UNKNOWN'"]
if cum_team_id is not None:
    cum_conditions.append("tm.team_id = :team_id")
    cum_params["team_id"] = int(cum_team_id)

cum = query(f"""
    SELECT tm.league_shortcut, tm.matchday,
           AVG(SUM(tm.points)) OVER (
               PARTITION BY tm.league_shortcut, tm.matchday
           ) AS avg_points,
           SUM(SUM(tm.points)) OVER (
               PARTITION BY tm.league_shortcut
               ORDER BY tm.matchday
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
           )::numeric AS cumulative_points
    FROM bundesliga.fact_team_match tm
    WHERE {' AND '.join(cum_conditions)}
    GROUP BY tm.league_shortcut, tm.matchday
    ORDER BY tm.league_shortcut, tm.matchday
""", cum_params)
guard(cum)

section(
    "Cumulative league points by matchday",
    "X-axis = matchday, Y-axis = cumulative league points. Two lines only: Bundesliga 1 and Bundesliga 2. Driven by the Club and Season selectors above (All supported).",
)
if cum.empty:
    st.info("No completed matches found for the selected club/season.")
else:
    cv = cum.copy()
    cv["Competition"] = cv["league_shortcut"].map({"bl1": "Bundesliga 1", "bl2": "Bundesliga 2"})
    fig = px.line(
        cv, x="matchday", y="cumulative_points", color="Competition",
        markers=True, color_discrete_map={"Bundesliga 1": "#16A34A", "Bundesliga 2": "#2563EB"},
        hover_data={"avg_points": True, "matchday": True, "cumulative_points": True},
        labels={"matchday": "Matchday", "cumulative_points": "Cumulative League Points", "avg_points": "Avg Points / Match"},
    )
    chart_layout(fig, 420)
    fig.update_xaxes(dtick=2, title="Matchday")
    fig.update_yaxes(title="Cumulative League Points")
    st.plotly_chart(fig, width="stretch")

    last = cv.sort_values(["league_shortcut", "matchday"]).groupby("Competition").tail(1)
    if not last.empty:
        s1, s2, s3 = st.columns(3)
        s1.metric("Lines Shown", f"{cv['Competition'].nunique()}")
        s2.metric("Latest Matchday (max)", int(cv["matchday"].max()))
        s3.metric("Max Cumulative Points", int(last["cumulative_points"].max()))

home_away = query(f"""
    SELECT tm.match_role,
           COUNT(*)::int AS matches,
           COUNT(*) FILTER (WHERE tm.result = 'WIN')::int AS wins,
           COUNT(*) FILTER (WHERE tm.result = 'DRAW')::int AS draws,
           COUNT(*) FILTER (WHERE tm.result = 'LOSS')::int AS losses,
           SUM(tm.points)::int AS points,
           ROUND(AVG(tm.points), 2) AS points_per_match,
           ROUND(AVG(tm.goals_scored), 2) AS goals_per_match,
           ROUND(AVG(tm.goals_conceded), 2) AS goals_conceded_per_match
    FROM bundesliga.fact_team_match tm
    WHERE tm.team_id = :team_id AND tm.result <> 'UNKNOWN' AND {col_where}
    GROUP BY tm.match_role
    ORDER BY tm.match_role
""", {"team_id": team_id, **col_params})
guard(home_away)

section("Home versus away record", "Results and points split by venue - shown as interactive charts")
if not home_away.empty:
    ha = polish(home_away)
    totals = {
        "Wins": int(ha["Wins"].sum()),
        "Draws": int(ha["Draws"].sum()),
        "Losses": int(ha["Losses"].sum()),
    }
    completed = sum(totals.values())
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Wins", totals["Wins"], delta=f"{totals['Wins'] / max(completed, 1):.1%} of matches")
    k2.metric("Draws", totals["Draws"], delta=f"{totals['Draws'] / max(completed, 1):.1%} of matches")
    k3.metric("Losses", totals["Losses"], delta=f"{totals['Losses'] / max(completed, 1):.1%} of matches")
    k4.metric("Points Per Match", f"{ha['Points'].sum() / max(completed, 1):.2f}")

    left, right = st.columns(2)
    with left:
        wdl_melted = ha.melt(
            id_vars="Venue", value_vars=["Wins", "Draws", "Losses"],
            var_name="Outcome", value_name="Result Count",
        )
        fig = px.bar(
            wdl_melted, x="Venue", y="Result Count", color="Outcome", barmode="stack",
            color_discrete_map={"Wins": "#16A34A", "Draws": "#94A3B8", "Losses": "#EF4444"},
        )
        chart_layout(fig, 340)
        st.plotly_chart(fig, width="stretch")
    with right:
        ha_plot = ha.copy()
        ha_plot["Label"] = ha_plot.apply(lambda r: f"{float(r['Points Per Match']):.2f} pts/match<br>{int(r['Points'])} pts", axis=1)
        fig = px.bar(
            ha_plot, x="Venue", y="Points Per Match", color="Venue",
            color_discrete_map={"Home": "#16A34A", "Away": "#2563EB"},
            text="Label",
            hover_data=["Points", "Matches", "Goals Per Match", "Goals Conceded Per Match"],
        )
        chart_layout(fig, 360, legend=False, top=58)
        fig.update_traces(textposition="outside", textfont=dict(size=10))
        fig.update_yaxes(range=[0, max(float(ha_plot["Points Per Match"].max()) * 1.45, 3)], title="Points Per Match")
        st.plotly_chart(fig, width="stretch")

    section("Win, draw and loss statistics", "Overall result distribution across the selected slice")
    wdl_summary = px.pie(
        names=list(totals), values=list(totals.values()),
        color=list(totals),
        color_discrete_map={"Wins": "#16A34A", "Draws": "#94A3B8", "Losses": "#EF4444"},
        hole=0.55,
    )
    chart_layout(wdl_summary, 320)
    st.plotly_chart(wdl_summary, width="stretch")

streaks = query(f"""
    WITH ordered AS (
        SELECT tm.match_id, tm.kickoff_utc, tm.result, tm.season_start_year,
               ROW_NUMBER() OVER (
                   PARTITION BY tm.season_start_year
                   ORDER BY tm.kickoff_utc, tm.match_id
               )
                 - ROW_NUMBER() OVER (
                     PARTITION BY tm.season_start_year, (tm.result <> 'LOSS')
                     ORDER BY tm.kickoff_utc, tm.match_id
                   ) AS island
        FROM bundesliga.fact_team_match tm
        WHERE tm.team_id = :team_id AND tm.result <> 'UNKNOWN' AND {col_where}
    ),
    runs AS (
        SELECT season_start_year, island, COUNT(*)::int AS streak,
               MIN(kickoff_utc)::date AS start_date,
               MAX(kickoff_utc)::date AS end_date
        FROM ordered
        WHERE result <> 'LOSS'
        GROUP BY season_start_year, island
    ),
    best_per_season AS (
        SELECT DISTINCT ON (season_start_year) season_start_year, streak, start_date, end_date
        FROM runs
        ORDER BY season_start_year, streak DESC, end_date DESC
    )
    SELECT season_start_year, streak, start_date, end_date
    FROM best_per_season
    ORDER BY season_start_year
""", {"team_id": team_id, **col_params})
guard(streaks)

section("Longest unbeaten streak per season", "Longest run of consecutive matches without defeat in each season (gaps-and-islands SQL)")
if not streaks.empty:
    best = streaks.loc[streaks["streak"].idxmax()]
    k1, k2, k3 = st.columns(3)
    k1.metric("Longest Unbeaten Run", f"{int(best['streak'])} matches")
    k2.metric("Season", format_season(int(best["season_start_year"])))
    k3.metric("Run Ended", str(best["end_date"]))
    streak_view = polish(streaks).copy()
    streak_view["Season"] = streak_view["Season"].map(format_season)
    streak_view = streak_view.sort_values("Season", ascending=True)
    fig = px.bar(
        streak_view, x="Season", y="Matches",
        color="Matches", color_continuous_scale=["#BBF7D0", "#15803D"],
        hover_data=["Streak Start", "Streak End"],
        text="Matches",
    )
    chart_layout(fig, 360, legend=False, top=40)
    fig.update_layout(coloraxis_showscale=False)
    fig.update_traces(textposition="outside", textfont=dict(size=10))
    fig.update_yaxes(title="Longest Unbeaten Matches")
    st.plotly_chart(fig, width="stretch")
else:
    st.info("No completed matches match the active slicers.")

recent = query(f"""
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
    WHERE tm.team_id = :team_id AND tm.result <> 'UNKNOWN' AND {col_where}
    ORDER BY tm.kickoff_utc DESC, tm.match_id DESC
    LIMIT 10
""", {"team_id": team_id, **col_params})
guard(recent)
section("Last ten matches", "Most recent results across the selected slice")
show_table(recent, f"team_{team_id}_last_10", height=360)

# Correct scoring-by-interval: attribute own goals to the benefiting team
minute_buckets = query(f"""
    WITH goal_events AS (
        SELECT g.goal_id, g.match_id,
               CASE
                   WHEN g.minute IS NULL THEN 90
                   WHEN g.minute > 90 THEN 90
                   ELSE ((g.minute / 15) * 15)
               END AS minute_bucket,
               CASE
                   WHEN g.is_own_goal THEN CASE
                       WHEN g.scoring_team_id = fm.home_team_id THEN fm.away_team_id
                       WHEN g.scoring_team_id = fm.away_team_id THEN fm.home_team_id
                       ELSE NULL
                   END
                   ELSE g.scoring_team_id
               END AS credited_team_id
        FROM bundesliga.fact_goal g
        JOIN bundesliga.fact_match fm ON fm.match_id = g.match_id
        WHERE fm.is_finished AND {ft_where}
    )
    SELECT minute_bucket,
           COUNT(*) FILTER (WHERE credited_team_id = :team_id)::int AS team_goals,
           COUNT(*) FILTER (WHERE credited_team_id IS NOT NULL AND credited_team_id <> :team_id)::int AS opponent_goals
    FROM goal_events
    GROUP BY minute_bucket
    ORDER BY minute_bucket
""", elo_params)
guard(minute_buckets)
section("Scoring by 15-minute interval", "Goals scored and conceded across the match clock (own goals credited to benefiting team).")
if not minute_buckets.empty:
    melted = polish(minute_buckets).melt(
        id_vars="Minute Interval", value_vars=["Club Goals", "Opponent Goals"],
        var_name="Side", value_name="Goals",
    )
    fig = px.bar(
        melted, x="Minute Interval", y="Goals", color="Side", barmode="group",
        color_discrete_map={"Club Goals": "#16A34A", "Opponent Goals": "#EF4444"},
    )
    chart_layout(fig, 340)
    fig.update_xaxes(title="Match Minute (15-min buckets, 90 = 76+ / extra time)", dtick=15)
    fig.update_yaxes(title="Goals")
    st.plotly_chart(fig, width="stretch")
    st.caption("Data note: goal rows come from OpenLigaDB goal events. Own goals are counted for the team that benefited.")

scorers = query(f"""
    SELECT COALESCE(g.scorer_name, 'Unknown') AS scorer,
           COUNT(*)::int AS goals,
           COUNT(*) FILTER (WHERE g.is_penalty)::int AS penalties
    FROM bundesliga.fact_goal g
    JOIN bundesliga.fact_match fm ON fm.match_id = g.match_id
    WHERE g.scoring_team_id = :team_id AND {ft_where}
    GROUP BY 1
    ORDER BY goals DESC, scorer
    LIMIT 12
""", elo_params)
guard(scorers)
section("Leading club goalscorers", "Goals attributed to the club in the selected slice")
if not scorers.empty:
    sc = polish(scorers).sort_values("Goals", ascending=True)
    fig = px.bar(
        sc, x="Goals", y="Scorer", orientation="h",
        hover_data=["Penalties"], text="Goals",
    )
    chart_layout(fig, 400, legend=False, left=170, right=56)
    fig.update_traces(marker_color="#16A34A", textposition="outside", textfont=dict(size=10))
    st.plotly_chart(fig, width="stretch")
