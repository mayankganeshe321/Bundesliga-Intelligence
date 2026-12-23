import streamlit as st

from db import database_status, has_error, query


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }
.stApp { background: #F8FAFC; color: #0F172A; }
section[data-testid="stSidebar"] { background: #0B1220; border-right: 1px solid #1E293B; }
section[data-testid="stSidebar"] * { color: #CBD5E1 !important; }
section[data-testid="stSidebar"] h2, section[data-testid="stSidebar"] h3 { color: #F8FAFC !important; }
section[data-testid="stSidebar"] [data-testid="stSelectbox"] > div > div { background: #162033; border: 1px solid #273449; color: #F8FAFC; }
section[data-testid="stSidebar"] [data-testid="stSelectbox"] label { color: #94A3B8 !important; font-size: 0.78rem; letter-spacing: .06em; text-transform: uppercase; }
.brand { padding: 10px 4px 16px; border-bottom: 1px solid #1E293B; margin-bottom: 14px; }
.brand-tag { display:inline-block; background:#16A34A; color:#052E16; font-size:.62rem; font-weight:800; letter-spacing:.14em; padding:3px 7px; border-radius:5px; }
.brand-title { font-size:1.22rem; font-weight:800; color:#F8FAFC !important; line-height:1.2; margin-top:8px; }
.brand-sub { font-size:.74rem; color:#64748B !important; margin-top:3px; }
.sidebar-label { font-size:.68rem; font-weight:700; letter-spacing:.12em; color:#64748B !important; text-transform:uppercase; margin:14px 0 6px; }
.hero { background:linear-gradient(120deg,#0F172A 0%,#132A3E 55%,#14532D 100%);
        color:#F8FAFC; padding:24px 28px; border-radius:16px; margin-bottom:22px; }
.hero h1 { color:#F8FAFC; margin:0 0 6px; font-size:1.85rem; font-weight:800; letter-spacing:-.02em; }
.hero p { color:#94A3B8; margin:0; font-size:.92rem; }
.hero-badge { display:inline-block; background:rgba(34,197,94,.16); color:#4ADE80; border:1px solid rgba(74,222,128,.35);
              font-size:.68rem; font-weight:700; letter-spacing:.08em; padding:3px 9px; border-radius:99px; margin-bottom:10px; }
.section-title { font-size:1.02rem; font-weight:700; color:#0F172A; margin:6px 0 2px; }
.section-sub { font-size:.82rem; color:#64748B; margin-bottom:14px; }
.block { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px; padding:16px 18px;
         box-shadow:0 1px 3px rgba(15,23,42,.04); margin-bottom:16px; }
.stMetric { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:12px; padding:12px 14px; }
.stMetric > label { color:#64748B; font-size:.74rem; font-weight:600; }
.stMetric > div > div { color:#0F172A; font-size:1.55rem; font-weight:800; }
div[data-testid="stDataFrame"] { border:1px solid #E2E8F0; border-radius:12px; }
hr { border-color:#E2E8F0; }
</style>
"""


def setup(page_title, subtitle, badge="POSTGRESQL · SQL ONLY"):
    st.set_page_config(
        page_title=f"{page_title} | Bundesliga Intelligence",
        page_icon=":soccer:",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(CSS, unsafe_allow_html=True)
    with st.sidebar:
        st.markdown(
            '<div class="brand">'
            '<span class="brand-tag">DATA PRODUCT</span>'
            '<div class="brand-title">Bundesliga<br>Intelligence</div>'
            '<div class="brand-sub">2010–2025 · bl1 + bl2 · OpenLigaDB</div>'
            '</div>',
            unsafe_allow_html=True,
        )
    st.markdown(
        f'<div class="hero"><span class="hero-badge">{badge}</span>'
        f'<h1>{page_title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )
    return filters()


def filters():
    check = query("SELECT COUNT(*) AS n FROM bundesliga.fact_match")
    if has_error(check) or check.empty:
        with st.sidebar:
            st.markdown(
                '<div class="sidebar-label">CONNECTION</div>',
                unsafe_allow_html=True,
            )
            st.error("Database unavailable")
            st.caption(database_status())
        return {"league": "ALL", "season": "ALL", "matchday": "ALL",
                "team_id": None, "team_name": "ALL"}

    with st.sidebar:
        st.markdown(
            '<div class="sidebar-label">GLOBAL FILTERS</div>',
            unsafe_allow_html=True,
        )
        league = st.selectbox("Competition", ["ALL", "bl1", "bl2"], key="f_league")
        seasons = query(
            "SELECT DISTINCT season_start_year FROM bundesliga.fact_match "
            "ORDER BY season_start_year DESC"
        )
        season_options = ["ALL"] + [int(y) for y in seasons["season_start_year"]]
        season = st.selectbox("Season", season_options, key="f_season")
        matchday = st.selectbox("Matchday", ["ALL"] + list(range(1, 35)), key="f_matchday")

        team_sql = """
            SELECT DISTINCT dt.team_id, dt.team_name
            FROM bundesliga.dim_team dt
            JOIN bundesliga.fact_match fm
              ON fm.home_team_id = dt.team_id OR fm.away_team_id = dt.team_id
            WHERE (CAST(:league AS text) IS NULL OR fm.league_shortcut = :league)
              AND (CAST(:season AS smallint) IS NULL OR fm.season_start_year = :season)
            ORDER BY dt.team_name
        """
        teams = query(
            team_sql,
            {
                "league": None if league == "ALL" else league,
                "season": None if season == "ALL" else int(season),
            },
        )
        team_names = ["ALL"] + (teams["team_name"].tolist() if not teams.empty else [])
        team_name = st.selectbox("Team", team_names, key="f_team")
        team_id = None
        if team_name != "ALL" and not teams.empty:
            team_id = int(teams.loc[teams["team_name"] == team_name, "team_id"].iloc[0])
        st.markdown(
            '<div class="sidebar-label">PIPELINE</div>',
            unsafe_allow_html=True,
        )
        st.caption("Source: cached OpenLigaDB API → PostgreSQL")
        st.caption("Run `python -m src.pipeline --mode full` to refresh")
    return {
        "league": league,
        "season": season,
        "matchday": matchday,
        "team_id": team_id,
        "team_name": team_name,
    }


def section(title, subtitle=""):
    st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)
    if subtitle:
        st.markdown(f'<div class="section-sub">{subtitle}</div>', unsafe_allow_html=True)


def where_clause(f, alias="fm"):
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
    return " AND ".join(conditions), params


def guard(df, message="Database query failed. Run the pipeline and check DATABASE_URL."):
    if has_error(df):
        st.error(message)
        st.code(df["error"].iloc[0])
        st.stop()


def show_table(df, download_name=None, height=420):
    if df is None or df.empty:
        st.info("No rows match the selected filters.")
        return
    st.dataframe(df, use_container_width=True, hide_index=True, height=height)
    if download_name:
        st.download_button(
            "Download CSV",
            df.to_csv(index=False).encode("utf-8"),
            file_name=f"{download_name}.csv",
            mime="text/csv",
        )
