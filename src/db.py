"""Database connection helpers shared by the pipeline and the Streamlit app."""

import os
from pathlib import Path

import psycopg2
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "bundesliga"

load_dotenv(PROJECT_ROOT / ".env")


def get_database_url():
    url = os.getenv("DATABASE_URL")
    if not url:
        raise EnvironmentError(
            "DATABASE_URL is missing. Copy .env.example to .env and set it."
        )
    return url.replace("postgresql+psycopg2://", "postgresql://").replace(
        "postgresql+pg8000://", "postgresql://"
    )


def connect():
    """Return a psycopg2 connection using DATABASE_URL from .env."""
    return psycopg2.connect(get_database_url())
