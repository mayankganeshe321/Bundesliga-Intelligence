"""Pure-Python psycopg2 compatibility layer backed by pg8000."""

from urllib.parse import unquote, urlsplit

import pg8000.dbapi as _dbapi

from . import extras, sql

__version__ = "2.9.13 (pg8000 compatibility shim)"


def _parse_dsn(dsn: str) -> dict:
    parts = urlsplit(dsn)
    params = {
        "host": parts.hostname or "localhost",
        "user": unquote(parts.username) if parts.username else None,
        "password": unquote(parts.password) if parts.password else None,
        "database": parts.path.lstrip("/") or None,
    }
    if parts.port:
        params["port"] = parts.port
    return {key: value for key, value in params.items() if value is not None}


def connect(dsn=None, **kwargs):
    if dsn and "://" in dsn:
        params = _parse_dsn(dsn)
        params.update(kwargs)
        return _dbapi.connect(**params)
    return _dbapi.connect(**kwargs)
