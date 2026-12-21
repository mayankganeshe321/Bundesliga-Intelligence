import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from src.transform import transform_venues as tv


def make_location(venue_id, city=None, stadium=None):
    return {
        "locationID": venue_id,
        "locationCity": city,
        "locationStadium": stadium,
    }


def make_match(location=None):
    return {"location": location}


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_extract_venues_preserves_venue_fields(tmp_path):
    write_json(
        tmp_path / "matches.json",
        [
            make_match(make_location(12, "Munich", "Allianz Arena")),
            make_match(make_location(7, "Dortmund", "Signal Iduna Park")),
        ],
    )

    df = tv.extract_venues(tmp_path)

    assert list(df.columns) == ["venue_id", "city", "stadium"]
    assert len(df) == 2
    assert df.iloc[0]["venue_id"] == 7
    assert df.iloc[1]["venue_id"] == 12
    assert df.set_index("venue_id").loc[12, "city"] == "Munich"


def test_latest_non_null_venue_metadata_is_preserved(tmp_path):
    write_json(
        tmp_path / "a.json",
        [make_match(make_location(12, "Old City", "Old Stadium"))],
    )
    write_json(
        tmp_path / "b.json",
        [make_match(make_location(12, "New City", None))],
    )

    df = tv.extract_venues(tmp_path)
    row = df.iloc[0]

    assert row["city"] == "New City"
    assert row["stadium"] == "Old Stadium"


def test_missing_location_and_venue_id_are_skipped(tmp_path):
    write_json(
        tmp_path / "matches.json",
        [
            make_match(None),
            make_match(make_location(None, "Unknown")),
            make_match(make_location(10, "Valid", "Stadium")),
        ],
    )

    df = tv.extract_venues(tmp_path)

    assert len(df) == 1
    assert df.iloc[0]["venue_id"] == 10


def test_duplicate_venue_ids_are_deduplicated(tmp_path):
    write_json(
        tmp_path / "matches.json",
        [
            make_match(make_location(10, "Old City")),
            make_match(make_location(10, "New City")),
        ],
    )

    df = tv.extract_venues(tmp_path)

    assert len(df) == 1
    assert df.iloc[0]["city"] == "New City"


def test_extract_venues_rejects_non_list_json(tmp_path):
    write_json(tmp_path / "invalid.json", {"locationID": 10})

    with pytest.raises(ValueError, match="Expected a JSON list"):
        tv.extract_venues(tmp_path)


def test_extract_venues_rejects_non_dict_records(tmp_path):
    write_json(tmp_path / "invalid.json", ["invalid"])

    with pytest.raises(ValueError, match="Invalid match record"):
        tv.extract_venues(tmp_path)


def test_extract_venues_rejects_invalid_location_record(tmp_path):
    write_json(
        tmp_path / "invalid.json",
        [make_match("invalid")],
    )

    with pytest.raises(ValueError, match="Invalid location record"):
        tv.extract_venues(tmp_path)


def test_extract_venues_rejects_missing_selected_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        tv.extract_venues(tmp_path, files=["missing.json"])


def test_extract_venues_rejects_empty_raw_directory(tmp_path):
    with pytest.raises(ValueError, match="No raw JSON files"):
        tv.extract_venues(tmp_path)


def test_selected_file_transformation(tmp_path):
    raw = tmp_path / "raw"
    write_json(
        raw / "a.json",
        [make_match(make_location(10, "Munich", "Arena"))],
    )
    write_json(
        raw / "b.json",
        [make_match(make_location(20, "Berlin", "Stadium"))],
    )

    output = tmp_path / "output" / "dim_venue.csv"

    df = tv.transform_venues(
        raw_dir=raw,
        files=["a.json"],
        output_path=output,
    )

    assert len(df) == 1
    assert df.iloc[0]["venue_id"] == 10
    assert output.is_file()


def test_selected_files_require_explicit_output(tmp_path):
    write_json(
        tmp_path / "a.json",
        [make_match(make_location(10, "Munich"))],
    )

    with pytest.raises(ValueError, match="explicit output_path"):
        tv.transform_venues(raw_dir=tmp_path, files=["a.json"])


def test_transform_venues_writes_csv(tmp_path):
    raw = tmp_path / "raw"
    write_json(
        raw / "a.json",
        [make_match(make_location(10, "Munich", "Allianz Arena"))],
    )

    output = tmp_path / "output" / "dim_venue.csv"

    tv.transform_venues(raw_dir=raw, output_path=output)

    result = pd.read_csv(output)

    assert len(result) == 1
    assert result.iloc[0]["city"] == "Munich"
    assert result.iloc[0]["stadium"] == "Allianz Arena"


def test_module_import_does_not_execute_transformation():
    project_root = Path(__file__).resolve().parents[1]

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import src.transform.transform_venues",
        ],
        cwd=project_root,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert result.stderr == ""
