"""Accept one immutable event for the single local stream writer."""
from .contracts import Event


def accept(database, key, payload, parsed):
    event = Event.model_validate_json(payload)
    if key != event.simulation_id:
        raise ValueError("Kafka key differs from payload")
    if parsed != event.model_dump():
        raise ValueError("Spark decoder and v1 contract disagree")
    participants = {"home_team_id": event.home_team_id, "away_team_id": event.away_team_id}
    header = database.simulation_fixtures.find_one_and_update(
        {"_id": key}, {"$setOnInsert": participants}, upsert=True)
    if header and any(header[k] != v for k, v in participants.items()):
        raise ValueError("Fixture participants changed")
    identity = {"simulation_id": key, "event_id": event.event_id}
    old = database.simulation_events.find_one_and_update(identity, {"$setOnInsert": parsed}, upsert=True)
    if old and any(old[k] != v for k, v in parsed.items()):
        raise ValueError("Conflicting replay")
    # Include exact duplicates so a retry finishes any interrupted downstream writes.
    return key
