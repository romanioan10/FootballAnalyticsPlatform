"""Read-only source review; reports are separate from the batch's validation contract."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

from .history import read_results, reconcile
from .ingest import DATA, FIX, save_json

PASS_OUTCOMES = {"Incomplete", "Out", "Pass Offside", "Injury Clearance", "Unknown"}
SHOT_OUTCOMES = {"Goal", "Saved", "Off T", "Blocked", "Post", "Wayward", "Saved Off Target", "Saved to Post"}


def positive(value):
    return type(value) is int and value > 0


def nonnegative(value):
    return type(value) is int and value >= 0


def require(condition, message):
    if not condition:
        raise ValueError(message)


def shape(record):
    return {key: type(value).__name__ for key, value in sorted(record.items())}


class Review:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.raw = self.directory / "raw"
        self.findings = {}
        self.report = dict(version=1, checked_at=datetime.now(timezone.utc).isoformat(),
                           coverage={}, schemas={}, counts={}, references={}, mongo={"status": "not_requested"})

    def add(self, level, code, message):
        finding = self.findings.setdefault((level, code), dict(level=level, code=code, count=0, examples=[]))
        finding["count"] += 1
        if len(finding["examples"]) < 5:
            finding["examples"].append(str(message))

    def local(self, relative):
        path = (self.raw / relative).resolve()
        require(path.is_relative_to(self.raw.resolve()), "Source path leaves the raw directory")
        return path

    def load(self, path, expected):
        try:
            value = json.loads(path.read_bytes())
            require(isinstance(value, expected), f"Expected {expected.__name__}")
            return value
        except (OSError, ValueError, TypeError) as error:
            self.add("error", "source_read", f"{path.name}: {error}")
            return expected()

    def sources(self):
        selection = self.load(self.directory / "selection.json", dict)
        manifest = self.load(self.directory / "manifest.json", list)
        pins = self.load(FIX / "checksums.json", dict)
        provenance = []
        seen = set()
        for item in manifest:
            try:
                path = item["path"]
                require(path not in seen, f"Repeated manifest path {path}")
                seen.add(path)
                payload = self.local(path).read_bytes()
                digest = hashlib.sha256(payload).hexdigest()
                require(digest == item["sha256"], f"Manifest checksum differs: {path}")
                require(len(payload) == item["bytes"], f"Manifest byte count differs: {path}")
                require(path not in pins or digest == pins[path], f"Pinned checksum differs: {path}")
                provenance.append({key: item.get(key) for key in ("path", "url", "obtained_via", "sha256", "bytes")})
            except (OSError, KeyError, TypeError, ValueError) as error:
                self.add("error", "provenance", error)
        self.report["provenance"] = provenance
        self.manifest_paths = seen
        return selection

    def fixtures(self):
        records = self.load(self.raw / "statsbomb/matches/11/27.json", list)
        valid, ids, teams = [], set(), set()
        for number, row in enumerate(records):
            try:
                require(isinstance(row, dict), "Fixture must be an object")
                mid = row["match_id"]
                require(positive(mid), "Invalid match_id")
                require(mid not in ids, f"Duplicate match_id {mid}")
                ids.add(mid)
                require((row["competition"]["competition_id"], row["season"]["season_id"]) == (11, 27), "Wrong competition/season")
                day = date.fromisoformat(row["match_date"])
                require(date(2015, 8, 1) <= day < date(2016, 6, 1), "Fixture date outside 2015/16 season")
                participants = [row[side + "_team"][side + "_team_id"] for side in ("home", "away")]
                require(all(positive(team) for team in participants) and participants[0] != participants[1], "Invalid fixture participants")
                require(all(isinstance(row[side + "_team"][side + "_team_name"], str) and row[side + "_team"][side + "_team_name"] for side in ("home", "away")), "Missing team name")
                require(all(nonnegative(row[key]) for key in ("home_score", "away_score")), "Invalid fixture score")
                if max(row["home_score"], row["away_score"]) > 15:
                    self.add("warning", "score_plausibility", f"Unusual score in {mid}")
                teams.update(participants)
                valid.append(row)
            except (KeyError, TypeError, ValueError) as error:
                self.add("error", "fixture_record", f"Fixture row {number}: {error}")
        expected = len(teams) * (len(teams) - 1)
        if not records or len(valid) != expected:
            self.add("error", "fixture_coverage", f"{len(valid)} valid fixtures for {len(teams)} teams; round-robin expectation {expected}")
        if valid:
            self.report["schemas"]["fixture"] = shape(valid[0])
        self.report["coverage"].update(metadata_matches=len(records), valid_matches=len(valid), teams=len(teams))
        return valid

    def results(self, selection, fixtures):
        try:
            path = selection["csv"]
            payload = self.local(path).read_bytes()
            reader = csv.DictReader(io.StringIO(payload.decode("cp1252")))
            columns = reader.fieldnames or []
            records = list(reader)
            nulls = Counter(key for row in records for key in columns if not row.get(key))
            rows = read_results(payload)
            duplicates = [list(key) for key, count in Counter(row[:3] for row in rows).items() if count > 1]
            if duplicates:
                self.add("error", "csv_duplicate", f"Repeated date/home/away keys: {duplicates[:5]}")
            require(len(rows) == len(fixtures), "CSV and valid metadata row counts differ")
            joined = list(reconcile(fixtures, rows))
            unresolved = [row for row in joined if row["join_status"] != "matched"]
            if unresolved:
                self.add("error", "fixture_join", f"{len(unresolved)} unresolved fixture joins: {[row['match_id'] for row in unresolved[:5]]}")
            self.report["csv"] = dict(path=path, columns=columns, rows=len(rows), nulls=dict(nulls),
                                      duplicates=duplicates, joins=dict(Counter(row["join_status"] for row in joined)),
                                      unresolved=unresolved)
            if path.endswith("SP1_15.csv"):
                self.add("warning", "csv_mirror", "Pinned mirror used; equivalence to current direct publisher bytes is unverified")
            self.report["schemas"]["csv"] = {key: "string" for key in columns}
        except (OSError, KeyError, TypeError, ValueError, csv.Error) as error:
            self.add("error", "csv_source", error)

    def events(self, selection, fixtures):
        selected = selection.get("selected", [])
        require(isinstance(selected, list), "selection.selected must be an array")
        if not selected or any(not positive(mid) for mid in selected) or len(set(selected)) != len(selected):
            self.add("error", "selection", "Selection must contain distinct positive match IDs")
            selected = [mid for mid in selected if positive(mid)]
        index = {row["match_id"]: row for row in fixtures}
        seen, totals, metrics, observed = set(), Counter(), defaultdict(Counter), defaultdict(set)
        missing, examples = Counter(), []
        goals = Counter()
        available = {kind: len(list((self.raw / f"statsbomb/{kind}").glob("*.json"))) for kind in ("events", "lineups")}
        for mid in dict.fromkeys(selected):
            fixture = index.get(mid)
            if not fixture:
                self.add("error", "selection", f"Selected match {mid} absent from valid metadata")
                continue
            participants = {fixture[side + "_team"][side + "_team_id"] for side in ("home", "away")}
            lineup = self.load(self.raw / f"statsbomb/lineups/{mid}.json", list)
            try:
                require(len(lineup) == 2 and {row["team_id"] for row in lineup} == participants, "Lineup participants differ")
                for team in lineup:
                    roster = [row["player_id"] for row in team["lineup"]]
                    require(all(positive(player) for player in roster) and len(set(roster)) == len(roster), "Invalid or repeated lineup player ID")
            except (KeyError, TypeError, ValueError) as error:
                self.add("error", "lineup_record", f"{mid}: {error}")
            records = self.load(self.raw / f"statsbomb/events/{mid}.json", list)
            if not records:
                self.add("error", "empty_events", f"No event rows for selected match {mid}")
            for number, event in enumerate(records):
                totals["events"] += 1
                try:
                    eid = event["id"]
                    require(isinstance(eid, str) and bool(eid), "Missing event ID")
                    require(eid not in seen, f"Duplicate event ID {eid}")
                    seen.add(eid)
                    team = event["team"]["id"]
                    require(positive(team) and team in participants, "Event team is not a participant")
                    require(nonnegative(event["minute"]), "Invalid event minute")
                    kind = event["type"]["name"]
                    require(isinstance(kind, str) and bool(kind), "Missing event type")
                    player = event.get("player")
                    if player is None:
                        missing["player_id"] += 1
                    else:
                        require(isinstance(player, dict) and positive(player.get("id")), "Invalid player ID")
                        if not player.get("name"):
                            missing["player_name"] += 1
                    if kind == "Pass":
                        detail = event.get("pass")
                        require(isinstance(detail, dict), "Missing pass object")
                        outcome = detail.get("outcome")
                        require(outcome is None or isinstance(outcome, dict) and outcome.get("name") in PASS_OUTCOMES, "Invalid pass outcome")
                        metrics[team]["pass_attempts"] += 1
                        totals["pass_attempts"] += 1
                        if outcome is None:
                            metrics[team]["completed_passes"] += 1
                            totals["completed_passes"] += 1
                            if len(examples) < 5:
                                examples.append(dict(match_id=mid, event_id=eid, team_id=team, minute=event["minute"], convention="pass.outcome missing/null = completed"))
                    if kind == "Shot":
                        outcome = event["shot"]["outcome"]["name"]
                        require(outcome in SHOT_OUTCOMES, "Invalid shot outcome")
                        metrics[team]["shots"] += 1
                        totals["shots"] += 1
                        goals[mid] += outcome == "Goal"
                    totals["valid_events"] += 1
                    totals["own_goal_records"] += kind in ("Own Goal For", "Own Goal Against")
                    observed[team].add(mid)
                    if "event" not in self.report["schemas"]:
                        self.report["schemas"]["event"] = shape(event)
                except (KeyError, TypeError, ValueError) as error:
                    self.add("error", "event_record", f"{mid} event row {number}: {error}")
        if len(selected) < len(fixtures):
            self.add("warning", "event_coverage", f"Detailed selection covers {len(selected)} of {len(fixtures)} fixtures; no season-wide event claim")
        if missing:
            self.add("warning", "player_attribution", f"Missing player fields (often team-level events): {dict(missing)}")
        if totals["completed_passes"] > totals["pass_attempts"]:
            self.add("error", "pass_counts", "Completed passes exceed attempts")
        goal_differences = [dict(match_id=mid, fixture_goals=index[mid]["home_score"] + index[mid]["away_score"], shot_goals=goals[mid])
                            for mid in selected if mid in index and index[mid]["home_score"] + index[mid]["away_score"] != goals[mid]]
        if goal_differences:
            self.add("warning", "goal_reconciliation", f"Shot goals differ from official scores: {goal_differences}; own goals/coverage require review, official fixture scores remain authoritative")
        self.report["coverage"].update(selected_matches=len(selected), cached_event_files=available["events"], cached_lineup_files=available["lineups"])
        self.report["counts"] = dict(totals)
        self.report["missing_fields"] = dict(missing)
        self.report["completed_pass_examples"] = examples
        self.report["goal_differences"] = goal_differences
        return metrics, observed

    def references(self, selection, fixtures, metrics, observed):
        team_metrics = defaultdict(Counter)
        for row in fixtures:
            for side, other in (("home", "away"), ("away", "home")):
                tid = row[side + "_team"][side + "_team_id"]
                gf, ga = row[side + "_score"], row[other + "_score"]
                team_metrics[tid].update(matches_played=1, wins=int(gf > ga), draws=int(gf == ga),
                                         losses=int(gf < ga), goals_for=gf, goals_against=ga,
                                         points=3 if gf > ga else 1 if gf == ga else 0)
        for tid, values in team_metrics.items():
            values["goal_difference"] = values["goals_for"] - values["goals_against"]
            values["event_matches"] = len(observed[tid])
            for key in ("shots", "pass_attempts", "completed_passes"):
                values[key] = metrics[tid][key] if observed[tid] else None
        chosen = next((row for row in fixtures if row["match_id"] in selection.get("selected", [])), None)
        if chosen:
            self.report["references"] = dict(sample_fixture=dict(match_id=chosen["match_id"], home_score=chosen["home_score"], away_score=chosen["away_score"]),
                                             sample_team_id=chosen["home_team"]["home_team_id"],
                                             teams={str(key): dict(value) for key, value in team_metrics.items()})

    def compare(self, database):
        try:
            overview = database.historical_overview.find_one({"_id": "11/27"})
            require(bool(overview), "No published historical generation; run batch first")
            generation = overview["generation"]
            differences = []
            for tid, expected in self.report["references"]["teams"].items():
                actual = database.historical_teams.find_one({"generation": generation, "team_id": int(tid)}) or {}
                differences.extend(dict(team_id=int(tid), metric=key, expected=value, actual=actual.get(key))
                                   for key, value in expected.items() if actual.get(key) != value or key not in actual)
            for key, source in (("events", "events"), ("shots", "shots"), ("passes", "pass_attempts"), ("completed_passes", "completed_passes")):
                if overview.get(key) != self.report["counts"].get(source, 0):
                    differences.append(dict(metric=key, expected=self.report["counts"].get(source, 0), actual=overview.get(key)))
            self.report["mongo"] = dict(status="fail" if differences else "pass", generation=generation,
                                         teams_compared=len(self.report["references"]["teams"]), differences=differences)
            if differences:
                self.add("error", "mongo_comparison", f"{len(differences)} published metrics differ from independent source recount")
        except Exception as error:
            self.report["mongo"] = dict(status="fail", error=str(error))
            self.add("error", "mongo_comparison", error)

    def finish(self):
        findings = list(self.findings.values())
        self.report.update(status="fail" if any(f["level"] == "error" for f in findings) else "pass",
                           findings=findings, errors=sum(f["count"] for f in findings if f["level"] == "error"),
                           warnings=sum(f["count"] for f in findings if f["level"] == "warning"))
        return self.report


def review(directory=DATA, database=None):
    inspector = Review(directory)
    try:
        selection = inspector.sources()
        fixtures = inspector.fixtures()
        inspector.results(selection, fixtures)
        metrics, observed = inspector.events(selection, fixtures)
        inspector.references(selection, fixtures, metrics, observed)
        for path in ["statsbomb/matches/11/27.json", selection.get("csv", ""),
                     *(f"statsbomb/{kind}/{mid}.json" for mid in selection.get("selected", []) for kind in ("events", "lineups"))]:
            if path not in inspector.manifest_paths:
                inspector.add("error", "manifest_coverage", f"Selected source missing from manifest: {path}")
        if not selection.get("api"):
            inspector.add("warning", "optional_api", f"No authenticated historical API response in selection ({selection.get('api_status', 'unknown')}); preserved CSV is the complementary source")
        if database is not None:
            inspector.compare(database)
    except (OSError, KeyError, TypeError, ValueError) as error:
        inspector.add("error", "review_input", error)
    return inspector.finish()


def markdown(report):
    lines = ["# Historical source quality review", "", f"Status: **{report['status'].upper()}**; errors: {report['errors']}; warnings: {report['warnings']}.",
             f"Checked at: {report['checked_at']}", "", "## Coverage", "", "| Measure | Observed |", "| --- | ---: |"]
    lines += [f"| {key} | {value} |" for key, value in {**report["coverage"], **report["counts"]}.items()]
    lines += ["", "## Findings", ""]
    for finding in report["findings"]:
        lines += [f"- **{finding['level']} / {finding['code']}** ({finding['count']}): " + "; ".join(finding["examples"])]
    lines += ["", "## Source comparison", "", f"Mongo: `{report['mongo']['status']}`. Full provenance, missing fields, schemas and completed-pass examples are in quality_report.json.",
              "", "Official fixture scores include own goals. Event-based shot goals are a separate measure; discrepancies are reported, not silently substituted.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DATA)
    parser.add_argument("--compare-mongo", action="store_true", help="Read the active historical generation and compare against source recounts")
    args = parser.parse_args()
    database = None
    if args.compare_mongo:
        from .store import db
        database = db()
    report = review(args.data_dir, database)
    save_json(args.data_dir / "quality_report.json", report)
    (args.data_dir / "quality_report.md").write_text(markdown(report), encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("status", "errors", "warnings", "coverage", "counts", "mongo")}, ensure_ascii=True))
    raise SystemExit(0 if report["status"] == "pass" else 1)


if __name__ == "__main__":
    main()
