import argparse
import json
import math
import os
import random
import time
from datetime import datetime, timedelta, timezone
from typing import get_args

from pydantic import TypeAdapter

from .contracts import Event, SimId, TeamId, identity
from .ingest import DATA

TOPIC = "football.synthetic.events.v1"
# Verified participants in the bundled 11/27 match metadata.
DEFAULT = dict(teams=[220, 1041, 221, 322], weights=[88, 5, 7], completion=.78,
               goal=.12, source="uncalibrated demo fallback")


def load_rates(directory):
    path = directory / "calibration.json"
    rates = json.loads(path.read_bytes()) if path.exists() else DEFAULT.copy()
    # Use the same match sample as batch even if ingestion selected another slice later.
    rosters = {}
    matches = rates.get("matches")
    selection = directory / "selection.json"
    if matches is None and selection.exists():
        matches = json.loads(selection.read_bytes())["selected"]
    for match_id in matches or []:
        lineup = directory / f"raw/statsbomb/lineups/{match_id}.json"
        if lineup.exists():
            for team in json.loads(lineup.read_bytes()):
                players = rosters.setdefault(team["team_id"], set())
                players.update(p["player_id"] for p in team["lineup"])
    rates["rosters"] = {team: sorted(players) for team, players in rosters.items()}
    return rates


def validate(simulation_id, count, rates):
    TypeAdapter(SimId).validate_python(simulation_id)
    if not 1 <= count <= 1800:
        raise ValueError("Choose 1 to 1800 events")
    teams = rates.get("teams", [])
    if (len(teams) < 2 or any(type(t) is not int or t not in get_args(TeamId) for t in teams)
            or len(set(teams)) != len(teams)):
        raise ValueError("Expected distinct season participants")
    for roster in rates.get("rosters", {}).values():
        if any(type(player) is not int or player <= 0 for player in roster):
            raise ValueError("Invalid lineup player ID")
    for profile in [rates, *rates.get("by_team", {}).values()]:
        weights = profile.get("weights", [])
        if (len(weights) != 3 or any(type(w) not in (int, float) or not math.isfinite(w) or w < 0 for w in weights)
                or not 0 < sum(weights) < math.inf):
            raise ValueError("Invalid pass, shot and foul weights")
        if any(type(p) not in (int, float) or not 0 <= p <= 1 for p in (profile.get("completion"), profile.get("goal"))):
            raise ValueError("Invalid success probability")


def generate(simulation_id, seed, count, rates):
    validate(simulation_id, count, rates)
    rng = random.Random(f"{seed}/{simulation_id}")
    home, away = rng.sample(sorted(rates["teams"]), 2)
    clock = 0
    epoch = datetime(2000, 1, 1, tzinfo=timezone.utc)
    for seq in range(1, count + 1):
        clock = min(5400, clock + rng.randint(2, 9))
        team = rng.choice([home, away])
        team_rates = rates.get("by_team", {}).get(str(team))
        probabilities = team_rates or rates
        kind = rng.choices(["pass", "shot", "foul"], probabilities["weights"])[0]
        if kind == "pass":
            outcome = "completed" if rng.random() < probabilities["completion"] else "incomplete"
        elif kind == "shot":
            outcome = "goal" if rng.random() < probabilities["goal"] else "miss"
        else:
            outcome = "committed"
        players = rates.get("rosters", {}).get(team)
        source = rates["source"]
        if team_rates:
            source = "StatsBomb team sample"
        elif rates.get("matches"):
            source = "league fallback: " + source
        yield Event(schema_version=1, competition="la_liga", season="2015_2016",
                    simulation_id=simulation_id, sequence_no=seq, event_id=identity(simulation_id, seq),
                    match_clock_minute=clock // 60, home_team_id=home, away_team_id=away,
                    team_id=team, player_id=rng.choice(players) if players else None, outcome=outcome, event_type=kind,
                    event_timestamp=(epoch + timedelta(seconds=clock)).isoformat(),
                    calibration_source=source)


def validate_speed(interval, duration):
    if not math.isfinite(interval) or interval < 0:
        raise ValueError("Interval must be finite and nonnegative")
    if duration is not None and (not math.isfinite(duration) or duration <= 0):
        raise ValueError("Duration must be finite and positive")


def publish(producer, events, interval, duration=None):
    validate_speed(interval, duration)
    next_send = time.monotonic()
    deadline = None if duration is None else next_send + duration
    count = 0
    for event in events:
        if count:
            wake_at = next_send if deadline is None else min(next_send, deadline)
            time.sleep(max(0, wake_at - time.monotonic()))
        if deadline is not None and time.monotonic() >= deadline:
            break
        # Pace from the actual send so slow acknowledgments never cause catch-up bursts.
        next_send = time.monotonic() + interval
        producer.send(TOPIC, key=event.simulation_id.encode(),
                      value=event.model_dump_json().encode()).get(timeout=120)
        count += 1
    producer.flush(timeout=30)
    return count


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--simulation-id", required=True)
    cli.add_argument("--seed", type=int, default=1)
    cli.add_argument("--max-events", type=int, default=60)
    cli.add_argument("--interval", type=float, default=.5)
    cli.add_argument("--duration", type=float)
    args = cli.parse_args()
    rates = load_rates(DATA)
    try:
        validate(args.simulation_id, args.max_events, rates)
        validate_speed(args.interval, args.duration)
    except ValueError as exc:
        cli.error(str(exc))
    from kafka import KafkaProducer
    producer = KafkaProducer(bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"),
                             acks="all", retries=5, retry_backoff_ms=500,
                             max_in_flight_requests_per_connection=1, max_block_ms=30000)
    try:
        events = generate(args.simulation_id, args.seed, args.max_events, rates)
        count = publish(producer, events, args.interval, args.duration)
    finally:
        producer.close(timeout=15)
    print(f"Published {count} events to {TOPIC} ({rates['source']})")


if __name__ == "__main__":
    main()
