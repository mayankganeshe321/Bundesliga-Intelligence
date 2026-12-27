# Bundesliga Match Intelligence

An end-to-end Bundesliga analytics platform built with OpenLigaDB, PostgreSQL,
Python, Streamlit and Plotly. The warehouse covers 2010–2025 for Bundesliga
and 2. Bundesliga, rebuilds standings, calculates Elo ratings, and supports
Monte Carlo season simulations.

## Quick start

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

Copy-Item .env.example .env
# Set a private POSTGRES_PASSWORD in .env and use the same value in DATABASE_URL.
docker compose up -d

python -m src.pipeline --mode full
streamlit run app/Home.py
```

Docker Compose maps PostgreSQL to port `5433` by default to avoid conflicting
with a local PostgreSQL service. Change `POSTGRES_PORT` in `.env` if needed.
To use an existing PostgreSQL server instead, set `DATABASE_URL` in `.env` to
that server and skip `docker compose up -d`.

## Streamlit Community Cloud

In the app's **Settings → Secrets**, add the PostgreSQL connection string as a
root-level secret. Keep the URL private and do not commit it to the repository:

```toml
DATABASE_URL = "postgresql://USER:PASSWORD@HOST:PORT/DATABASE"
```

The app reads `DATABASE_URL` from Streamlit secrets on Cloud and from `.env`
when running locally.

## Data pipeline

```powershell
# Rebuild the warehouse, models, quality checks and marts from cached raw data.
python -m src.pipeline --mode full

# Fetch missing raw seasons and refresh changed matchdays in an active season.
python -m src.pipeline --mode incremental

# Force a fresh API download for every configured season.
python -m src.pipeline --refresh
```

Raw responses are cached under `data/raw/`. Once cached, a full warehouse
rebuild does not depend on the API. Incremental mode leaves completed
historical seasons untouched and checks active latest-season matchdays.
Pipeline step status, row counts, data-quality results and watermarks are
available on the Data Health page.

## Tests

```powershell
python -m pytest -q
```

## Project structure

- `src/extract` - API caching and incremental extraction
- `src/transform` - JSON flattening and cleaned CSV exports
- `src/load` - PostgreSQL upserts and run logging
- `src/quality` - raw and processed data-quality checks
- `src/models` - Elo, backtesting and Monte Carlo work
- `sql/` - schema, indexes and analytical SQL
- `app/` - SQL-only Streamlit application
- `docs/` - data dictionary and project report
- `data/raw/` - cached API responses
- `data/processed/` - reproducible transformation outputs
- `reports/data_quality/` - generated quality reports
