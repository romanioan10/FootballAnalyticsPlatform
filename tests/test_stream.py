"""Stream worker against real Spark and a disposable Mongo database.

Runs in the Spark image on the Compose network, for example:
    docker compose run --rm batch python -m pytest -q tests/test_stream.py
Skips where PySpark or Mongo is unavailable (the plain app image, a bare host).
"""
import json
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import pytest

pytest.importorskip("pyspark")
from pymongo import MongoClient  # noqa: E402
from pymongo.errors import PyMongoError  # noqa: E402
from pyspark.sql import SparkSession  # noqa: E402

from football import stream  # noqa: E402
from football.producer import DEFAULT, generate  # noqa: E402

KAFKA_ROW = "key binary, value binary, partition int, offset long"


def expected(events):
    """Independent Python reference for the summary contract in docs/METRICS.md."""
    goals = [e for e in events if e.outcome == "goal"]
    first = events[0]
    return dict(simulation_id=first.simulation_id, events=len(events),
                minute=max(e.match_clock_minute for e in events),
                home_team_id=first.home_team_id, away_team_id=first.away_team_id,
                home_score=sum(e.team_id == first.home_team_id for e in goals),
                away_score=sum(e.team_id == first.away_team_id for e in goals),
                shots=sum(e.event_type == "shot" for e in events),
                pass_attempts=sum(e.event_type == "pass" for e in events),
                completed_passes=sum(e.outcome == "completed" for e in events),
                fouls=sum(e.event_type == "foul" for e in events))


class StreamWorker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = MongoClient(os.getenv("MONGO_URI", "mongodb://mongo:27017"), serverSelectionTimeoutMS=3000)
        try:
            cls.client.admin.command("ping")
        except PyMongoError:
            raise unittest.SkipTest("Mongo unreachable; run inside Compose")
        cls.spark = SparkSession.builder.master("local[1]").appName("stream-tests").getOrCreate()

    def setUp(self):
        self.name = f"football_test_{uuid.uuid4().hex[:12]}"
        self.database = self.client[self.name]
        stream.ensure_indexes(self.database)
        self.tmp = tempfile.TemporaryDirectory()
        self.patches = [patch.object(stream, "db", return_value=self.database),
                        patch.object(stream, "DATA", Path(self.tmp.name))]
        for p in self.patches:
            p.start()
        self.offset = 0
        self.batch = 0

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.client.drop_database(self.name)
        self.tmp.cleanup()

    def send(self, messages):
        """Run one micro-batch. Each message is (key, value) or an Event published under its own ID."""
        rows = []
        for item in messages:
            key, value = item if isinstance(item, tuple) else (item.simulation_id, item.model_dump_json())
            rows.append((None if key is None else key.encode(), value.encode(), 0, self.offset))
            self.offset += 1
        frame = stream.decode(self.spark.createDataFrame(rows, KAFKA_ROW))
        self.batch += 1
        stream.process(frame, self.batch)

    def summary(self, sid):
        row = self.database.simulation_summaries.find_one({"_id": sid})
        return {k: v for k, v in row.items() if k != "_id"} if row else None

    def archived(self, sid):
        return self.spark.read.parquet(str(Path(self.tmp.name) / "synthetic" / f"simulation_id={sid}")).count()

    def test_duplicates_out_of_order_and_restart_replay(self):
        events = list(generate("dup", 7, 40, DEFAULT))
        shuffled = events[20:30] + events[:20]
        self.send(shuffled + events[5:8])  # duplicates inside the same micro-batch
        self.assertEqual(self.summary("dup"), expected(events[:30]))
        # A restarted worker re-reads committed offsets plus new ones, in a later batch.
        self.send(events)
        self.send(events[::-1])
        self.assertEqual(self.summary("dup"), expected(events))
        self.assertEqual(self.database.simulation_events.count_documents({}), 40)
        self.assertEqual(self.archived("dup"), 40)
        self.assertEqual(self.database.simulation_quarantine.count_documents({}), 0)

    def test_crash_between_event_write_and_archive_recovers_on_redelivery(self):
        events = list(generate("crash", 9, 30, DEFAULT))
        self.send(events[:10])
        rows = [(e.simulation_id.encode(), e.model_dump_json().encode(), 0, 10 + i) for i, e in enumerate(events[10:])]
        frame = stream.decode(self.spark.createDataFrame(rows, KAFKA_ROW))
        with patch("pyspark.sql.DataFrameWriter.parquet", side_effect=RuntimeError("worker killed")):
            with self.assertRaises(RuntimeError):
                stream.process(frame, 2)
        # Events are durable but the archive and summary lag; Spark has not committed batch 2.
        self.assertEqual(self.database.simulation_events.count_documents({}), 30)
        self.assertEqual(self.summary("crash"), expected(events[:10]))
        self.assertEqual(self.archived("crash"), 10)
        stream.process(frame, 2)  # the restarted query re-runs the same uncommitted batch
        self.assertEqual(self.summary("crash"), expected(events))
        self.assertEqual(self.archived("crash"), 30)

    def test_minute_is_latest_valid_minute_not_last_arrival(self):
        events = list(generate("clock", 3, 25, DEFAULT))
        self.send([events[-1]] + events[:-1])
        self.assertEqual(self.summary("clock")["minute"], max(e.match_clock_minute for e in events))

    def test_simulations_stay_isolated(self):
        a = list(generate("iso-a", 11, 30, DEFAULT))
        b = list(generate("iso-b", 12, 18, DEFAULT))
        self.send([x for pair in zip(a, b) for x in pair] + a[len(b):])
        self.assertEqual(self.summary("iso-a"), expected(a))
        self.assertEqual(self.summary("iso-b"), expected(b))
        self.assertEqual((self.archived("iso-a"), self.archived("iso-b")), (30, 18))

    def test_invalid_messages_are_quarantined_not_counted(self):
        events = list(generate("bad", 5, 10, DEFAULT))
        good = events[:8]
        body = events[8].model_dump()
        other_teams = next(e for seed in range(100) for e in [list(generate("bad", seed, 9, DEFAULT))[-1]]
                           if (e.home_team_id, e.away_team_id) != (good[0].home_team_id, good[0].away_team_id))
        bad = {
            "wrong key": ("someone-else", events[8].model_dump_json()),
            "missing key": (None, events[8].model_dump_json()),
            "invalid outcome": ("bad", json.dumps({**body, "outcome": "goal", "event_type": "pass"})),
            "unknown field": ("bad", json.dumps({**body, "possession": 0.5})),
            "malformed json": ("bad", '{"simulation_id": "bad", '),
            "conflicting replay": ("bad", good[0].model_copy(update={"calibration_source": "x"}).model_dump_json()),
            "changed participants": ("bad", other_teams.model_dump_json()),
        }
        self.send(good + list(bad.values()))
        self.assertEqual(self.summary("bad"), expected(good))
        self.assertEqual(self.database.simulation_quarantine.count_documents({}), len(bad))
        reasons = {d["_id"]: d["reason"] for d in self.database.simulation_quarantine.find()}
        self.assertIn("Kafka key differs", reasons[f"0/{len(good)}"])
        self.assertIn("Conflicting replay", reasons[f"0/{len(good) + 5}"])
        self.assertIn("participants changed", reasons[f"0/{len(good) + 6}"])
        self.assertIsNone(self.summary("someone-else"))
        # The valid event that was published under a wrong key still lands once correctly keyed.
        self.send(events[8:])
        self.assertEqual(self.summary("bad"), expected(events))


if __name__ == "__main__":
    unittest.main()
