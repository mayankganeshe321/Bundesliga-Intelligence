import numpy as np
import pandas as pd
from psycopg2 import sql
import pytest

from src.load import load_postgres as lp


def test_prepare_dataframe_reads_csv(tmp_path, monkeypatch):
    pd.DataFrame({"id": [1, 2]}).to_csv(
        tmp_path / "test.csv", index=False
    )
    monkeypatch.setattr(lp, "DATA_DIR", tmp_path)

    df = lp.prepare_dataframe("test.csv")

    assert df["id"].tolist() == [1, 2]


def test_prepare_dataframe_rejects_missing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(lp, "DATA_DIR", tmp_path)

    with pytest.raises(FileNotFoundError):
        lp.prepare_dataframe("missing.csv")


def test_clean_dataframe_converts_nulls_and_numpy_values():
    df = pd.DataFrame({
        "number": [np.int64(10), np.nan],
        "text": ["Bayern", None],
    })

    records = lp.clean_dataframe(df)

    assert records == [(10, "Bayern"), (None, None)]


def test_clean_dataframe_converts_timestamps():
    timestamp = pd.Timestamp("2025-01-01 12:00:00")
    df = pd.DataFrame({"date": [timestamp]})

    records = lp.clean_dataframe(df)

    assert records[0][0] == timestamp.to_pydatetime()


def test_convert_nullable_integer():
    df = pd.DataFrame({"attendance": [100, np.nan, 200]})

    result = lp.convert_nullable_integer(df, ["attendance"])

    assert result["attendance"].tolist() == [100, None, 200]


def test_convert_nullable_integer_rejects_invalid_values():
    df = pd.DataFrame({"attendance": ["invalid"]})

    with pytest.raises((ValueError, TypeError)):
        lp.convert_nullable_integer(df, ["attendance"])


def test_insert_dataframe_handles_empty_dataframe():
    class FakeCursor:
        pass

    df = pd.DataFrame(columns=["team_id", "team_name"])

    assert lp.insert_dataframe(
        FakeCursor(), "dim_team", df, "team_id"
    ) == 0


def test_insert_dataframe_executes_upsert(monkeypatch):
    captured = {}

    def fake_execute_values(cursor, query, records, page_size=1000):
        captured["query"] = query
        captured["records"] = records
        captured["page_size"] = page_size

    monkeypatch.setattr(lp, "execute_values", fake_execute_values)

    df = pd.DataFrame({
        "team_id": [10],
        "team_name": ["Bayern"],
    })

    result = lp.insert_dataframe(
        object(), "dim_team", df, "team_id"
    )

    assert result == 1
    assert captured["records"] == [(10, "Bayern")]
    query = captured["query"]

    def flatten_sql(part):
        if isinstance(part, sql.Composed):
            return "".join(flatten_sql(item) for item in part.seq)
        if isinstance(part, sql.SQL):
            return part.string
        return ""

    def collect_identifiers(part):
        if isinstance(part, sql.Identifier):
            return list(part.strings)
        if isinstance(part, sql.Composed):
            result = []
            for item in part.seq:
                result.extend(collect_identifiers(item))
            return result
        return []

    query_text = flatten_sql(query)
    identifiers = collect_identifiers(query)

    assert isinstance(query, sql.Composed)
    assert "ON CONFLICT (" in query_text
    assert "DO UPDATE SET" in query_text
    assert "team_id" in identifiers
    assert "dim_team" in identifiers
    assert "team_name" in identifiers
    assert captured["page_size"] == 1000
