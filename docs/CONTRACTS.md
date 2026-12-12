# Data contracts

## Synthetic v1

The canonical Python model is football.contracts.Event. The portable field constraints and one complete wire message are in [the JSON Schema](../schemas/simulation_event.schema.json) and [the example](../schemas/example.json). The runtime also checks participant equality, timezone awareness and the event ID derivation.

Topic football.synthetic.events.v1 carries UTF-8 JSON keyed by simulation_id. Each simulation has two distinct StatsBomb 11/27 team IDs, an acting participant and an optional positive player ID. The generator samples a player from the acting team's available calibration lineups and leaves player attribution null when the team has no roster. Identifiers accept letters, digits, hyphens and underscores up to 64 characters. Sequence starts at 1. Match time is an integer minute from 0 to 90. The timestamp is a reproducible fictional UTC clock anchored to 2000-01-01. Kafka records actual publication time independently.

A pass has outcome completed or incomplete, a shot has goal or miss, and a foul has committed. An unknown field, outcome, team, timestamp, schema version or Kafka key mismatch routes the message to simulation_quarantine. A replay uses identical simulation ID, seed, calibration and generator version. Event ID is UUIDv5 in the URL namespace over football/v1/{simulation_id}/{sequence_no}. A new simulation gets a new ID.

## Mongo and recovery

| Collection | Key and payload |
|---|---|
| historical_overview | Singleton _id 11/27. Active generation, metadata/event/CSV counts, reconciliation and source audit. |
| historical_teams | Unique generation and team_id. Fixture results, sample-event metrics, source and UTC processing time. |
| historical_players | Unique generation, player_id and team_id. Player counts within the event sample. |
| historical_team_matches | Unique generation, team_id and match_id. Official fixture result from one participant's perspective; ISO date, opponent, venue, W/D/L, match points, match number and cumulative totals. Indexed by generation, team_id, date, match_id. |
| simulation_fixtures | _id simulation_id. Immutable home and away IDs. |
| simulation_events | Unique (simulation_id,event_id) and (simulation_id,sequence_no). Validated v1 payload, first write wins. |
| simulation_summaries | _id simulation_id. Latest minute, participants, score and match totals. |
| simulation_quarantine | _id partition/offset within the single topic. Reason, truncated payload and batch ID. |

MongoDB now enforces collection rules from `football.mongo_schema` with `validationLevel: strict` and `validationAction: error`. Batch checks/installs the four historical validators before preparing output; stream startup does the same for its four collections before creating indexes. The rules accept BSON int32/int64 values, preserve nullable unobserved metrics and player names/IDs, and reject malformed direct inserts or updates.

- Historical rules enforce scope/generation/source fields, nonnegative counters, completed passes <= attempts, season W/D/L and points arithmetic, coherent match results and goal differences.
- Synthetic rules enforce v1 fields, known/distinct participants, acting team membership, event/outcome combinations, sequence/minute limits and coherent summary counts/scores. Quarantine rules bound reason/payload lengths and batch numbers.
- Application validation still derives UUIDv5 identities, parses full timestamps and enforces immutable replay/fixture behavior. Collection validators cannot check relationships across documents or atomically commit Mongo and Parquet.

From the repository root, `docker compose run --rm jobs python -m football.mongo_schema` performs a read-only audit of both records and installed settings. Missing validators cause a nonzero result even when records are valid. Add `--apply` to audit existing data and install rules. Existing invalid records abort preflight before any validator changes; records are reported with counts and at most five IDs, never repaired or deleted. Different existing custom validators are refused for review. Installation is idempotent and preserves indexes and stored records; changes across collections are not a transaction. Run a single initializer and keep the normal single-writer arrangement.

A batch publishes its historical generation after preparing all three indexed views. Identical input hashes and metric versions reuse the same keys. Previous generations stay available for inspection. The team-history metric version is `metrics-v3-team-history`; the published overview records `history_version=1` and `team_match_rows`. Batch writes and reads back both Parquet tables before promoting the new season directory. A rerun recovers the previous directory if interrupted during promotion. Parquet and MongoDB publish separately. Run a single batch writer. Team ties in REST results use team_id for stable display.

Each stream micro-batch validates in offset order. Exact retries are accepted, conflicting payloads are quarantined. For every affected simulation the driver reads unique Mongo events, Spark recalculates totals, overwrites that simulation's Parquet directory and publishes a replacement summary. An interruption can temporarily leave an incomplete archive or lagging summary. Spark reprocesses the uncommitted offsets against persisted events and reconstructs both. One active worker owns the checkpoint. The three stores are eventually consistent.

## REST

Lists return JSON arrays, including empty arrays. An absent historical overview returns null. Unknown individual teams and simulations return HTTP 404. /api/metadata supplies simulation selector rows. Team and player limits are capped at 500. Team responses include goal_difference calculated from fixture totals. Player order accepts shots, pass_attempts or completed_passes and a team_id filter. Player names can be null when an ID is supplied without a name. Synthetic event pages use after (exclusive sequence cursor) and limit. /health checks process liveness, /ready pings Mongo and /docs lists typed responses.

### Team history and recent form

- `GET /api/historical/teams/{team_id}/matches?as_of=2016-01-17&limit=100` returns ascending `(date, match_id)` rows. `as_of` is an optional inclusive ISO date; the limit defaults to 100 and accepts 1–500. Cumulative values always start at the beginning of the season. This is played order, not scheduled matchweek or league position.
- Each match contains `team_id`, `name`, `match_id`, `date`, `opponent_id`, `opponent`, `venue` (`home`/`away`), `goals_for`, `goals_against`, `goal_difference`, `result` (`W`/`D`/`L`), `points`, `match_number`, `cumulative_points`, `cumulative_goals_for`, `cumulative_goals_against`, `cumulative_goal_difference`, `source` and `processed_at`.
- `GET /api/historical/teams/{team_id}/form?window=5&as_of=2016-01-17` selects the latest N eligible rows with a descending indexed query, then returns them oldest to newest. `window` defaults to 5 and accepts 1–10. The response includes the requested window/cutoff, actual `matches_played`, a `form` string such as `WDLWW`, wins/draws/losses, points, goals for/against/difference and the selected `matches`.
- Both routes read one published generation. Before a batch has published history, they return HTTP 503 with rerun guidance; an unknown team within a published generation returns 404. A valid team before its first fixture returns an empty match list or a form response with zero matches/totals and an empty form string. Invalid dates, limits and windows return 422.
- Existing routes and the synthetic v1 contract are unchanged. Rebuild the app/Spark images and rerun batch when upgrading from a pre-history generation. API requests read Mongo views; they do not run Spark or scan Parquet.
