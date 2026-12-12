"""Quality checks run on private pinned bytes, with deliberate local corruptions."""
import json
from unittest.mock import patch

import pytest

from football import ingest, quality


@pytest.fixture
def lake(tmp_path):
    with patch.multiple(ingest, DATA=tmp_path, RAW=tmp_path / "raw"):
        ingest.ingest(offline=True)
    return tmp_path


def errors(report):
    return " ".join(str(finding) for finding in report["findings"] if finding["level"] == "error")


def change_json(lake, path, transform):
    target = lake / "raw" / path
    rows = json.loads(target.read_bytes())
    transform(rows)
    target.write_text(json.dumps(rows), encoding="utf-8")


def test_real_source_quality_and_independent_reference(lake):
    report = quality.review(lake)
    assert report["status"] == "pass", errors(report)
    assert report["coverage"] == dict(metadata_matches=380, valid_matches=380, teams=20,
                                       selected_matches=3, cached_event_files=3, cached_lineup_files=3)
    assert tuple(report["counts"][key] for key in ("events", "valid_events", "shots", "pass_attempts", "completed_passes")) == (9687, 9687, 76, 2984, 2265)
    assert report["csv"]["joins"] == {"matched": 380}
    assert not report["csv"]["duplicates"]
    assert len(report["provenance"]) == 9
    sample = report["references"]["teams"]["220"]
    assert tuple(sample[key] for key in ("matches_played", "wins", "draws", "losses", "points", "goals_for", "goals_against")) == (38, 28, 6, 4, 90, 110, 34)
    for example in report["completed_pass_examples"]:
        rows = json.loads((lake / f"raw/statsbomb/events/{example['match_id']}.json").read_bytes())
        original = next(row for row in rows if row["id"] == example["event_id"])
        assert original["type"]["name"] == "Pass" and original["pass"].get("outcome") is None
    assert report["missing_fields"]["player_id"] > 0
    assert {f["code"] for f in report["findings"]} >= {"event_coverage", "player_attribution", "optional_api", "csv_mirror"}
    assert "PASS" in quality.markdown(report)


@pytest.mark.parametrize("mutation, expected", [
    (lambda rows: rows.append(rows[0]), "Duplicate event ID"),
    (lambda rows: rows[0].pop("team"), "'team'"),
    (lambda rows: rows[0].update(minute=-1), "Invalid event minute"),
    (lambda rows: rows[0]["team"].update(id=999999), "not a participant"),
    (lambda rows: next(row for row in rows if row["type"]["name"] == "Pass").pop("pass"), "Missing pass object"),
    (lambda rows: next(row for row in rows if row["type"]["name"] == "Pass")["pass"].update(outcome={"name": "invented"}), "Invalid pass outcome"),
])
def test_malformed_events_are_reported_with_provenance_failure(lake, mutation, expected):
    change_json(lake, "statsbomb/events/3825739.json", mutation)
    report = quality.review(lake)
    assert report["status"] == "fail"
    assert expected in errors(report)
    assert "checksum differs" in errors(report)


@pytest.mark.parametrize("mutation, expected", [
    (lambda rows: rows.append(rows[0]), "Duplicate match_id"),
    (lambda rows: rows[0].update(match_date="2030-01-01"), "outside 2015/16"),
    (lambda rows: rows[0].update(home_score=-1), "Invalid fixture score"),
    (lambda rows: rows[0]["season"].update(season_id=99), "Wrong competition/season"),
])
def test_invalid_fixtures_fail(lake, mutation, expected):
    change_json(lake, "statsbomb/matches/11/27.json", mutation)
    report = quality.review(lake)
    assert report["status"] == "fail" and expected in errors(report)


def test_duplicate_csv_malformed_json_and_missing_lineup(lake):
    csv = lake / "raw/football_data_co_uk/SP1_15.csv"
    lines = csv.read_bytes().splitlines(keepends=True)
    csv.write_bytes(b"".join(lines + [lines[1]]))
    (lake / "raw/statsbomb/events/3825739.json").write_bytes(b"{bad json")
    (lake / "raw/statsbomb/lineups/3825739.json").unlink()
    report = quality.review(lake)
    assert report["status"] == "fail"
    assert {f["code"] for f in report["findings"] if f["level"] == "error"} >= {"csv_duplicate", "source_read", "provenance"}


def test_manifest_cannot_escape_raw_directory(lake):
    manifest = json.loads((lake / "manifest.json").read_bytes())
    manifest[0]["path"] = "../selection.json"
    (lake / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    report = quality.review(lake)
    assert report["status"] == "fail" and "leaves the raw directory" in errors(report)


def test_comparison_rejects_missing_or_disagreeing_published_metrics(lake):
    from unittest.mock import Mock
    database = Mock()
    database.historical_overview.find_one.return_value = None
    report = quality.review(lake, database)
    assert report["status"] == "fail" and "No published historical generation" in errors(report)
    database.historical_overview.find_one.return_value = {"generation": "test"}
    database.historical_teams.find_one.return_value = {"points": -1}
    report = quality.review(lake, database)
    assert report["mongo"]["status"] == "fail" and report["mongo"]["differences"]
