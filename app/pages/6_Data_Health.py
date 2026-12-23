import plotly.express as px
import streamlit as st

from db import query
from ui import guard, section, setup, show_table


f = setup(
    "Data Health & Lineage",
    "Every ETL run, all 47 automated quality checks, official-table validation and raw completeness.",
    badge="AUDIT LAYER · DQ RESULTS",
)

summary = query("""
    SELECT COUNT(*) AS checks,
           COUNT(*) FILTER (WHERE issue_count > 0 AND severity = 'ERROR') AS error_failures,
           COUNT(*) FILTER (WHERE issue_count > 0 AND severity IN ('WARN', 'WARNING')) AS warning_failures
    FROM bundesliga.dq_results
""")
runs = query("SELECT COUNT(*) AS runs FROM bundesliga.etl_run_log")
guard(summary)
guard(runs)
s = summary.iloc[0]
k1, k2, k3, k4 = st.columns(4)
k1.metric("Checks executed", f"{int(s['checks'])}")
k2.metric("ERROR failures", f"{int(s['error_failures'])}")
k3.metric("WARN failures", f"{int(s['warning_failures'])}")
k4.metric("Logged ETL runs", f"{int(runs.iloc[0]['runs'])}")

tabs = st.tabs(["Quality checks", "ETL run log", "Table validation", "Raw completeness"])

with tabs[0]:
    severity = st.selectbox("Severity", ["ALL", "ERROR", "WARN"])
    only_failed = st.checkbox("Failed checks only")
    severity_param = "WARNING" if severity == "WARN" else severity
    dq = query("""
        SELECT check_name, table_name, severity, issue_count,
               (issue_count = 0) AS passed, details, checked_at
        FROM bundesliga.dq_results
        WHERE (:severity = 'ALL' OR severity = :severity)
          AND (NOT :only_failed OR issue_count > 0)
        ORDER BY severity DESC, issue_count DESC, check_name
    """, {"severity": severity_param, "only_failed": only_failed})
    guard(dq)
    section("Latest quality-check run", "ERROR rules gate the mart load; WARN rules document known API gaps")
    show_table(dq, "dq_results_latest", height=540)

with tabs[1]:
    log = query("""
        SELECT run_id, process_name AS step_name, status,
               records_processed AS rows_loaded, started_at,
               completed_at AS finished_at,
               ROUND(EXTRACT(EPOCH FROM (completed_at - started_at))::numeric, 2) AS duration_sec,
               error_message
        FROM bundesliga.etl_run_log
        ORDER BY started_at DESC
        LIMIT 100
    """)
    guard(log)
    section("ETL run log", "Shared audit table for ingestion, core load, models, quality checks and marts")
    show_table(log, "etl_run_log", height=520)

with tabs[2]:
    validation = query("""
        SELECT tv.league_shortcut, tv.season_start_year, tv.team_id,
               dt.team_name, tv.points, tv.played, tv.won, tv.drawn, tv.lost,
               tv.goals_for, tv.goals_against, tv.goal_difference,
               tv."position", tv.validation_status, tv.validated_at
        FROM bundesliga.table_validation tv
        LEFT JOIN bundesliga.dim_team dt ON dt.team_id = tv.team_id
        WHERE (CAST(:league AS text) IS NULL OR tv.league_shortcut = :league)
          AND (CAST(:season AS smallint) IS NULL OR tv.season_start_year = :season)
        ORDER BY tv.league_shortcut, tv.season_start_year, tv."position"
    """, {
        "league": None if f["league"] == "ALL" else f["league"],
        "season": None if f["season"] == "ALL" else int(f["season"]),
    })
    guard(validation)
    section("Official table validation", "Computed points vs OpenLigaDB getbltable ground truth")
    show_table(validation, "table_validation", height=520)

with tabs[3]:
    completeness = query("""
        SELECT fm.league_shortcut, fm.season_start_year,
               COUNT(*)::int AS finished_matches,
               306 - COUNT(*) AS missing_matches,
               SUM(fm.home_goals_ft + fm.away_goals_ft)::int AS total_goals,
               COUNT(DISTINCT fm.matchday)::int AS matchdays
        FROM bundesliga.fact_match fm
        WHERE fm.is_finished
        GROUP BY fm.league_shortcut, fm.season_start_year
        ORDER BY fm.season_start_year DESC, fm.league_shortcut
    """)
    guard(completeness)
    section("Raw season completeness", "306 finished matches expected per league-season across 32 API responses")
    show_table(completeness, "raw_completeness", height=420)
    if not completeness.empty:
        fig = px.bar(
            completeness.sort_values("season_start_year"),
            x="season_start_year", y="finished_matches",
            color="league_shortcut", barmode="group",
        )
        fig.add_hline(y=306, line_dash="dash", line_color="#DC2626")
        fig.update_layout(
            height=300, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=8, r=8, t=8, b=8), font=dict(color="#334155", size=11),
            legend=dict(orientation="h", y=1.02, x=0),
        )
        fig.update_yaxes(gridcolor="#E2E8F0", title="Finished matches")
        st.plotly_chart(fig, use_container_width=True)
