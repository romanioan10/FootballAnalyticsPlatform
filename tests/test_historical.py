"""Offline source -> real Spark/Parquet/Mongo -> HTTP, in isolated storage.

Run: docker compose run --rm batch python -m pytest -q tests/test_historical.py
"""
import json
import os
from collections import Counter, defaultdict
from uuid import uuid4
from unittest.mock import patch

import pytest

pytest.importorskip("pyspark.sql")
from fastapi.testclient import TestClient
from pymongo import MongoClient
from pyspark.sql import SparkSession

from football import api, audit, batch, ingest


def test_offline_historical_rerun_and_api(tmp_path):
    mongo = MongoClient(os.getenv("MONGO_URI", "mongodb://mongo:27017"), serverSelectionTimeoutMS=5000)
    mongo.admin.command("ping")  # Docker integration must fail, not skip, without Mongo.
    name = "football_history_test_" + uuid4().hex
    database = mongo[name]
    spark = (SparkSession.builder.master("local[2]").appName("historical-integration-test")
             .config("spark.sql.shuffle.partitions", "2").getOrCreate())
    try:
        raw = tmp_path / "raw"
        with patch.multiple(ingest, DATA=tmp_path, RAW=raw), patch.multiple(audit, DATA=tmp_path, RAW=raw), \
                patch.multiple(batch, DATA=tmp_path, RAW=raw), patch.object(batch, "db", return_value=database), \
                patch.object(api, "db", return_value=database):
            ingest.ingest(offline=True)
            report = audit.audit()
            selection, fixtures, _ = audit.inputs()
            reference = defaultdict(list)
            for fixture in sorted(fixtures, key=lambda row: (row["date"], row["match_id"])):
                for side, other, gf, ga in (("home", "away", "hg", "ag"), ("away", "home", "ag", "hg")):
                    scored, conceded = fixture[gf], fixture[ga]
                    result = "W" if scored > conceded else "D" if scored == conceded else "L"
                    reference[fixture[side + "_id"]].append(dict(
                        match_id=fixture["match_id"], date=fixture["date"], venue=side,
                        opponent_id=fixture[other + "_id"], goals_for=scored, goals_against=conceded,
                        result=result, points={"W": 3, "D": 1, "L": 0}[result]))
            first = None
            for _ in range(2):
                batch.run(spark, report, selection, fixtures)
                overview = database.historical_overview.find_one({"_id": "11/27"})
                criteria = {"generation": overview["generation"]}
                counts = {collection: database[collection].count_documents(criteria) for collection in (
                    "historical_teams", "historical_players", "historical_team_matches")}
                evidence = (overview["generation"], counts)
                if first is None:
                    first = evidence
                assert evidence == first
                assert counts == {"historical_teams": 20, "historical_players": 84, "historical_team_matches": 760}
                output = json.loads((tmp_path / "batch_report.json").read_bytes())
                for table, rows in (("matches", 380), ("events", 9687)):
                    recorded = output["parquet"][table]
                    assert (recorded["rows"], recorded["files"], recorded["spark_partitions"]) == (rows, 1, 1)
                    stored = spark.read.parquet(str(tmp_path / "curated/competition=la_liga/season=2015_2016" / table))
                    assert stored.count() == rows
                    assert dict(stored.dtypes) == recorded["columns"]
                # Full recount of every team's fixtures and cumulative results, independent of Spark.
                for team_id, expected in reference.items():
                    rows = list(database.historical_team_matches.find(criteria | {"team_id": team_id})
                                .sort([("date", 1), ("match_id", 1)]))
                    totals = Counter()
                    for number, (row, original) in enumerate(zip(rows, expected), 1):
                        assert {key: row[key] for key in original} == original
                        totals.update({key: original[key] for key in ("points", "goals_for", "goals_against")})
                        assert row["match_number"] == number
                        for metric, value in totals.items():
                            assert row["cumulative_" + metric] == value
                        assert row["cumulative_goal_difference"] == totals["goals_for"] - totals["goals_against"]
                    assert len(rows) == len(expected) == 38
                spark.catalog.clearCache()

            client = TestClient(api.app)
            history = client.get("/api/historical/teams/220/matches").json()
            assert len(history) == 38
            assert (history[-1]["cumulative_points"], history[-1]["cumulative_goals_for"],
                    history[-1]["cumulative_goals_against"]) == (90, 110, 34)
            season = client.get("/api/historical/teams/220").json()
            for metric in ("points", "goals_for", "goals_against", "goal_difference"):
                assert history[-1]["cumulative_" + metric] == season[metric]
            for cutoff in ("2015-08-01", "2016-01-17", "2016-06-01"):
                expected = [r for r in reference[220] if r["date"] <= cutoff]
                response = client.get(f"/api/historical/teams/220/matches?as_of={cutoff}")
                assert response.status_code == 200
                assert [r["match_id"] for r in response.json()] == [r["match_id"] for r in expected]
                for window in (1, 5, 10):
                    result = client.get(f"/api/historical/teams/220/form?window={window}&as_of={cutoff}")
                    assert result.status_code == 200
                    form = result.json()
                    recent = expected[-window:]
                    assert form["form"] == "".join(r["result"] for r in recent)
                    assert form["matches_played"] == len(recent)
                    for metric in ("points", "goals_for", "goals_against"):
                        assert form[metric] == sum(r[metric] for r in recent)
            unobserved = [r for r in client.get("/api/historical/teams").json() if r["event_matches"] == 0]
            assert len(unobserved) == 14
            assert all(r[metric] is None for r in unobserved for metric in (
                "shots", "pass_attempts", "completed_passes", "pass_completion_pct"))
            ranking = client.get("/api/historical/players?sort=completed_passes&limit=500").json()
            assert len(ranking) == 84
            assert ranking == sorted(ranking, key=lambda r: (-r["completed_passes"], r["player_id"], r["team_id"]))
            filtered = client.get("/api/historical/players?team_id=220&sort=completed_passes").json()
            assert filtered and all(r["team_id"] == 220 for r in filtered)
            assert client.get("/api/historical/teams/999/matches").status_code == 404
    finally:
        spark.stop()
        mongo.drop_database(name)
        mongo.close()
