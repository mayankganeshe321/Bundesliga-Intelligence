import json

from src.extract import fetch_matches


def _match(match_id, finished, updated, group_id=1):
    return {
        "matchID": match_id,
        "matchIsFinished": finished,
        "lastUpdateDateTime": updated,
        "group": {"groupOrderID": group_id},
    }


def test_incremental_refreshes_unfinished_matchday_and_merges_raw(
    tmp_path, monkeypatch
):
    raw_path = tmp_path / "bl1_2025.json"
    raw_path.write_text(
        json.dumps([
            _match(1, False, "2025-08-01T10:00:00Z"),
            _match(2, True, "2025-08-01T10:00:00Z"),
            _match(3, True, "2025-08-08T10:00:00Z", group_id=2),
        ]),
        encoding="utf-8",
    )
    refreshed = [
        _match(1, True, "2025-08-02T10:00:00Z"),
        _match(2, True, "2025-08-02T10:00:00Z"),
    ]
    calls = []

    def fake_fetch(path, **kwargs):
        calls.append(path)
        if path == "getmatchdata/bl1/2025/1":
            return refreshed
        assert path == "getlastchangedate/bl1/2025/2"
        return "2025-08-08T10:00:00Z"

    monkeypatch.setattr(fetch_matches, "fetch_json", fake_fetch)
    result = fetch_matches.fetch_incremental_matchdays(
        "bl1", 2025, raw_dir=tmp_path, delay=0
    )

    assert result["changed_matchdays"] == [1]
    assert result["matches_refreshed"] == 2
    assert calls == [
        "getmatchdata/bl1/2025/1",
        "getlastchangedate/bl1/2025/2",
    ]
    assert json.loads(raw_path.read_text(encoding="utf-8")) == [
        refreshed[0], refreshed[1], _match(3, True, "2025-08-08T10:00:00Z", 2)
    ]
    assert (tmp_path / "matchdays" / "bl1_2025_matchday_1.json").exists()


def test_incremental_refreshes_finished_matchday_when_api_changed(
    tmp_path, monkeypatch
):
    raw_path = tmp_path / "bl2_2025.json"
    raw_path.write_text(
        json.dumps([_match(10, True, "2025-08-01T10:00:00Z")]),
        encoding="utf-8",
    )
    refreshed = [_match(10, True, "2025-08-03T10:00:00Z")]
    calls = []

    def fake_fetch(path, **kwargs):
        calls.append(path)
        if path.startswith("getlastchangedate/"):
            return "2025-08-02T10:00:00Z"
        return refreshed

    monkeypatch.setattr(fetch_matches, "fetch_json", fake_fetch)
    result = fetch_matches.fetch_incremental_matchdays(
        "bl2", 2025, raw_dir=tmp_path, delay=0
    )

    assert result["changed_matchdays"] == [1]
    assert calls == [
        "getlastchangedate/bl2/2025/1",
        "getmatchdata/bl2/2025/1",
    ]
    assert json.loads(raw_path.read_text(encoding="utf-8")) == refreshed
    assert (tmp_path / "metadata" / "bl2_2025_matchday_1_last_changed.json").exists()


def test_incremental_keeps_unchanged_finished_matchday_cached(
    tmp_path, monkeypatch
):
    raw_path = tmp_path / "bl1_2025.json"
    original = [_match(1, True, "2025-08-01T10:00:00Z")]
    raw_path.write_text(json.dumps(original), encoding="utf-8")
    calls = []

    def fake_fetch(path, **kwargs):
        calls.append(path)
        return "2025-08-01T10:00:00Z"

    monkeypatch.setattr(fetch_matches, "fetch_json", fake_fetch)
    result = fetch_matches.fetch_incremental_matchdays(
        "bl1", 2025, raw_dir=tmp_path, delay=0
    )

    assert result["changed_matchdays"] == []
    assert result["matches_refreshed"] == 0
    assert calls == ["getlastchangedate/bl1/2025/1"]
    assert json.loads(raw_path.read_text(encoding="utf-8")) == original
