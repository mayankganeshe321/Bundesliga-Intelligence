"""Shared read-only database helpers for the Streamlit application."""

import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")


def _database_url() -> str | None:
    url = os.getenv("DATABASE_URL")
    if url:
        return url
    try:
        return st.secrets.get("DATABASE_URL")
    except FileNotFoundError:
        return None


def _candidate_urls(url: str) -> list[str]:
    """Return driver URL candidates, preferring the configured one."""
    candidates = [url]
    if url.startswith("postgresql+psycopg2://"):
        pg8000_url = url.replace(
            "postgresql+psycopg2://", "postgresql+pg8000://", 1
        )
        candidates.append(pg8000_url)
    elif url.startswith("postgresql://"):
        base = url[len("postgresql://"):]
        candidates = [
            f"postgresql+psycopg2://{base}",
            f"postgresql+pg8000://{base}",
        ]
    return candidates


@st.cache_resource
def _get_engine_cached(url: str):
    last_error = None
    for candidate in _candidate_urls(url):
        try:
            engine = create_engine(candidate, pool_pre_ping=True)
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return engine, ""
        except Exception as error:
            last_error = error
            continue
    return None, str(last_error)


def get_engine():
    url = _database_url()
    if not url:
        st.session_state.pop("_db_last_error", None)
        return None
    engine, error = _get_engine_cached(url)
    if engine is None:
        st.session_state["_db_last_error"] = error
        return None
    st.session_state.pop("_db_last_error", None)
    return engine


@st.cache_data(ttl=300)
def query(sql: str, params: dict | None = None) -> pd.DataFrame:
    engine = get_engine()
    if engine is None:
        message = st.session_state.get(
            "_db_last_error",
            "DATABASE_URL is missing from .env or no working DB driver is available.",
        )
        return pd.DataFrame({"error": [message]})
    try:
        with engine.connect() as connection:
            return pd.read_sql(text(sql), connection, params=params)
    except Exception as error:
        return pd.DataFrame({"error": [str(error)]})


def has_error(df: pd.DataFrame) -> bool:
    return "error" in df.columns


def database_status() -> str:
    engine = get_engine()
    if engine is None:
        return st.session_state.get(
            "_db_last_error",
            "DATABASE_URL is missing from .env or no working DB driver is available.",
        )
    return ""
