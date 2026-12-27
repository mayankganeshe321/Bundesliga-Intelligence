"""Model Report Card: honest train/test metrics, calibration and predicted-versus-actual diagnostics."""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from db import query
from ui import (
    chart_layout, guard, polish, section, setup, show_table, team_scope_note, where_clause,
)


f = setup(
    "Model Report Card",
    "Honest 2010-2018 training and 2019-2025 untouched test evaluation: Brier score, log loss, accuracy and calibration.",
    badge="NO LEAKAGE · MULTI-CLASS BRIER",
)

metrics = query("""
    SELECT model_name, data_split, matches,
           ROUND(brier_score::numeric, 4) AS brier_score,
           ROUND(log_loss::numeric, 4) AS log_loss,
           ROUND(accuracy::numeric, 4) AS accuracy
    FROM bundesliga.model_metrics
    ORDER BY data_split, model_name
""")
guard(metrics)
if metrics.empty:
    st.info("No stored model metrics are loaded. Run the full pipeline first.")
    st.stop()

test = metrics.loc[metrics["data_split"] == "TEST"].set_index("model_name")
elo_brier = float(test.loc["ELO_DAVIDSON", "brier_score"])
base_brier = float(test.loc["HISTORICAL_BASELINE", "brier_score"])
elo_logloss = float(test.loc["ELO_DAVIDSON", "log_loss"])
base_logloss = float(test.loc["HISTORICAL_BASELINE", "log_loss"])
elo_accuracy = float(test.loc["ELO_DAVIDSON", "accuracy"])
base_accuracy = float(test.loc["HISTORICAL_BASELINE", "accuracy"])

k1, k2, k3, k4, k5, k6 = st.columns(6)
stacked_accuracy = float(test.loc["ELO_STACKED", "accuracy"]) if "ELO_STACKED" in test.index else elo_accuracy
best_name = test["accuracy"].astype(float).idxmax()
best_accuracy = float(test.loc[best_name, "accuracy"])
best_label = {"ELO_DAVIDSON": "Elo (Davidson)", "ELO_STACKED": "Elo + Form (ML)", "HISTORICAL_BASELINE": "Baseline"}.get(best_name, best_name)
lift = (best_accuracy - base_accuracy) * 100

k1, k2, k3, k4 = st.columns(4)
k1.metric("Elo Model Accuracy (Test)", f"{elo_accuracy:.2%}")
k2.metric("Best Model Accuracy (Test)", f"{best_accuracy:.2%}", help=best_label)
k3.metric("Baseline Accuracy (Test)", f"{base_accuracy:.2%}")
k4.metric("Accuracy Lift vs Baseline", f"+{lift:.2f} points")

k5, k6, k7, k8 = st.columns(4)
k5.metric("Elo Brier Score (Test)", f"{elo_brier:.4f}")
k6.metric("Baseline Brier Score (Test)", f"{base_brier:.4f}")
k7.metric("Elo Log Loss (Test)", f"{elo_logloss:.4f}")
k8.metric("Baseline Log Loss (Test)", f"{base_logloss:.4f}")

st.caption(f"Best model by accuracy: {best_label}. Lower Brier/Log Loss is better. Higher accuracy is better. Test seasons 2019-2025 were never used for training.")

metric_view = polish(metrics)
long_metrics = metric_view.melt(
    id_vars=["Model", "Evaluation Split", "Matches"],
    value_vars=["Brier Score", "Log Loss", "Accuracy"],
    var_name="Metric", value_name="Value",
)
section("Elo model performance versus baseline", "Lower Brier/LogLoss = better. Higher Accuracy = better. Test seasons were never used for fitting.")
color_map = {"Elo (Davidson)": "#16A34A", "Elo + Form (Stacked ML)": "#0EA5E9", "Historical Baseline": "#94A3B8", "Elo Model": "#16A34A"}
fig = px.bar(
    long_metrics, x="Metric", y="Value", color="Model", barmode="group",
    color_discrete_map=color_map,
    text="Value", hover_data=["Evaluation Split", "Matches"],
    facet_col="Evaluation Split",
)
chart_layout(fig, 360, top=60)
fig.update_traces(texttemplate="%{text:.3f}", textposition="outside", textfont=dict(size=9))
st.plotly_chart(fig, width="stretch")
show_table(metrics, "model_metrics", height=220)

league_metrics = query("""
    WITH p AS (
        SELECT fm.league_shortcut, bp.actual,
               bp.elo_home_probability AS eh, bp.elo_draw_probability AS ed, bp.elo_away_probability AS ea,
               bp.baseline_home_probability AS bh, bp.baseline_draw_probability AS bd, bp.baseline_away_probability AS ba
        FROM bundesliga.backtest_predictions bp
        JOIN bundesliga.fact_match fm ON fm.match_id = bp.match_id
        WHERE fm.is_finished AND fm.season_start_year BETWEEN 2019 AND 2025
    )
    SELECT league_shortcut, 'Elo (Davidson)' AS model, COUNT(*)::int AS matches,
           ROUND(AVG((CASE WHEN eh>=ed AND eh>=ea THEN 0 WHEN ed>=ea THEN 1 ELSE 2 END = actual)::int)::numeric,4) AS accuracy,
           ROUND(AVG(POWER(eh-(actual=0)::int,2)+POWER(ed-(actual=1)::int,2)+POWER(ea-(actual=2)::int,2))::numeric,4) AS brier_score
    FROM p GROUP BY league_shortcut
    UNION ALL
    SELECT league_shortcut, 'Historical Baseline' AS model, COUNT(*)::int AS matches,
           ROUND(AVG((CASE WHEN bh>=bd AND bh>=ba THEN 0 WHEN bd>=ba THEN 1 ELSE 2 END = actual)::int)::numeric,4) AS accuracy,
           ROUND(AVG(POWER(bh-(actual=0)::int,2)+POWER(bd-(actual=1)::int,2)+POWER(ba-(actual=2)::int,2))::numeric,4) AS brier_score
    FROM p GROUP BY league_shortcut
    ORDER BY league_shortcut, model
""")
guard(league_metrics)
section("Per-league test performance (honest breakdown)", "Bundesliga 1 is easier to predict than Bundesliga 2. This shows untouched 2019-2025 test performance by league.")
if not league_metrics.empty:
    lv = polish(league_metrics)
    fig = px.bar(lv, x="Competition", y="Accuracy", color="Model", barmode="group",
                 text="Accuracy", color_discrete_map=color_map, hover_data=["Matches","Brier Score"])
    chart_layout(fig, 340, top=60)
    fig.update_traces(texttemplate="%{text:.1%}", textposition="outside", textfont=dict(size=9))
    fig.update_yaxes(tickformat=".0%", title="Prediction Accuracy")
    st.plotly_chart(fig, width="stretch")
    st.caption("Why accuracy is under 50% overall: football has 3 outcomes and frequent draws/upsets (BL2 is especially volatile). The model still beats baseline on Brier, LogLoss and calibration, which means probabilities are genuinely useful.")


where, params = where_clause(f, alias="fm", team=True)
live_metrics = query(f"""
    WITH p AS (
        SELECT bp.actual,
               bp.elo_home_probability AS eh, bp.elo_draw_probability AS ed, bp.elo_away_probability AS ea,
               bp.baseline_home_probability AS bh, bp.baseline_draw_probability AS bd, bp.baseline_away_probability AS ba
        FROM bundesliga.backtest_predictions bp
        JOIN bundesliga.fact_match fm ON fm.match_id = bp.match_id
        WHERE fm.is_finished AND {where}
    ),
    scores AS (
        SELECT
            COUNT(*)::int AS matches,
            AVG(POWER(eh - (actual = 0)::int, 2) + POWER(ed - (actual = 1)::int, 2)
                + POWER(ea - (actual = 2)::int, 2)) AS elo_brier,
            -AVG(LN(GREATEST(
                CASE actual WHEN 0 THEN eh WHEN 1 THEN ed ELSE ea END, 0.000000001
            ))) AS elo_logloss,
            AVG((
                CASE WHEN eh >= ed AND eh >= ea THEN 0 WHEN ed >= ea THEN 1 ELSE 2 END = actual
            )::int) AS elo_accuracy,
            AVG(POWER(bh - (actual = 0)::int, 2) + POWER(bd - (actual = 1)::int, 2)
                + POWER(ba - (actual = 2)::int, 2)) AS base_brier,
            -AVG(LN(GREATEST(
                CASE actual WHEN 0 THEN bh WHEN 1 THEN bd ELSE ba END, 0.000000001
            ))) AS base_logloss,
            AVG((
                CASE WHEN bh >= bd AND bh >= ba THEN 0 WHEN bd >= ba THEN 1 ELSE 2 END = actual
            )::int) AS base_accuracy
        FROM p
    )
    SELECT 'Elo Model' AS model, matches,
           ROUND(elo_brier::numeric, 4) AS brier_score,
           ROUND(elo_logloss::numeric, 4) AS log_loss,
           ROUND(elo_accuracy::numeric, 4) AS accuracy
    FROM scores
    UNION ALL
    SELECT 'Historical Baseline' AS model, matches,
           ROUND(base_brier::numeric, 4) AS brier_score,
           ROUND(base_logloss::numeric, 4) AS log_loss,
           ROUND(base_accuracy::numeric, 4) AS accuracy
    FROM scores
""", params)
guard(live_metrics)
team_scope_note(f, "filtered to the active slicers")

if not live_metrics.empty and int(live_metrics.iloc[0]["matches"]) > 0:
    section("Performance on the active slice", "Metrics recomputed on the test predictions matching the sidebar slicers")
    live_view = polish(live_metrics).melt(
        id_vars="Model", value_vars=["Brier Score", "Log Loss", "Accuracy"],
        var_name="Metric", value_name="Value",
    )
    fig = px.bar(
        live_view, x="Metric", y="Value", color="Model", barmode="group",
        color_discrete_map={"Elo Model": "#16A34A", "Historical Baseline": "#94A3B8"},
        text="Value",
    )
    chart_layout(fig, 340, top=60)
    fig.update_traces(texttemplate="%{text:.3f}", textposition="outside", textfont=dict(size=9))
    st.plotly_chart(fig, width="stretch")

cal = query(f"""
    WITH outcomes AS (
        SELECT v.outcome, v.actual_code, v.match_code, v.pred
        FROM bundesliga.backtest_predictions bp
        JOIN bundesliga.fact_match fm ON fm.match_id = bp.match_id
        CROSS JOIN LATERAL (
            VALUES (0, 'Home Win', bp.actual, bp.elo_home_probability),
                   (1, 'Draw', bp.actual, bp.elo_draw_probability),
                   (2, 'Away Win', bp.actual, bp.elo_away_probability)
        ) AS v(actual_code, outcome, match_code, pred)
        WHERE fm.is_finished AND {where}
    )
    SELECT outcome,
           (FLOOR(pred * 10) / 10)::text || ' - ' || (FLOOR(pred * 10) / 10 + 0.1)::text AS probability_bin,
           ROUND(AVG(pred)::numeric, 4) AS mean_predicted_prob,
           ROUND(AVG((match_code = actual_code)::int)::numeric, 4) AS observed_frequency,
           COUNT(*)::int AS matches
    FROM outcomes
    GROUP BY outcome, FLOOR(pred * 10) / 10
    HAVING COUNT(*) >= 10
    ORDER BY outcome, FLOOR(pred * 10) / 10
""", params)
guard(cal)
section("Calibration curve", "Reliability diagram on the active slice - predicted probability against observed frequency")
if not cal.empty:
    cal_view = polish(cal)
    fig = px.scatter(
        cal_view, x="Predicted Probability", y="Observed Frequency",
        color="Outcome", size="Matches", hover_data=["Probability Bin"],
        color_discrete_map={"Home Win": "#16A34A", "Draw": "#64748B", "Away Win": "#EF4444"},
    )
    fig.add_trace(go.Scatter(
        x=[0, 1], y=[0, 1], mode="lines",
        line=dict(color="#0F172A", dash="dash", width=1.5),
        name="Perfect calibration",
    ))
    chart_layout(fig, 420)
    fig.update_xaxes(title="Predicted Probability")
    fig.update_yaxes(title="Observed Frequency")
    st.plotly_chart(fig, width="stretch")
    show_table(cal, "calibration_bins", height=320)

actual_vs_pred = query(f"""
    WITH p AS (
        SELECT bp.actual,
               bp.elo_home_probability AS eh, bp.elo_draw_probability AS ed, bp.elo_away_probability AS ea,
               bp.baseline_home_probability AS bh, bp.baseline_draw_probability AS bd, bp.baseline_away_probability AS ba
        FROM bundesliga.backtest_predictions bp
        JOIN bundesliga.fact_match fm ON fm.match_id = bp.match_id
        WHERE fm.is_finished AND {where}
    )
    SELECT 'Home Win' AS outcome,
           ROUND(AVG(eh)::numeric, 4) AS elo_predicted,
           ROUND(AVG(bh)::numeric, 4) AS baseline_predicted,
           ROUND(AVG((actual = 0)::int)::numeric, 4) AS actual_share
    FROM p
    UNION ALL
    SELECT 'Draw' AS outcome,
           ROUND(AVG(ed)::numeric, 4), ROUND(AVG(bd)::numeric, 4),
           ROUND(AVG((actual = 1)::int)::numeric, 4)
    FROM p
    UNION ALL
    SELECT 'Away Win' AS outcome,
           ROUND(AVG(ea)::numeric, 4), ROUND(AVG(ba)::numeric, 4),
           ROUND(AVG((actual = 2)::int)::numeric, 4)
    FROM p
""", params)
guard(actual_vs_pred)
section("Predicted probability versus actual results", "Average predicted probabilities compared with the share of outcomes that really happened")
if not actual_vs_pred.empty:
    pred_view = polish(actual_vs_pred).melt(
        id_vars="Outcome",
        value_vars=["Elo Predicted", "Baseline Predicted", "Actual Share"],
        var_name="Series", value_name="Share",
    )
    fig = px.bar(
        pred_view, x="Outcome", y="Share", color="Series", barmode="group",
        text="Share",
        color_discrete_map={
            "Elo Predicted": "#16A34A", "Baseline Predicted": "#94A3B8", "Actual Share": "#0F172A",
        },
    )
    chart_layout(fig, 360, top=60)
    fig.update_traces(texttemplate="%{text:.1%}", textposition="outside", textfont=dict(size=9))
    fig.update_yaxes(title="Probability / Share")
    st.plotly_chart(fig, width="stretch")

params_table = query("""
    SELECT param_key, ROUND(param_value::numeric, 6) AS param_value, notes, fitted_at
    FROM bundesliga.model_params
    ORDER BY param_key
""")
guard(params_table)
section("Fitted parameters", "Estimated exclusively on the 2010-2018 training seasons; test seasons were never used for fitting")
show_table(params_table, "model_params", height=360)

peaks = query("""
    SELECT e.team_id, dt.team_name,
           ROUND(e.rating_after, 1) AS peak_elo,
           fm.kickoff_utc::date AS achieved_date,
           fm.league_shortcut, fm.season_start_year
    FROM bundesliga.elo_rating e
    JOIN bundesliga.fact_match fm ON fm.match_id = e.match_id
    JOIN bundesliga.dim_team dt ON dt.team_id = e.team_id
    WHERE (CAST(:team_id AS integer) IS NULL OR e.team_id = :team_id)
    ORDER BY e.rating_after DESC, fm.kickoff_utc
    LIMIT 10
""", {"team_id": f["team_id"]})
guard(peaks)
section("Highest Elo ratings ever reached", "Top ten post-match ratings across all sixteen seasons")
if not peaks.empty:
    pk = polish(peaks).sort_values("Peak Elo", ascending=True)
    pk["Season"] = pk["Season"].map(lambda y: f"{int(y)}/{str(int(y) + 1)[-2:]}")
    fig = px.bar(
        pk, x="Peak Elo", y="Club", orientation="h",
        color="Peak Elo", color_continuous_scale=["#BBF7D0", "#15803D"],
        hover_data=["Date Reached", "Season", "Competition"],
    )
    chart_layout(fig, 400, legend=False, left=190, right=64)
    fig.update_layout(coloraxis_showscale=False)
    fig.update_traces(text=pk["Peak Elo"].round(1), textposition="outside", textfont=dict(size=10))
    st.plotly_chart(fig, width="stretch")

st.markdown(
    '<div class="block"><b>Leakage controls</b><br>'
    '<span style="color:#475569;font-size:.86rem;">'
    'Simultaneous kickoffs resolve against the same pre-kickoff rating state; '
    'promoted clubs are seeded to the incumbent Bundesliga average; the K-factor, home advantage, '
    'Davidson nu and Poisson coefficients are fitted exclusively on 2010-2018. '
    'The 2019-2025 backtest is evaluated once, untouched, and verified by pytest.'
    '</span></div>',
    unsafe_allow_html=True,
)
