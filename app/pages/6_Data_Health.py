"""Data Health Dashboard: ETL history, quality rules, official-table validation and completeness."""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from db import query
from ui import (
    chart_layout, format_season, guard, polish, section, setup, show_table, team_scope_note,
)


f = setup(
    "Data Health Dashboard",
    "Pipeline run history, automated quality rules, official-table reconciliation and season completeness.",
    badge="AUDIT LAYER · QUALITY RESULTS",
)

summary = query("""
    SELECT COUNT(*) AS checks,
           COUNT(*) FILTER (WHERE passed) AS checks_passed,
           COUNT(*) FILTER (WHERE NOT passed) AS checks_failed,
           COUNT(*) FILTER (WHERE NOT passed AND severity = 'ERROR') AS error_failures,
           COUNT(*) FILTER (WHERE NOT passed AND severity = 'WARN') AS warning_failures
    FROM bundesliga.dq_results
    WHERE run_id = (SELECT MAX(run_id) FROM bundesliga.dq_results)
""")
runs = query("""
    SELECT COUNT(*) AS runs,
           COUNT(*) FILTER (WHERE status = 'SUCCESS') AS runs_succeeded,
           COUNT(*) FILTER (WHERE status <> 'SUCCESS') AS runs_failed,
           COALESCE(SUM(rows_extracted), 0) AS rows_extracted,
           COALESCE(SUM(rows_loaded), 0) AS rows_loaded
    FROM bundesliga.etl_run_log
""")
validation_summary = query("""
    SELECT COUNT(*) FILTER (WHERE points_diff <> 0) AS point_exceptions,
           COUNT(*) FILTER (WHERE official_points IS NULL) AS missing_official
    FROM bundesliga.table_validation
    WHERE (CAST(:league AS text) IS NULL OR league_shortcut = :league)
      AND (CAST(:season AS smallint) IS NULL OR season_start_year = :season)
      AND (CAST(:team_id AS integer) IS NULL OR team_id = :team_id)
""", {
    "league": None if f["league"] == "ALL" else f["league"],
    "season": None if f["season"] == "ALL" else int(f["season"]),
    "team_id": f["team_id"],
})
for df in (summary, runs, validation_summary):
    guard(df)

s = summary.iloc[0]
r = runs.iloc[0]
v = validation_summary.iloc[0]
k1, k2, k3, k4 = st.columns(4)
k1.metric("Quality Checks Run", f"{int(s['checks'])}", delta=f"{int(s['checks_passed'])} passed")
k2.metric("Failed Checks", f"{int(s['checks_failed'])}",
          delta=f"{int(s['error_failures'])} errors · {int(s['warning_failures'])} warnings",
          delta_color="inverse" if int(s["error_failures"]) == 0 else "normal")
k3.metric("Successful Pipeline Runs", f"{int(r['runs_succeeded'])}", delta=f"{int(r['runs_failed'])} failed")
k4.metric("Validation Exceptions", f"{int(v['point_exceptions'])}",
          delta=f"{int(v['missing_official'])} missing official tables",
          delta_color="inverse" if int(v["point_exceptions"]) == 0 else "normal")

k5, k6, k7, k8 = st.columns(4)
k5.metric("Records Extracted", f"{int(r['rows_extracted']):,}")
k6.metric("Records Loaded", f"{int(r['rows_loaded']):,}")
k7.metric("Logged Pipeline Steps", f"{int(r['runs'])}")
k8.metric("Critical Rule Failures", f"{int(s['error_failures'])}")

st.divider()
tabs = st.tabs([
    "Data Quality Checks", "ETL Pipeline Run History",
    "Official vs Computed Table", "Season Completeness",
])

with tabs[0]:
    severity = st.selectbox("Severity filter", ["All Severities", "Error", "Warning"], key="dh_sev")
    only_failed = st.checkbox("Show failed checks only", key="dh_failed")
    dq = query("""
        SELECT rule_name, table_name, severity, passed, failed_rows, checked_at, run_id
        FROM bundesliga.dq_results
        WHERE run_id = (SELECT MAX(run_id) FROM bundesliga.dq_results)
          AND (:severity = 'ALL' OR severity = :severity)
          AND (NOT :only_failed OR NOT passed)
        ORDER BY severity DESC, passed, rule_name
    """, {
        "severity": "ALL" if severity == "All Severities" else ("ERROR" if severity == "Error" else "WARN"),
        "only_failed": only_failed,
    })
    guard(dq)
    section("Passed and failed quality checks", "Error rules gate the mart load; warnings document known API gaps")
    if not dq.empty:
        dq_view = polish(dq)
        dq_view["Result"] = dq_view["Status"]
        total_checks = len(dq_view)
        passed_checks = int((dq_view["Result"] == "Passed").sum())
        failed_checks = int((dq_view["Result"] == "Failed").sum())
        c1, c2, c3 = st.columns(3)
        c1.metric("Total Checks", f"{total_checks}")
        c2.metric("Passed Checks", f"{passed_checks}", delta=f"{passed_checks / max(total_checks, 1):.1%} pass rate")
        c3.metric("Failed Checks", f"{failed_checks}", delta_color="inverse" if failed_checks else "normal")

        status_counts = dq_view.groupby(["Result", "Severity"]).size().reset_index(name="Checks")
        fig = go.Figure()
        for (result, severity), part in status_counts.groupby(["Result", "Severity"]):
            color = "#16A34A" if severity == "Error" else ("#86EFAC" if result == "Passed" else "#FCA5A5")
            fig.add_trace(go.Bar(
                x=[result], y=[int(part["Checks"].iloc[0])],
                name=f"{severity} - {result}", marker_color=color,
                text=[f"{severity}: {int(part['Checks'].iloc[0])}"], textposition="inside",
                hovertemplate=f"Result={result}<br>Severity={severity}<br>Checks=%{{y}}<extra></extra>",
            ))
        fig.update_layout(
            barmode="stack", height=360,
            margin=dict(l=40, r=40, t=40, b=50),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            legend=dict(orientation="h", y=1.12, x=0, font=dict(size=10)),
        )
        fig.update_yaxes(title="Number of Checks", gridcolor="#E2E8F0")
        fig.update_xaxes(title="Check Result")
        st.plotly_chart(fig, width="stretch")

        flagged = dq_view.loc[dq_view["Result"] == "Failed"].sort_values("Flagged Rows", ascending=True)
        if not flagged.empty:
            fig = px.bar(
                flagged, x="Flagged Rows", y="Quality Rule", orientation="h",
                color="Severity", color_discrete_map={"Warning": "#F59E0B", "Error": "#DC2626"},
                hover_data=["Dataset"],
            )
            chart_layout(
                fig, max(280, 36 * len(flagged)), legend=False,
                left=300, right=64,
            )
            st.plotly_chart(fig, width="stretch")
    show_table(dq, "dq_results_latest", height=500)

with tabs[1]:
    log = query("""
        SELECT run_id, pipeline_step AS step_name, status,
               rows_extracted, rows_loaded, watermark, started_at, finished_at,
               ROUND(EXTRACT(EPOCH FROM (finished_at - started_at))::numeric, 2) AS duration_sec,
               error_message
        FROM bundesliga.etl_run_log
        ORDER BY started_at DESC
        LIMIT 100
    """)
    guard(log)
    section("ETL pipeline run history", "Every step logs start, end, status, records and any error")
    if not log.empty:
        log_view = polish(log)
        ordered = log_view.sort_values("Started")
        volume = ordered.melt(
            id_vars=["Pipeline Step", "Status", "Duration (Seconds)"],
            value_vars=["Records Extracted", "Records Loaded"],
            var_name="Record Type", value_name="Records",
        )
        fig = px.bar(
            volume, x="Pipeline Step", y="Records", color="Record Type", barmode="group",
            color_discrete_map={"Records Extracted": "#2563EB", "Records Loaded": "#16A34A"},
            hover_data=["Status", "Duration (Seconds)"],
        )
        chart_layout(fig, 380, x_angle=-30, bottom=115)
        st.plotly_chart(fig, width="stretch")

        fig = px.bar(
            ordered, x="Pipeline Step", y="Duration (Seconds)", color="Status",
            color_discrete_map={"Succeeded": "#16A34A", "Failed": "#EF4444", "Running": "#F59E0B"},
        )
        chart_layout(fig, 340, legend=False, x_angle=-30, bottom=115)
        st.plotly_chart(fig, width="stretch")
    show_table(log, "etl_run_log", height=440)

with tabs[2]:
    validation = query("""
        SELECT tv.league_shortcut, tv.season_start_year, tv.team_id,
               dt.team_name, tv.official_points, tv.computed_points,
               tv.points_diff, tv.official_position, tv.computed_position,
               CASE WHEN tv.official_points IS NULL
                    THEN 'Official Table Unavailable'
                    WHEN tv.points_diff <> 0 THEN 'Points Discrepancy'
                    ELSE 'Verified' END AS validation_status
        FROM bundesliga.table_validation tv
        LEFT JOIN bundesliga.dim_team dt ON dt.team_id = tv.team_id
        WHERE (CAST(:league AS text) IS NULL OR tv.league_shortcut = :league)
          AND (CAST(:season AS smallint) IS NULL OR tv.season_start_year = :season)
          AND (CAST(:team_id AS integer) IS NULL OR tv.team_id = :team_id)
        ORDER BY tv.league_shortcut, tv.season_start_year, tv.computed_position
    """, {
        "league": None if f["league"] == "ALL" else f["league"],
        "season": None if f["season"] == "ALL" else int(f["season"]),
        "team_id": f["team_id"],
    })
    guard(validation)
    team_scope_note(f, "ETL and quality panels are warehouse-wide")
    section("Official table versus computed table", "Reconstructed points compared against the official OpenLigaDB standings")
    if not validation.empty:
        val_view = polish(validation)
        val_view["Season"] = val_view["Season"].map(format_season)
        fig = px.scatter(
            val_view, x="Official Points", y="Computed Points",
            color="Validation Status", hover_name="Club",
            hover_data=["Season", "Competition", "Points Difference"],
            color_discrete_map={
                "Verified": "#16A34A", "Points Discrepancy": "#EF4444",
                "Official Table Unavailable": "#94A3B8",
            },
        )
        fig.add_trace(go.Scatter(
            x=[0, 100], y=[0, 100], mode="lines",
            line=dict(color="#0F172A", dash="dash", width=1.5), name="Exact match",
        ))
        chart_layout(fig, 400)
        st.plotly_chart(fig, width="stretch")

        diffs = val_view.loc[val_view["Points Difference"].fillna(0) != 0]
        if not diffs.empty:
            show_table(validation.loc[
                (validation["points_diff"].fillna(0) != 0) | (validation["official_points"].isna())
            ], "validation_exceptions", height=360)
        else:
            st.success("Every team-season with an official table reconciles exactly with the reconstructed matches.")
    show_table(validation, "table_validation", height=420)

with tabs[3]:
    completeness = query("""
        SELECT fm.league_shortcut, fm.season_start_year,
               COUNT(*)::int AS finished_matches,
               306 - COUNT(*) AS missing_matches,
               SUM(fm.home_goals_ft + fm.away_goals_ft)::int AS total_goals,
               COUNT(DISTINCT fm.matchday)::int AS matchdays
        FROM bundesliga.fact_match fm
        WHERE fm.is_finished
          AND (:league = 'ALL' OR fm.league_shortcut = :league)
          AND (CAST(:season AS smallint) IS NULL OR fm.season_start_year = :season)
        GROUP BY fm.league_shortcut, fm.season_start_year
        ORDER BY fm.season_start_year DESC, fm.league_shortcut
    """, {
        "league": f["league"],
        "season": None if f["season"] == "ALL" else int(f["season"]),
    })
    guard(completeness)
    section("Season completeness", "306 finished matches expected for every league season across the raw files")
    if not completeness.empty:
        comp_view = polish(completeness)
        comp_view["Season"] = comp_view["Season"].map(format_season)
        fig = px.bar(
            comp_view.sort_values("Season"), x="Season", y="Finished Matches",
            color="Competition", barmode="group",
            hover_data=["Missing Matches", "Total Goals", "Matchdays"],
        )
        fig.add_hline(y=306, line_dash="dash", line_color="#DC2626",
                      annotation_text="306 matches expected")
        chart_layout(fig, 380, x_angle=-45, bottom=100)
        st.plotly_chart(fig, width="stretch")
    show_table(completeness, "raw_completeness", height=420)
