import plotly.express as px
import streamlit as st

from db import query
from ui import guard, section, setup, show_table


f = setup(
    "Title Race & Relegation",
    "10,000 vectorised Poisson Monte Carlo simulations per cut-off matchday — probabilities sum to 100% for the title and 300% across three relegation slots.",
    badge="10,000 RUNS · VECTORISED MONTE CARLO",
)

options = query("""
    SELECT league_shortcut, season_start_year,
           COUNT(DISTINCT as_of_matchday) AS cutoffs,
           MAX(n_sims) AS n_sims
    FROM bundesliga.sim_results
    GROUP BY 1, 2
    ORDER BY season_start_year DESC, league_shortcut
""")
guard(options)
if options.empty:
    st.info("No simulation results loaded. Run the full pipeline.")
    st.stop()

leagues = sorted(options["league_shortcut"].unique())
league = f["league"] if f["league"] in leagues else leagues[0]
seasons = sorted(
    options.loc[options["league_shortcut"] == league, "season_start_year"].unique(),
    reverse=True,
)
season = f["season"] if f["season"] in seasons else seasons[0]
matchdays = query("""
    SELECT DISTINCT as_of_matchday FROM bundesliga.sim_results
    WHERE league_shortcut = :league AND season_start_year = :season
    ORDER BY as_of_matchday
""", {"league": league, "season": int(season)})
guard(matchdays)
matchday = st.slider(
    "Cut-off matchday",
    int(matchdays["as_of_matchday"].min()),
    int(matchdays["as_of_matchday"].max()),
    int(matchdays["as_of_matchday"].max()) if f["matchday"] == "ALL"
    else min(int(f["matchday"]), int(matchdays["as_of_matchday"].max())),
)

sim = query("""
    SELECT sr.league_shortcut, sr.season_start_year, sr.as_of_matchday,
           dt.team_name, sr.expected_points,
           ROUND((sr.p_title * 100)::numeric, 2) AS title_pct,
           ROUND((sr.p_top4 * 100)::numeric, 2) AS top4_pct,
           ROUND((sr.p_relegation * 100)::numeric, 2) AS relegation_pct,
           sr.n_sims, sr.run_at
    FROM bundesliga.sim_results sr
    JOIN bundesliga.dim_team dt ON dt.team_id = sr.team_id
    WHERE sr.league_shortcut = :league
      AND sr.season_start_year = :season
    ORDER BY sr.as_of_matchday, sr.p_title DESC
""", {"league": league, "season": int(season)})
guard(sim)

snapshot = sim.loc[sim["as_of_matchday"] == matchday].sort_values("title_pct", ascending=False)
if snapshot.empty:
    st.info("No simulation snapshot for this cut-off.")
    st.stop()

k1, k2, k3, k4 = st.columns(4)
k1.metric("Title favourite", snapshot.iloc[0]["team_name"],
          delta=f"{snapshot.iloc[0]['title_pct']:.1f}% title")
k2.metric("Cut-off matchday", matchday)
k3.metric("Runs per scenario", f"{int(snapshot.iloc[0]['n_sims']):,}")
k4.metric("Top-4 probability sum", f"{snapshot['top4_pct'].sum():.1f}%")

metric = st.radio(
    "Projection", ["title_pct", "top4_pct", "relegation_pct"],
    horizontal=True,
    format_func=lambda x: {
        "title_pct": "Champion probability",
        "top4_pct": "Top-4 probability",
        "relegation_pct": "Relegation probability",
    }[x],
)

section(
    f"{league.upper()} {season} — probability evolution",
    f"Top 10 clubs by probability at matchday {matchday}",
)
top_teams = snapshot.head(10)["team_name"].tolist()
trend = sim.loc[sim["team_name"].isin(top_teams)]
fig = px.line(
    trend, x="as_of_matchday", y=metric, color="team_name", markers=True,
    hover_data=["expected_points"],
)
fig.update_traces(line_width=2.2)
fig.update_layout(
    height=430, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    margin=dict(l=8, r=8, t=8, b=8), font=dict(color="#334155", size=11),
    legend=dict(orientation="h", y=1.02, x=0),
)
fig.update_xaxes(gridcolor="#E2E8F0", title="Cut-off matchday")
fig.update_yaxes(gridcolor="#E2E8F0", title="Probability (%)")
st.plotly_chart(fig, use_container_width=True)

section(
    f"Snapshot at matchday {matchday}",
    "Expected final points and probability of each outcome",
)
show_table(
    snapshot[[
        "team_name", "expected_points", "title_pct", "top4_pct", "relegation_pct",
    ]].reset_index(drop=True),
    f"sim_{league}_{season}_md{matchday}",
    height=520,
)
