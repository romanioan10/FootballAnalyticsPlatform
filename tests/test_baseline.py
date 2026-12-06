import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pydantic import ValidationError
from football import audit, ingest
from football.contracts import Event
from football.history import api_results, event_row, read_results, reconcile
from football.ledger import accept
from football.producer import DEFAULT, generate


class SourceChecks(unittest.TestCase):
    def test_offline_snapshot_repair_and_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.multiple(ingest, DATA=root, RAW=root/"raw"), patch.multiple(audit, DATA=root, RAW=root/"raw"):
                ingest.ingest(offline=True)
                cached = root/"raw/statsbomb/events/3825739.json"
                first = cached.read_bytes()
                cached.write_bytes(b"[]")
                ingest.ingest(offline=True)
                self.assertEqual(cached.read_bytes(), first)
                result = audit.audit()
                self.assertEqual(result["joins"], {"matched": 380})
                self.assertEqual((result["sample_team"]["matches_played"], result["sample_team"]["points"]), (38, 90))
                self.assertEqual(tuple(result["sample_team"][key] for key in ("team_id", "wins", "draws", "losses")),
                                 (220, 28, 6, 4))
                self.assertEqual(tuple(result["sample"][key] for key in ("match_id", "hg", "ag", "csv_hg", "csv_ag")),
                                 (3825739, 5, 1, 5, 1))
                self.assertEqual((result["events"], result["passes"], result["completed_passes"],
                                  result["shots"]), (9687, 2984, 2265, 76))

    def test_statsbomb_pass_outcomes(self):
        event = {"id": "pass-1", "minute": 5, "team": {"id": 220}, "type": {"name": "Pass"}}
        for payload in ({}, {"outcome": None}):
            self.assertIsNone(event_row(event | {"pass": payload}, 3825739, {220})[-1])
        failed = event | {"pass": {"outcome": {"name": "Incomplete"}}}
        self.assertEqual(event_row(failed, 3825739, {220})[-1], "Incomplete")
        with self.assertRaisesRegex(ValueError, "Missing pass object"):
            event_row(event, 3825739, {220})
        with self.assertRaisesRegex(ValueError, "Invalid pass outcome"):
            event_row(event | {"pass": {"outcome": {}}}, 3825739, {220})

    def test_csv_errors(self):
        for raw in [b"<html>Error</html>", b"Div,Date,HomeTeam,AwayTeam,FTHG,FTAG\nSP1,bad,A,B,1,1"]:
            with self.assertRaises(ValueError):
                read_results(raw)

    def test_api_adapter_requires_finished_season_results(self):
        fixture = dict(competition={"code": "PD"}, season={"startDate": "2015-08-21"},
                       status="FINISHED", utcDate="2016-01-17T16:00:00Z",
                       homeTeam={"name": "Real Madrid CF"}, awayTeam={"name": "Real Sporting de Gijón"},
                       score={"fullTime": {"home": 5, "away": 1}})
        self.assertEqual(api_results({"matches": [fixture]}), [("2016-01-17", "Real Madrid", "Sp Gijon", 5, 1)])
        with self.assertRaises(ValueError):
            api_results({"matches": [{**fixture, "status": "SCHEDULED"}]})

    def test_exact_join_and_conflicts(self):
        m = dict(match_id=1, match_date="2015-09-01", home_score=1, away_score=0,
                 home_team={"home_team_name":"Athletic Club","home_team_id":1},
                 away_team={"away_team_name":"Real Madrid","away_team_id":2})
        key = ("2015-09-01", "Ath Bilbao", "Real Madrid")
        row = (*key, 1, 0)
        for candidates, status in [([row], "matched"), ([row, row], "ambiguous"),
                                   ([(*key, 0, 1)], "score_conflict"), ([(key[0], key[2], key[1],0,1)], "missing")]:
            self.assertEqual(next(reconcile([m], candidates))["join_status"], status)


class ContractChecks(unittest.TestCase):
    def test_ledger_replay_after_event_write(self):
        class Collection(dict):
            def find_one_and_update(self, key, update, upsert):
                identity = tuple(sorted(key.items()))
                old = self.get(identity)
                self.setdefault(identity, update["$setOnInsert"].copy())
                return old

        database = SimpleNamespace(simulation_events=Collection(), simulation_fixtures=Collection())
        events = list(generate("restart", 1, 21, DEFAULT))
        def persist(event):
            return accept(database, "restart", event.model_dump_json(), event.model_dump())

        for event in events[:20]:
            persist(event)
        # A new callback reads the same durable rows after a simulated interruption.
        affected = {persist(event) for event in events}
        self.assertEqual(affected, {"restart"})
        self.assertEqual(len(database.simulation_events), 21)
        self.assertEqual(len(database.simulation_fixtures), 1)
        with self.assertRaisesRegex(ValueError, "Conflicting replay"):
            persist(events[0].model_copy(update={"calibration_source": "changed"}))
        self.assertEqual(len(database.simulation_events), 21)

    def test_reproducible_prefix(self):
        original = list(generate("match-A", 15, 10, DEFAULT))
        replay = list(generate("match-A", 15, 11, DEFAULT))
        self.assertEqual(replay[:10], original)
        self.assertEqual(len({e.event_id for e in original + replay}), 11)
        self.assertEqual([e.sequence_no for e in replay], list(range(1,12)))
        self.assertEqual(sorted(e.match_clock_minute for e in replay), [e.match_clock_minute for e in replay])
        self.assertNotEqual(original[0].event_id, next(generate("match-B", 15, 1, DEFAULT)).event_id)

    def test_invalid_events(self):
        event = next(generate("match", 4, 1, DEFAULT)).model_dump()
        for change in [dict(team_id=99), dict(event_type="goal"), dict(event_type="pass", outcome="goal"),
                       dict(event_timestamp="yesterday"), dict(sequence_no=-1), dict(extra=0),
                       dict(event_id="bad"), dict(home_team_id=event["away_team_id"])]:
            with self.assertRaises(ValidationError):
                Event.model_validate({**event, **change})

    def test_example_and_contract(self):
        event = Event.model_validate_json(Path("schemas/example.json").read_bytes())
        self.assertEqual(event.schema_version, 1)
        self.assertEqual(json.loads(Path("schemas/simulation_event.schema.json").read_bytes()), Event.model_json_schema())
