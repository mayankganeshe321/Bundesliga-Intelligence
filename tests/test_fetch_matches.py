import importlib
import json

import pytest
import requests

from src.extract import fetch_matches


def test_import_does_not_call_api(monkeypatch):
    def fail_if_called(*args, **kwargs):
        pytest.fail("API was called during module import")

    monkeypatch.setattr(requests, "get", fail_if_called)
    importlib.reload(fetch_matches)


def test_existing_file_is_skipped(tmp_path, monkeypatch):
    file_path = tmp_path / "bl1_2020.json"
    file_path.write_text("[]", encoding="utf-8")

    def fail_if_called(*args, **kwargs):
        pytest.fail("API should not be called for an existing file")

    monkeypatch.setattr(fetch_matches.requests, "get", fail_if_called)

    result = fetch_matches.fetch_season(
        "bl1", 2020, raw_dir=tmp_path, delay=0
    )

    assert result["status"] == "SKIPPED"
    assert json.loads(file_path.read_text(encoding="utf-8")) == []


def test_successful_fetch_saves_raw_json(tmp_path, monkeypatch):
    sample_matches = [
        {"matchIsFinished": True},
        {"matchIsFinished": True},
    ]

    class MockResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return sample_matches

    monkeypatch.setattr(
        fetch_matches.requests,
        "get",
        lambda *args, **kwargs: MockResponse(),
    )

    result = fetch_matches.fetch_season(
        "bl1", 2020, raw_dir=tmp_path, delay=0
    )

    saved_file = tmp_path / "bl1_2020.json"

    assert result["status"] == "SUCCESS"
    assert result["matches"] == 2
    assert result["finished_matches"] == 2
    assert saved_file.exists()
    assert json.loads(saved_file.read_text(encoding="utf-8")) == sample_matches


def test_invalid_api_response_returns_error(tmp_path, monkeypatch):
    class MockResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"error": "invalid response"}

    monkeypatch.setattr(
        fetch_matches.requests,
        "get",
        lambda *args, **kwargs: MockResponse(),
    )

    result = fetch_matches.fetch_season(
        "bl1", 2020, raw_dir=tmp_path, delay=0
    )

    assert result["status"] == "ERROR"
    assert not (tmp_path / "bl1_2020.json").exists()


def test_network_error_returns_error(tmp_path, monkeypatch):
    def raise_network_error(*args, **kwargs):
        raise requests.exceptions.ConnectionError("Connection failed")

    monkeypatch.setattr(
        fetch_matches.requests,
        "get",
        raise_network_error,
    )

    result = fetch_matches.fetch_season(
        "bl1", 2020, raw_dir=tmp_path, delay=0
    )

    assert result["status"] == "ERROR"
    assert not (tmp_path / "bl1_2020.json").exists()
