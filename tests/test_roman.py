"""Source recovery and producer checks that also run without a broker."""
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from football import ingest
from football.contracts import Event, OUTCOMES
from football.producer import DEFAULT, TOPIC, generate, load_rates, publish


class DownloadTests(unittest.TestCase):
    def test_truncated_body_then_success(self):
        def response(body):
            result = io.BytesIO(body)
            result.headers = {"Content-Length": "3"}
            return result
        with patch.object(ingest, "urlopen", side_effect=[response(b"a"), response(b"abc")]) as fetch, patch.object(ingest.time, "sleep") as pause:
            self.assertEqual(ingest.download("https://example.test", lambda body: None), b"abc")
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(fetch.call_args.kwargs["timeout"], 15)
        pause.assert_called_once_with(1)

    def test_denied_api_does_not_retry(self):
        error = HTTPError("https://example.test", 403, "Denied", {}, None)
        with patch.object(ingest, "urlopen", side_effect=error) as fetch:
            with self.assertRaises(HTTPError):
                ingest.download(error.url, lambda body: None)
        fetch.assert_called_once()

    def test_resume_offline_from_partial_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.multiple(ingest, DATA=root, RAW=root/"raw"), patch.object(ingest, "urlopen", side_effect=AssertionError):
                ingest.ingest(limit=1, offline=True)
                manifest = json.loads((root/"manifest.json").read_bytes())
                times = {m["path"]: (root/"raw"/m["path"]).stat().st_mtime_ns for m in manifest}
                with self.assertRaises(FileNotFoundError):
                    ingest.ingest(full=True, offline=True)
                self.assertEqual(json.loads((root/"selection.json").read_bytes())["selected"], [3825739])
                ingest.ingest(offline=True)
                manifest = json.loads((root/"manifest.json").read_bytes())
                self.assertEqual(len(manifest), 9)
                for entry in manifest:
                    path = root/"raw"/entry["path"]
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), entry["sha256"])
                    self.assertEqual(entry["obtained_via"], "raw_cache")
                    if entry["path"] in times:
                        self.assertEqual(path.stat().st_mtime_ns, times[entry["path"]])


class ProducerTests(unittest.TestCase):
    def test_replay_and_independence(self):
        def events(sid):
            return list(generate(sid, 7, 1800, DEFAULT))
        run = events("a")
        self.assertEqual(run, events("a"))
        other = events("b")
        self.assertNotEqual([e.outcome for e in run], [e.outcome for e in other])
        self.assertTrue({e.event_id for e in run}.isdisjoint(e.event_id for e in other))
        self.assertEqual([e.sequence_no for e in run], list(range(1, 1801)))
        clock = [e.match_clock_minute for e in run]
        self.assertEqual(sorted(clock), clock)
        self.assertGreaterEqual(min(clock), 0)
        self.assertEqual({(e.event_type, e.outcome) for e in run},
                         {(kind, value) for kind, values in OUTCOMES.items() for value in values})

    def test_team_rosters_and_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lineups = root/"raw/statsbomb/lineups"
            lineups.mkdir(parents=True)
            (lineups/"123.json").write_text(json.dumps([{"team_id": 220, "lineup": [{"player_id": 42}]}]))
            rates = dict(DEFAULT, teams=[220, 221], matches=[123], source="pooled StatsBomb sample",
                         by_team={"220": dict(weights=[0, 1, 0], completion=0, goal=1)})
            (root/"calibration.json").write_text(json.dumps(rates))
            run = list(generate("test", 0, 40, load_rates(root)))
            self.assertEqual({e.team_id for e in run}, {220, 221})
            for e in run:
                if e.team_id == 220:
                    self.assertEqual((e.player_id, e.event_type, e.outcome), (42, "shot", "goal"))
                else:
                    self.assertIsNone(e.player_id)
                    self.assertIn("league fallback", e.calibration_source)

    def test_publish_acknowledgements_and_wire(self):
        producer = Mock()
        count = publish(producer, generate("demo", 3, 10, DEFAULT), interval=0)
        self.assertEqual(count, 10)
        self.assertEqual(producer.send.return_value.get.call_count, count)
        producer.flush.assert_called_once()
        for seq, call in enumerate(producer.send.call_args_list, 1):
            self.assertEqual(call.args, (TOPIC,))
            self.assertEqual(call.kwargs["key"], b"demo")
            self.assertEqual(Event.model_validate_json(call.kwargs["value"]).sequence_no, seq)
        producer.send.return_value.get.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            publish(producer, generate("demo", 3, 10, DEFAULT), 0)

    def test_invalid_configuration(self):
        for sid, count, params in [("bad!", 1, {}), ("x", 0, {}), ("x", 1801, {}),
                                   ("x", 2, {"teams": [220, 220]}), ("x", 2, {"completion": 2}),
                                   ("x", 2, {"weights": [0, 0, 0]}), ("x", 2, {"goal": float("nan")})]:
            with self.subTest(sid=sid, params=params), self.assertRaises(ValueError):
                next(generate(sid, 0, count, {**DEFAULT, **params}))
        for interval, duration in [(-1, None), (float("nan"), 1), (0, 0), (0, float("inf"))]:
            with self.assertRaises(ValueError):
                publish(Mock(), [], interval, duration)
