import argparse
import json
import random
import time
from datetime import datetime, timedelta, timezone

from .contracts import Event, identity
from .ingest import DATA

TOPIC = "football.synthetic.events.v1"
# Verified participants in the bundled 11/27 match metadata.
DEFAULT = dict(teams=[220, 1041, 221, 322], weights=[88, 5, 7], completion=.78,
               goal=.12, source="uncalibrated demo fallback")


def generate(simulation_id, seed, count, rates):
    if not 1 <= count <= 1800:
        raise ValueError("Choose 1 to 1800 events")
    rng = random.Random(seed)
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
        yield Event(schema_version=1, competition="la_liga", season="2015_2016",
                    simulation_id=simulation_id, sequence_no=seq, event_id=identity(simulation_id, seq),
                    match_clock_minute=clock // 60, home_team_id=home, away_team_id=away,
                    team_id=team, outcome=outcome, event_type=kind,
                    event_timestamp=(epoch + timedelta(seconds=clock)).isoformat(),
                    calibration_source="StatsBomb team sample" if team_rates else rates["source"])


def main():
    from kafka import KafkaProducer
    cli = argparse.ArgumentParser()
    cli.add_argument("--simulation-id", required=True)
    cli.add_argument("--seed", type=int, default=1)
    cli.add_argument("--max-events", type=int, default=60)
    cli.add_argument("--interval", type=float, default=.5)
    cli.add_argument("--duration", type=float)
    args = cli.parse_args()
    if args.interval < 0 or (args.duration is not None and args.duration <= 0):
        cli.error("Invalid duration or interval")
    path = DATA / "calibration.json"
    rates = json.loads(path.read_bytes()) if path.exists() else DEFAULT
    producer = KafkaProducer(bootstrap_servers="kafka:9092", acks="all", retries=5)
    start = time.monotonic()
    count = 0
    try:
        for event in generate(args.simulation_id, args.seed, args.max_events, rates):
            if args.duration and time.monotonic() - start >= args.duration:
                break
            producer.send(TOPIC, key=args.simulation_id.encode(), value=event.model_dump_json().encode()).get(timeout=30)
            count += 1
            time.sleep(args.interval)
        producer.flush(timeout=30)
    finally:
        producer.close(timeout=15)
    print(f"Published {count} events to {TOPIC} ({rates['source']})")


if __name__ == "__main__":
    main()
