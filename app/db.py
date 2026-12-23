"""Shared read-only database helpers for the Streamlit application."""

import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")


@st.cache_resource
def get_engine():
    url = os.getenv("DATABASE_URL")
    if not url:
        return None
    return create_engine(url, pool_pre_ping=True)


@st.cache_data(ttl=300)
def query(sql: str, params: dict | None = None) -> pd.DataFrame:
    engine = get_engine()
    if engine is None:
        return pd.DataFrame()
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
        return "DATABASE_URL is missing from .env"
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return ""
    except Exception as error:
        return str(error)
