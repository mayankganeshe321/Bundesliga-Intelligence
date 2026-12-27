"""Shared styling, human-readable labels, and global sidebar slicers."""

import pandas as pd
import streamlit as st

from db import database_status, has_error, query


LEAGUE_CODES = {"Bundesliga 1": "bl1", "Bundesliga 2": "bl2"}
LEAGUE_NAMES = {"bl1": "Bundesliga 1", "bl2": "Bundesliga 2"}

LABELS = {
    "position": "Position",
    "team_name": "Club",
    "opponent": "Opponent",
    "home_team": "Home Club",
    "away_team": "Away Club",
    "played": "Played",
    "won": "Wins",
    "drawn": "Draws",
    "lost": "Losses",
    "wins": "Wins",
    "draws": "Draws",
    "losses": "Losses",
    "goals_for": "Goals For",
    "goals_against": "Goals Against",
    "goal_diff": "Goal Difference",
    "goal_difference": "Goal Difference",
    "points": "Points",
    "points_per_match": "Points Per Match",
    "form_last5": "Recent Form",
    "elo": "Elo Rating",
    "elo_rating": "Elo Rating",
    "home_elo": "Home Elo",
    "away_elo": "Away Elo",
    "peak_elo": "Peak Elo",
    "rating_after": "Elo Rating",
    "rating_change": "Elo Change",
    "rating_transitions": "Rating Updates",
    "avg_elo": "Average Elo",
    "league_shortcut": "Competition",
    "season_start_year": "Season",
    "matchday": "Matchday",
    "as_of_matchday": "Matchday",
    "match_date": "Match Date",
    "kickoff_utc": "Kickoff",
    "match_role": "Venue",
    "result": "Result",
    "score": "Score",
    "matches": "Matches",
    "finished": "Finished",
    "goals": "Goals",
    "goals_per_match": "Goals Per Match",
    "goals_scored": "Goals Scored",
    "goals_conceded": "Goals Conceded",
    "home_goals": "Home Goals",
    "away_goals": "Away Goals",
    "home_goals_ft": "Home Goals",
    "away_goals_ft": "Away Goals",
    "home_goals_ht": "Home Half-Time Goals",
    "away_goals_ht": "Away Half-Time Goals",
    "minute_bucket": "Minute Interval",
    "team_goals": "Club Goals",
    "opponent_goals": "Opponent Goals",
    "home_goals_bucket": "Home Goals",
    "away_goals_bucket": "Away Goals",
    "penalties": "Penalties",
    "own_goals": "Own Goals",
    "scorer": "Scorer",
    "first_season": "First Season",
    "last_season": "Last Season",
    "home_win_pct": "Home Win %",
    "draw_pct": "Draw %",
    "away_win_pct": "Away Win %",
    "home_win_probability": "Home Win Probability %",
    "draw_probability": "Draw Probability %",
    "away_win_probability": "Away Win Probability %",
    "adjusted_diff": "Elo Advantage",
    "expected_home_goals": "Expected Home Goals",
    "expected_away_goals": "Expected Away Goals",
    "probability_pct": "Probability %",
    "home_prob_pct": "Home Win %",
    "draw_prob_pct": "Draw %",
    "away_prob_pct": "Away Win %",
    "outcome": "Outcome",
    "actual_outcome": "Actual Result",
    "elo_predicted": "Elo Predicted",
    "baseline_predicted": "Baseline Predicted",
    "actual_share": "Actual Share",
    "expected_points": "Expected Final Points",
    "title_pct": "Title Probability %",
    "top4_pct": "Top Four Probability %",
    "relegation_pct": "Relegation Probability %",
    "p_title": "Title Probability",
    "p_top4": "Top Four Probability",
    "p_relegation": "Relegation Probability",
    "n_sims": "Simulations",
    "run_at": "Simulated At",
    "avg_attendance": "Average Attendance",
    "attendance": "Attendance",
    "avg_home_goal_diff": "Average Home Goal Difference",
    "goals_conceded_per_match": "Goals Conceded Per Match",
    "cohort": "Attendance Group",
    "stadium": "Stadium",
    "city": "City",
    "model_name": "Model",
    "model": "Model",
    "data_split": "Evaluation Split",
    "brier_score": "Brier Score",
    "log_loss": "Log Loss",
    "accuracy": "Accuracy",
    "metric": "Metric",
    "score_value": "Value",
    "probability_bin": "Probability Bin",
    "mean_predicted_prob": "Predicted Probability",
    "observed_frequency": "Observed Frequency",
    "absolute_gap": "Calibration Gap",
    "param_key": "Parameter",
    "param_value": "Fitted Value",
    "notes": "Notes",
    "fitted_at": "Fitted At",
    "achieved_date": "Date Reached",
    "rule_name": "Quality Rule",
    "table_name": "Dataset",
    "severity": "Severity",
    "passed": "Status",
    "failed_rows": "Flagged Rows",
    "checked_at": "Checked At",
    "run_id": "Run",
    "check_id": "Check",
    "checks": "Checks",
    "error_failures": "Error Failures",
    "warning_failures": "Warning Failures",
    "runs": "Runs",
    "pipeline_step": "Pipeline Step",
    "step_name": "Pipeline Step",
    "status": "Status",
    "rows_extracted": "Records Extracted",
    "rows_loaded": "Records Loaded",
    "started_at": "Started",
    "finished_at": "Finished",
    "duration_sec": "Duration (Seconds)",
    "watermark": "Watermark",
    "error_message": "Error",
    "official_points": "Official Points",
    "computed_points": "Computed Points",
    "points_diff": "Points Difference",
    "official_position": "Official Position",
    "computed_position": "Computed Position",
    "validation_status": "Validation Status",
    "finished_matches": "Finished Matches",
    "missing_matches": "Missing Matches",
    "matchdays": "Matchdays",
    "total_goals": "Total Goals",
    "team_id": "Club ID",
    "streak": "Matches",
    "start_date": "Streak Start",
    "end_date": "Streak End",
    "sequence": "Match Sequence",
    "wins_label": "Wins",
    "win_rate": "Win Rate %",
    "unbeaten_rate": "Unbeaten Rate %",
    "home_points": "Home Points",
    "away_points": "Away Points",
    "home_points_per_match": "Home Points Per Match",
    "away_points_per_match": "Away Points Per Match",
    "home_goals_per_match": "Home Goals Per Match",
    "away_goals_per_match": "Away Goals Per Match",
    "label": "Category",
    "value": "Value",
}

VALUE_LABELS = {
    "bl1": "Bundesliga 1",
    "bl2": "Bundesliga 2",
    "HOME": "Home",
    "AWAY": "Away",
    "WIN": "Win",
    "DRAW": "Draw",
    "LOSS": "Loss",
    "UNKNOWN": "Unknown",
    "HOME_WIN": "Home Win",
    "AWAY_WIN": "Away Win",
    "ERROR": "Error",
    "WARN": "Warning",
    "SUCCESS": "Succeeded",
    "FAILED": "Failed",
    "RUNNING": "Running",
    "TRAIN": "Training Seasons",
    "TEST": "Test Seasons",
    "ELO_DAVIDSON": "Elo (Davidson)",
    "ELO_STACKED": "Elo + Form (Stacked ML)",
    "HISTORICAL_BASELINE": "Historical Baseline",
    "elo": "Elo Rating",
    "baseline": "Historical Baseline",
    "unbeaten": "Unbeaten",
}

SMALL_WORDS = {"and", "of", "the", "to", "in", "for", "a", "an", "per", "vs", "with", "or"}


def humanize(value):
    """Turn snake_case database identifiers into readable labels."""
    if value is None:
        return ""
    text = str(value)
    if text in VALUE_LABELS:
        return VALUE_LABELS[text]
    if "_" not in text:
        return text
    for prefix in ("sql_", "raw_", "match_", "goal_", "team_", "venue_"):
        if text.startswith(prefix):
            text = text[len(prefix):]
            break
    words = [w for w in text.replace("-", " ").split("_") if w]
    out = []
    for index, word in enumerate(words):
        upper = word.upper()
        if upper in VALUE_LABELS and len(words) <= 2:
            out.append(VALUE_LABELS[upper])
        elif index > 0 and word in SMALL_WORDS:
            out.append(word)
        elif word in ("elo", "sql", "covid", "bl1", "bl2"):
            out.append(VALUE_LABELS.get(word, word.upper() if word == "sql" else word.capitalize()))
        else:
            out.append(word.capitalize())
    return " ".join(out)


def polish(df):
    """Rename columns and map coded values so nothing looks like raw SQL output."""
    if df is None or df.empty:
        return df
    out = df.copy()
    out.columns = [
        LABELS.get(str(c), humanize(str(c))).title()
        if str(c).islower() and str(c) not in LABELS else LABELS.get(str(c), humanize(str(c)))
        for c in out.columns
    ]
    for col in out.columns:
        if out[col].dtype == bool:
            out[col] = out[col].map({True: "Passed", False: "Failed"}) if col == "Status" else out[col].map({True: "Yes", False: "No"})
        elif out[col].dtype == object or pd.api.types.is_string_dtype(out[col]):
            out[col] = out[col].map(
                lambda v: VALUE_LABELS[v] if isinstance(v, str) and v in VALUE_LABELS
                else (humanize(v) if isinstance(v, str) and "_" in v else v)
            )
    return out


def show_table(df, download_name=None, height=420):
    """Display a polished dataframe with an optional CSV download."""
    clean = polish(df)
    if clean is None or clean.empty:
        st.info("No rows match the selected filters.")
        return
    st.dataframe(clean, width="stretch", hide_index=True, height=height)
    if download_name:
        st.download_button(
            "Download table",
            clean.to_csv(index=False).encode("utf-8"),
            file_name=f"{download_name}.csv",
            mime="text/csv",
        )


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }
.stApp { background: #F8FAFC; color: #0F172A; }
section[data-testid="stSidebar"] { background: #0B1220; border-right: 1px solid #1E293B; }
section[data-testid="stSidebar"] * { color: #CBD5E1 !important; }
section[data-testid="stSidebar"] h2, section[data-testid="stSidebar"] h3 { color: #F8FAFC !important; }
section[data-testid="stSidebar"] [data-testid="stSelectbox"] > div > div,
section[data-testid="stSidebar"] [data-testid="stSlider"] > div > div { background: #162033; border: 1px solid #273449; color: #F8FAFC; }
section[data-testid="stSidebar"] label { color: #94A3B8 !important; font-size: 0.78rem; letter-spacing: .04em; }
.brand { padding: 10px 4px 16px; border-bottom: 1px solid #1E293B; margin-bottom: 14px; }
.brand-tag { display:inline-block; background:#16A34A; color:#052E16; font-size:.62rem; font-weight:800; letter-spacing:.14em; padding:3px 7px; border-radius:5px; }
.brand-title { font-size:1.22rem; font-weight:800; color:#F8FAFC !important; line-height:1.2; margin-top:8px; }
.brand-sub { font-size:.74rem; color:#64748B !important; margin-top:3px; }
.sidebar-label { font-size:.68rem; font-weight:700; letter-spacing:.12em; color:#64748B !important; text-transform:uppercase; margin:14px 0 6px; }
.hero { background:linear-gradient(120deg,#0F172A 0%,#132A3E 55%,#14532D 100%);
        color:#F8FAFC; padding:24px 28px; border-radius:16px; margin-bottom:18px; }
.hero h1 { color:#F8FAFC; margin:0 0 6px; font-size:1.85rem; font-weight:800; letter-spacing:-.02em; }
.hero p { color:#94A3B8; margin:0; font-size:.92rem; }
.hero-badge { display:inline-block; background:rgba(34,197,94,.16); color:#4ADE80; border:1px solid rgba(74,222,128,.35);
              font-size:.68rem; font-weight:700; letter-spacing:.08em; padding:3px 9px; border-radius:99px; margin-bottom:10px; }
.filter-strip { background:#ECFDF5; border:1px solid #A7F3D0; color:#065F46; padding:9px 14px;
                border-radius:10px; font-size:.82rem; font-weight:600; margin-bottom:16px; }
.section-title { font-size:1.04rem; font-weight:700; color:#0F172A; margin:6px 0 2px; }
.section-sub { font-size:.82rem; color:#64748B; margin-bottom:12px; }
.block { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px; padding:16px 18px;
         box-shadow:0 1px 3px rgba(15,23,42,.04); margin-bottom:16px; }
.stMetric { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:12px; padding:12px 14px; }
.stMetric > label { color:#64748B; font-size:.74rem; font-weight:600; }
[data-testid="stMetric"] label, .stMetric > label { white-space:normal !important; overflow-wrap:anywhere; line-height:1.25; }
[data-testid="stMetricValue"], .stMetric [data-testid="stMetricValue"] { color:#0F172A; font-size:1.2rem !important; font-weight:800; white-space:normal !important; overflow-wrap:anywhere; word-break:break-word; line-height:1.25; }
[data-testid="stMetricDelta"], .stMetric [data-testid="stMetricDelta"] { white-space:normal !important; overflow-wrap:anywhere; }
div[data-testid="stMetric"] { min-width:0; overflow:visible; }
div[data-testid="stDataFrame"] { border:1px solid #E2E8F0; border-radius:12px; }
hr { border-color:#E2E8F0; }
</style>
"""

TEAM_CANONICAL_MAP = {123: 175, 4437: 398, 1067: 66}


def canonical_team_id(team_id):
    return TEAM_CANONICAL_MAP.get(int(team_id), int(team_id))


def format_season(year):
    return f"{int(year)}/{str(int(year) + 1)[-2:]}"


def format_matchday(value):
    return "All Matchdays" if value == "ALL" else f"Matchday {int(value)}"


def parse_matchday(label):
    return "ALL" if label == "All Matchdays" else int(str(label).split()[-1])


def format_league(value):
    return "Both Competitions" if value == "ALL" else LEAGUE_NAMES.get(value, value)


def chart_layout(
    fig, height=360, legend=True, left=28, right=48, top=52, bottom=44,
    x_angle=None, x_font=10, y_font=10,
):
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=left, r=right, t=top, b=bottom),
        font=dict(color="#334155", size=11),
        showlegend=legend,
        legend=dict(orientation="h", y=1.12, x=0, font=dict(size=10)) if legend else None,
        uniformtext=dict(minsize=9, mode="hide"),
    )
    fig.update_xaxes(gridcolor="#E2E8F0", tickangle=x_angle, tickfont=dict(size=x_font))
    fig.update_yaxes(gridcolor="#E2E8F0", tickfont=dict(size=y_font))
    return fig


def setup(page_title, subtitle, badge="LIVE SQL WAREHOUSE"):
    st.set_page_config(
        page_title=f"{page_title} | Bundesliga Intelligence",
        page_icon=":soccer:",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(CSS, unsafe_allow_html=True)
    f = filters()
    st.markdown(
        f'<div class="hero"><span class="hero-badge">{badge}</span>'
        f'<h1>{page_title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )
    st.markdown(f'<div class="filter-strip">Active view: {f["view_label"]}</div>', unsafe_allow_html=True)
    return f


def team_choices(teams):
    canonical = {}
    for team_id, team_name in zip(teams["team_id"], teams["team_name"]):
        cid = canonical_team_id(team_id)
        if team_name not in canonical or cid == team_id:
            canonical[team_name] = cid
    return canonical


def filters():
    """Global sidebar slicers shared and active on every page."""
    check = query("SELECT COUNT(*) AS n FROM bundesliga.fact_match")
    if has_error(check) or check.empty:
        with st.sidebar:
            st.markdown('<div class="sidebar-label">Connection</div>', unsafe_allow_html=True)
            st.error("Database unavailable")
            st.caption(database_status())
        return {
            "league": "ALL", "league_label": "Both Competitions",
            "season": "ALL", "season_label": "All Seasons",
            "matchday": "ALL", "matchday_label": "All Matchdays",
            "team_id": None, "team_name": "All Clubs",
            "view_label": "Both Competitions · All Seasons · All Matchdays · All Clubs",
        }

    seasons = query(
        "SELECT DISTINCT season_start_year FROM bundesliga.fact_match ORDER BY season_start_year DESC"
    )
    season_labels = ["All Seasons"] + [format_season(y) for y in seasons["season_start_year"]]
    matchday_labels = ["All Matchdays"] + [f"Matchday {d}" for d in range(1, 35)]
    league_labels = ["Both Competitions", "Bundesliga 1", "Bundesliga 2"]

    with st.sidebar:
        st.markdown(
            '<div class="brand">'
            '<span class="brand-tag">DATA PRODUCT</span>'
            '<div class="brand-title">Bundesliga<br>Intelligence</div>'
            '<div class="brand-sub">2010–2025 · Bundesliga 1 &amp; 2 · OpenLigaDB</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        st.markdown('<div class="sidebar-label">Slicers · All Pages</div>', unsafe_allow_html=True)
        league_label = st.selectbox("Competition", league_labels, key="f_league")
        season_label = st.selectbox("Season", season_labels, key="f_season")
        matchday_label = st.selectbox("Matchday", matchday_labels, key="f_matchday")
        league = "ALL" if league_label == "Both Competitions" else LEAGUE_CODES[league_label]
        season = "ALL" if season_label == "All Seasons" else int(season_label.split("/")[0])
        matchday = parse_matchday(matchday_label)

        team_sql = """
            SELECT DISTINCT dt.team_id, dt.team_name
            FROM bundesliga.dim_team dt
            JOIN bundesliga.fact_match fm
              ON fm.home_team_id = dt.team_id OR fm.away_team_id = dt.team_id
            WHERE (CAST(:league AS text) IS NULL OR fm.league_shortcut = :league)
              AND (CAST(:season AS smallint) IS NULL OR fm.season_start_year = :season)
            ORDER BY dt.team_name
        """
        teams = query(team_sql, {
            "league": None if league == "ALL" else league,
            "season": None if season == "ALL" else int(season),
        })
        canonical = team_choices(teams)
        team_names = ["All Clubs"] + sorted(canonical)
        if "f_team" not in st.session_state or st.session_state["f_team"] not in team_names:
            st.session_state["f_team"] = "All Clubs"
        team_name = st.selectbox("Club", team_names, key="f_team")
        team_id = None if team_name == "All Clubs" else canonical[team_name]
        st.markdown('<div class="sidebar-label">Data Source</div>', unsafe_allow_html=True)
        st.caption("Cached OpenLigaDB files into PostgreSQL")
        st.caption("All figures come from SQL — no live API calls")

    season_label = format_season(season) if season != "ALL" else "All Seasons"
    matchday_label = f"Matchday {matchday}" if matchday != "ALL" else "All Matchdays"
    league_label = format_league(league)
    view_label = f"{league_label} · {season_label} · {matchday_label} · {team_name}"
    return {
        "league": league, "league_label": league_label,
        "season": season, "season_label": season_label,
        "matchday": matchday, "matchday_label": matchday_label,
        "team_id": team_id, "team_name": team_name,
        "view_label": view_label,
    }


def sync_matchday_to_sidebar(key):
    """Keep a page matchday slicer and the sidebar slice in sync."""
    val = st.session_state.get(key)
    st.session_state["f_matchday"] = "All Matchdays" if val == "All Matchdays" else f"Matchday {int(val)}"


def section(title, subtitle=""):
    st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)
    if subtitle:
        st.markdown(f'<div class="section-sub">{subtitle}</div>', unsafe_allow_html=True)


def where_clause(f, alias="fm", team=False):
    conditions = ["TRUE"]
    params = {}
    if f.get("league") != "ALL":
        conditions.append(f"{alias}.league_shortcut = :league")
        params["league"] = f["league"]
    if f.get("season") != "ALL":
        conditions.append(f"{alias}.season_start_year = :season")
        params["season"] = int(f["season"])
    if f.get("matchday") != "ALL":
        conditions.append(f"{alias}.matchday <= :matchday")
        params["matchday"] = int(f["matchday"])
    if team and f.get("team_id") is not None:
        conditions.append(
            f"({alias}.home_team_id = :team_id OR {alias}.away_team_id = :team_id)"
        )
        params["team_id"] = int(f["team_id"])
    return " AND ".join(conditions), params


def team_scope_note(f, scope="league-wide"):
    if f.get("team_id") is not None:
        st.caption(f"Club slice active: {f['team_name']} · other panels stay {scope}.")


def guard(df, message="Database query failed. Run the pipeline and check the database connection."):
    if has_error(df):
        st.error(message)
        st.code(df["error"].iloc[0])
        st.stop()
