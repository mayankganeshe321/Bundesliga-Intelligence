import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from db import query
from ui import guard, section, setup, show_table


setup(
    "Model Report Card",
    "Honest 2010–2018 training / 2019–2025 untouched test evaluation, calibration and fitted parameters.",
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
    st.info("No model metrics loaded. Run `python -m src.pipeline --mode full`.")
    st.stop()

test = metrics.loc[metrics["data_split"] == "TEST"].set_index("model_name")
elo_brier = float(test.loc["ELO_DAVIDSON", "brier_score"])
base_brier = float(test.loc["HISTORICAL_BASELINE", "brier_score"])
improvement = (base_brier - elo_brier) / base_brier * 100
k1, k2, k3, k4 = st.columns(4)
k1.metric("Test Brier (Elo)", f"{elo_brier:.4f}")
k2.metric("Test Brier (baseline)", f"{base_brier:.4f}")
k3.metric("Brier improvement", f"{improvement:.1f}%", delta="vs expanding H/D/A baseline")
k4.metric("Test accuracy", f"{float(test.loc['ELO_DAVIDSON', 'accuracy']):.1%}")

section("Train / test comparison", "Davidson three-outcome Elo vs strictly earlier historical frequencies")
show_table(metrics, "model_metrics", height=220)

cal = query("""
    SELECT model_name, outcome, probability_bin, matches,
           ROUND(mean_predicted_prob::numeric, 4) AS mean_predicted_prob,
           ROUND(observed_frequency::numeric, 4) AS observed_frequency,
           ROUND(absolute_gap::numeric, 4) AS absolute_gap
    FROM bundesliga.calibration_bins
    ORDER BY outcome, probability_bin
""")
guard(cal)
section("Reliability diagram", "Ten equal-width bins per outcome on the untouched 2019–2025 test window")
if not cal.empty:
    fig = px.scatter(
        cal, x="mean_predicted_prob", y="observed_frequency",
        color="outcome", size="matches", hover_data=["probability_bin", "absolute_gap"],
        color_discrete_map={
            "HOME_WIN": "#16A34A", "DRAW": "#64748B", "AWAY_WIN": "#EF4444",
        },
    )
    fig.add_trace(go.Scatter(
        x=[0, 1], y=[0, 1], mode="lines",
        line=dict(color="#0F172A", dash="dash", width=1.5),
        name="Perfect calibration",
    ))
    fig.update_layout(
        height=400, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=8, b=8), font=dict(color="#334155", size=11),
        legend=dict(orientation="h", y=1.02, x=0),
    )
    fig.update_xaxes(gridcolor="#E2E8F0", title="Mean predicted probability")
    fig.update_yaxes(gridcolor="#E2E8F0", title="Observed frequency")
    st.plotly_chart(fig, use_container_width=True)
    show_table(cal, "calibration_bins", height=340)

params = query("""
    SELECT param_key, ROUND(param_value::numeric, 6) AS param_value, notes, fitted_at
    FROM bundesliga.model_params
    ORDER BY param_key
""")
guard(params)
section("Fitted parameters", "All parameters estimated on 2010–2018 only; test seasons were never used for fitting")
show_table(params, "model_params", height=360)

peaks = query("""
    SELECT e.team_id, dt.team_name,
           ROUND(e.rating_after, 1) AS peak_elo,
           fm.kickoff_utc::date AS achieved_date,
           fm.league_shortcut, fm.season_start_year, fm.match_id
    FROM bundesliga.elo_rating e
    JOIN bundesliga.fact_match fm ON fm.match_id = e.match_id
    JOIN bundesliga.dim_team dt ON dt.team_id = e.team_id
    ORDER BY e.rating_after DESC, fm.kickoff_utc
    LIMIT 10
""")
guard(peaks)
section("Top 10 Elo peaks in history", "Highest post-match ratings across all 16 seasons")
show_table(peaks, "elo_peaks", height=320)

st.markdown(
    '<div class="block"><b>Leakage controls</b><br>'
    '<span style="color:#475569;font-size:.86rem;">'
    'Simultaneous kickoffs resolve against the same pre-kickoff rating state; '
    'promoted clubs are seeded to the incumbent Bundesliga average; K-factor, home advantage, '
    'Davidson nu and Poisson coefficients are fitted exclusively on 2010–2018. '
    'The 2019–2025 backtest is evaluated once, untouched, and verified by pytest.'
    '</span></div>',
    unsafe_allow_html=True,
)
