"""One-command Bundesliga Match Intelligence ETL, quality and modelling runner."""

import argparse
import time
from pathlib import Path

import pandas as pd

from src.db import PROJECT_ROOT, connect
from src.extract.fetch_matches import (
    fetch_incremental_matchdays,
    fetch_seasons,
    fetch_standings,
)
from src.load.warehouse import (
    finish_run,
    get_watermark,
    init_schema,
    load_core,
    load_models,
    refresh_marts,
    start_run,
)
from src.models.backtest import build_backtest, fit_poisson_goal_model
from src.models.ratings import calculate_elo_history, fit_parameters
from src.models.simulate import N_SIMS, simulate_season
from src.quality.dq import run_quality_checks
from src.quality.validate_raw import validate_raw_files, print_summary
from src.transform.prepare_warehouse import prepare_warehouse
from src.transform.transform_goals import transform_goals
from src.transform.transform_matches import transform_all_matches
from src.transform.transform_teams import transform_teams


RAW_DIR = PROJECT_ROOT / "data" / "raw"
STANDINGS_DIR = RAW_DIR / "standings"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

LEAGUES = ["bl1", "bl2"]
SEASONS = list(range(2010, 2026))
LATEST_SEASON = 2025
RETRY_ATTEMPTS = 3

EXPECTED_COUNTS = {
    "dim_team.csv": ("team_id", 55),
    "dim_venue_final.csv": ("venue_id", 274),
    "fact_match.csv": ("match_id", 9792),
    "fact_goal.csv": ("goal_id", 27983),
}

SIMULATION_TARGETS = [
    (league, season)
    for league, seasons in [("bl1", [2023, 2024, 2025]), ("bl2", [2025])]
    for season in seasons
]


def retry_step(step_name, func, attempts=RETRY_ATTEMPTS):
    """Run a pipeline step with bounded retries and exponential delay."""
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            return func()
        except Exception as error:
            last_error = error
            print(f"[{step_name}] attempt {attempt}/{attempts} failed: {error}")
            if attempt < attempts:
                time.sleep(attempt)
    raise RuntimeError(f"Step '{step_name}' failed after {attempts} attempts") from last_error


def _count_rows(value):
    if isinstance(value, pd.DataFrame):
        return len(value)
    if isinstance(value, dict):
        return sum(
            item if isinstance(item, int) else len(item)
            for item in value.values()
            if isinstance(item, (int, pd.DataFrame))
        )
    if isinstance(value, (tuple, list)):
        return sum(_count_rows(item) or 0 for item in value)
    if isinstance(value, int):
        return value
    return None


def run_logged_step(conn, step_name, func, watermark=None,
                    extracted_rows=False):
    """Retry a pipeline step and persist its result in etl_run_log."""
    run_id = start_run(conn, step_name, watermark=watermark)
    try:
        result = retry_step(step_name, func)
        row_count = _count_rows(result)
        finish_run(
            conn,
            run_id,
            "SUCCESS",
            rows_loaded=None if extracted_rows else row_count,
            rows_extracted=row_count if extracted_rows else None,
            watermark=watermark,
        )
        return result
    except Exception as error:
        conn.rollback()
        finish_run(
            conn, run_id, "FAILED",
            error_message=str(error)[:4000], watermark=watermark,
        )
        raise


def extract(mode="full", refresh=False, delay=1):
    """Cache raw responses; incremental runs refresh changed latest-season rounds."""
    missing_matches = [
        (league, season)
        for league in LEAGUES
        for season in SEASONS
        if not (RAW_DIR / f"{league}_{season}.json").exists()
    ]
    missing_standings = [
        (league, season)
        for league in LEAGUES
        for season in SEASONS
        if not (STANDINGS_DIR / f"{league}_{season}_standings.json").exists()
    ]
    targets = missing_matches
    if refresh:
        targets = [(l, s) for l in LEAGUES for s in SEASONS]

    results = []
    if targets:
        results.extend(fetch_seasons(
            leagues=LEAGUES,
            seasons=SEASONS,
            raw_dir=RAW_DIR,
            refresh=refresh,
            delay=delay,
        ) if refresh else [
            _fetch_one(league, season, delay) for league, season in targets
        ])
    if mode == "incremental" and not refresh:
        for league in LEAGUES:
            path = RAW_DIR / f"{league}_{LATEST_SEASON}.json"
            if path.exists():
                cached_matches = pd.read_json(path)
                if not cached_matches.empty and not cached_matches[
                    "matchIsFinished"
                ].fillna(False).astype(bool).all():
                    results.append(fetch_incremental_matchdays(
                        league=league,
                        season=LATEST_SEASON,
                        raw_dir=RAW_DIR,
                        delay=delay,
                    ))

    standings_targets = (
        [(l, s) for l in LEAGUES for s in SEASONS]
        if refresh else missing_standings
    )
    for league, season in standings_targets:
        results.append(fetch_standings(league, season, raw_dir=RAW_DIR, delay=delay))

    errors = [r for r in results if r["status"] == "ERROR"]
    if errors:
        raise RuntimeError(f"Extraction errors: {errors}")
    print(f"[EXTRACT] cached match files ready; fetched {len(results)} responses")
    return len(results)


def _fetch_one(league, season, delay):
    from src.extract.fetch_matches import fetch_season
    return fetch_season(league, season, raw_dir=RAW_DIR, delay=delay)


def validate_raw_data():
    results = validate_raw_files(
        raw_dir=RAW_DIR, expected_matches=306, require_all_finished=True
    )
    print_summary(results)
    expected = {f"{l}_{s}.json" for l in LEAGUES for s in SEASONS}
    actual = {r["file"] for r in results}
    failed = [r["file"] for r in results if r["status"] != "PASS"]
    if missing := sorted(expected - actual):
        raise RuntimeError(f"Missing raw season files: {missing}")
    if failed or len(results) != len(expected):
        raise RuntimeError(f"Raw validation failed: {failed}")
    return len(results)


def transform_data():
    transform_all_matches(raw_dir=RAW_DIR, output_path=PROCESSED_DIR / "fact_match.csv")
    transform_teams(raw_dir=RAW_DIR, output_path=PROCESSED_DIR / "dim_team.csv")
    if not (PROCESSED_DIR / "dim_venue_final.csv").is_file():
        raise FileNotFoundError(
            f"Curated venue dimension missing: {PROCESSED_DIR / 'dim_venue_final.csv'}"
        )
    transform_goals(
        raw_dir=RAW_DIR,
        output_dir=PROCESSED_DIR,
        reference_dir=PROCESSED_DIR,
    )
    tables = prepare_warehouse(PROCESSED_DIR, STANDINGS_DIR)
    return tables


def validate_processed_data():
    total_rows = 0
    for filename, (key, expected_rows) in EXPECTED_COUNTS.items():
        path = PROCESSED_DIR / filename
        df = pd.read_csv(path, low_memory=False)
        if len(df) != expected_rows or df[key].isna().any() or df[key].duplicated().any():
            raise ValueError(
                f"{filename}: expected {expected_rows} unique rows, found {len(df)}"
            )
        total_rows += len(df)
    print("[TRANSFORM] processed CSV validation PASS")
    return total_rows


def build_model_artifacts(tables):
    """Fit on 2010-2018, compute Elo/backtest/Poisson and season simulations."""
    matches = tables["fact_match"]
    params = fit_parameters(matches)
    k_factor = params["k_factor"]
    home_advantage = params["home_advantage"]
    print(
        f"[MODEL] Fitted on 2010-2018: K={k_factor}, "
        f"home_advantage={home_advantage}, MSE={params['mse']:.6f}"
    )

    elo = calculate_elo_history(matches, k_factor, home_advantage)
    predictions, metrics, calibration, backtest_params = build_backtest(
        matches, elo, home_advantage
    )
    poisson = fit_poisson_goal_model(matches, elo, home_advantage)
    print(
        "[MODEL] Test Brier (ELO_DAVIDSON): "
        f"{metrics.query('model_name == \"ELO_DAVIDSON\" and data_split == \"TEST\"')['brier_score'].iloc[0]:.5f}"
    )

    all_params = {
        "k_factor": k_factor,
        "home_advantage": home_advantage,
        "training_mse": params["mse"],
        "davidson_nu": backtest_params["davidson_nu"],
        "train_start": backtest_params["train_start"],
        "train_end": backtest_params["train_end"],
        "test_start": backtest_params["test_start"],
        "test_end": backtest_params["test_end"],
        **{f"poisson_{k}": v for k, v in poisson.items()},
    }

    sim_frames = []
    for league, season in SIMULATION_TARGETS:
        for matchday in range(1, 35):
            sim_frames.append(simulate_season(
                matches=matches,
                elo=elo,
                poisson_params=poisson,
                league=league,
                season=season,
                as_of_matchday=matchday,
                home_advantage=home_advantage,
                n_sims=N_SIMS,
            ))
    sim_results = pd.concat(sim_frames, ignore_index=True)
    print(f"[MODEL] Simulated {len(sim_results):,} team-matchday rows ({N_SIMS:,} runs each)")
    return elo, all_params, predictions, metrics, calibration, sim_results


def run_pipeline(mode="full", load_database=True, refresh=False, delay=1):
    print("=" * 74)
    print(f"BUNDESLIGA MATCH INTELLIGENCE — {mode.upper()} PIPELINE")
    print("=" * 74)

    if not load_database:
        retry_step(
            "extract",
            lambda: extract(mode=mode, refresh=refresh, delay=delay),
        )
        retry_step("validate_raw", validate_raw_data)
        retry_step("transform", transform_data)
        retry_step("validate_processed", validate_processed_data)
        print("Local transform complete; database load skipped (--no-load).")
        return

    conn = connect()
    try:
        init_schema(conn)
        watermark = get_watermark(conn)
        run_logged_step(
            conn,
            "schema_init",
            lambda: init_schema(conn),
            watermark=watermark,
        )
        run_logged_step(
            conn,
            "extract",
            lambda: extract(mode=mode, refresh=refresh, delay=delay),
            watermark=watermark,
            extracted_rows=True,
        )
        run_logged_step(
            conn, "validate_raw", validate_raw_data, watermark=watermark
        )
        tables = run_logged_step(
            conn, "transform", transform_data, watermark=watermark
        )
        run_logged_step(
            conn,
            "validate_processed",
            validate_processed_data,
            watermark=watermark,
        )

        changed_ids = None
        if mode == "incremental" and watermark is not None:
            matches = pd.read_csv(PROCESSED_DIR / "fact_match.csv", low_memory=False)
            updates = pd.to_datetime(matches["last_update_utc"], utc=True, errors="coerce")
            changed = matches.loc[
                updates.isna() | (updates > pd.Timestamp(watermark))
                | ~matches["is_finished"].astype(str).str.lower().isin(["true", "1"]),
                "match_id",
            ]
            changed_ids = changed.tolist()

        counts = run_logged_step(
            conn,
            "load_core",
            lambda: load_core(conn, tables, changed_ids),
            watermark=watermark,
        )
        print(f"[LOAD] core upserts complete: {counts}")

        def build_and_load_models():
            artifacts = build_model_artifacts(tables)
            return load_models(conn, *artifacts)

        model_counts = run_logged_step(
            conn,
            "models_and_simulations",
            build_and_load_models,
            watermark=watermark,
        )
        print(f"[MODELS] persisted: {model_counts}")

        quality_run_id = start_run(
            conn, "quality_checks", watermark=watermark
        )
        try:
            error_failures, warning_failures, total_checks = retry_step(
                "quality_checks",
                lambda: run_quality_checks(
                    conn,
                    quality_run_id,
                    PROCESSED_DIR,
                    PROJECT_ROOT / "reports" / "data_quality",
                    RAW_DIR,
                ),
            )
            finish_run(
                conn,
                quality_run_id,
                "FAILED" if error_failures else "SUCCESS",
                rows_loaded=total_checks,
                error_message=(
                    f"{error_failures} ERROR data-quality rules failed"
                    if error_failures else None
                ),
                watermark=watermark,
            )
        except Exception as error:
            conn.rollback()
            finish_run(
                conn, quality_run_id, "FAILED",
                error_message=str(error)[:4000], watermark=watermark,
            )
            raise
        print(
            f"[QUALITY] {total_checks} checks persisted: "
            f"{error_failures} ERROR failures, {warning_failures} WARN failures"
        )
        if error_failures:
            raise RuntimeError(
                f"{error_failures} ERROR data-quality rules failed; "
                "mart refresh stopped."
            )

        run_logged_step(
            conn,
            "mart_refresh",
            lambda: refresh_marts(conn),
            watermark=watermark,
        )
        print("[MART] mart_standings and mart_elo_latest refreshed")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    print("\nPIPELINE COMPLETED SUCCESSFULLY.")


def main():
    parser = argparse.ArgumentParser(
        description="Run the Bundesliga Match Intelligence pipeline."
    )
    parser.add_argument("--mode", choices=["full", "incremental"], default="full")
    parser.add_argument("--no-load", action="store_true",
                        help="Run extraction and transforms without PostgreSQL.")
    parser.add_argument("--refresh", action="store_true",
                        help="Re-fetch all raw API responses.")
    parser.add_argument("--delay", type=float, default=1)
    args = parser.parse_args()

    if args.delay < 0:
        parser.error("--delay cannot be negative")

    if args.refresh:
        run_pipeline(mode="full", load_database=not args.no_load,
                     refresh=True, delay=args.delay)
    else:
        run_pipeline(mode=args.mode, load_database=not args.no_load,
                     delay=args.delay)


if __name__ == "__main__":
    main()
