"""Read-only acceptance recount across REST, Mongo and synthetic Parquet."""
import argparse
import json
from datetime import datetime, timezone
from urllib.parse import quote
from urllib.request import urlopen

from pydantic import TypeAdapter

from .contracts import Event, SimId
from .ingest import DATA, save_json


def require(condition, message):
    if not condition:
        raise ValueError(message)


def recount(rows, simulation_id, count):
    require(len(rows) == count, f"Expected {count} events, received {len(rows)}")
    events = [Event.model_validate(row) for row in rows]
    require(all(event.simulation_id == simulation_id for event in events), "Events from another simulation")
    require(len({event.event_id for event in events}) == count, "Duplicate event IDs")
    require(sorted(event.sequence_no for event in events) == list(range(1, count + 1)), "Missing or repeated event sequence")
    participants = {(event.home_team_id, event.away_team_id) for event in events}
    require(len(participants) == 1, "Fixture participants changed")
    ordered = sorted(events, key=lambda event: event.sequence_no)
    require([event.match_clock_minute for event in ordered] == sorted(event.match_clock_minute for event in ordered), "Match clock moved backwards")
    home, away = next(iter(participants))
    goals = [event for event in events if event.event_type == "shot" and event.outcome == "goal"]
    return dict(simulation_id=simulation_id, home_team_id=home, away_team_id=away, events=count,
                minute=max(event.match_clock_minute for event in events),
                home_score=sum(event.team_id == home for event in goals),
                away_score=sum(event.team_id == away for event in goals),
                shots=sum(event.event_type == "shot" for event in events),
                pass_attempts=sum(event.event_type == "pass" for event in events),
                completed_passes=sum(event.event_type == "pass" and event.outcome == "completed" for event in events),
                fouls=sum(event.event_type == "foul" for event in events))


def read_events(fetch, simulation_id, count):
    rows, after = [], 0
    while True:
        page = fetch(f"/api/simulations/{quote(simulation_id)}/events?limit=500&after={after}")
        require(isinstance(page, list), "REST event page is not an array")
        if not page:
            break
        sequences = [row["sequence_no"] for row in page]
        require(sequences == sorted(set(sequences)) and min(sequences) > after, "REST event cursor did not advance in order")
        rows.extend(page)
        require(len(rows) <= count, "REST returned more events than the expected settled snapshot")
        after = max(sequences)
    return rows


def compare_stores(api_rows, mongo_rows, parquet_rows, summary, simulation_id, count):
    expected = recount(api_rows, simulation_id, count)
    for metric, value in expected.items():
        require(summary.get(metric) == value, f"REST summary {metric}: {summary.get(metric)!r} != source recount {value!r}")
    canonical = {row["event_id"]: Event.model_validate(row).model_dump() for row in api_rows}
    for label, rows in (("Mongo", mongo_rows), ("Parquet", parquet_rows)):
        require(recount(rows, simulation_id, count) == expected, f"{label} metrics disagree with REST events")
        require({row["event_id"]: Event.model_validate(row).model_dump() for row in rows} == canonical,
                f"{label} event payloads disagree with REST events")
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulation-id", required=True)
    parser.add_argument("--expected-count", type=int, required=True)
    parser.add_argument("--api-url", default="http://api:8000")
    args = parser.parse_args()
    try:
        TypeAdapter(SimId).validate_python(args.simulation_id)
        require(1 <= args.expected_count <= 1800, "Expected count must be 1–1800")
    except ValueError as error:
        parser.error(str(error))

    def fetch(path):
        with urlopen(args.api_url.rstrip("/") + path, timeout=10) as response:
            return json.load(response)

    from .store import db
    spark = None
    report = dict(simulation_id=args.simulation_id, checked_at=datetime.now(timezone.utc).isoformat())
    try:
        from pyspark.sql import SparkSession
        api_rows = read_events(fetch, args.simulation_id, args.expected_count)
        mongo_rows = list(db().simulation_events.find({"simulation_id": args.simulation_id}, {"_id": 0}))
        spark = SparkSession.builder.master("local[1]").appName("simulation-acceptance").getOrCreate()
        archive = DATA / "synthetic" / f"simulation_id={args.simulation_id}"
        parquet_rows = [row.asDict() for row in spark.read.parquet(str(archive)).collect()]
        summary = fetch(f"/api/simulations/{quote(args.simulation_id)}")
        expected = compare_stores(api_rows, mongo_rows, parquet_rows, summary, args.simulation_id, args.expected_count)
        stored = db().simulation_summaries.find_one({"_id": args.simulation_id}) or {}
        require(all(stored.get(key) == value for key, value in expected.items()), "Stored Mongo summary disagrees with recount")
        report.update(status="pass", counts=dict(rest=len(api_rows), mongo=len(mongo_rows), parquet=len(parquet_rows)), summary=expected)
    except Exception as error:
        report.update(status="fail", error=str(error))
    finally:
        if spark is not None:
            spark.stop()
    save_json(DATA / "acceptance" / f"{args.simulation_id}.json", report)
    print(json.dumps(report))
    raise SystemExit(0 if report["status"] == "pass" else 1)


if __name__ == "__main__":
    main()
