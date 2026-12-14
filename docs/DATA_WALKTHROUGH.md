# How the football data moves through the platform

Use this as the in-depth companion to `presentation/index.html`. The deck introduces each stage visually. This guide gives the exact implementation locations and a speaking explanation. The account follows the checked-in code, rather than assuming every technology from a generic big-data architecture is present.

## 1. Start with the two questions

**Historical:** What happened in La Liga 2015/16, and what statistics can we calculate from the detailed matches we processed?

**Synthetic:** What has happened so far in a fictional match whose events are arriving over time?

Historical processing is a **batch**: a job reads a bounded set of files, calculates results, saves them and finishes. Synthetic processing is a **stream**: a worker keeps watching for new records and updates results in small batches. This is a local adaptation of a Lambda architecture. Calibration connects the paths, and they share a serving API. They do not calculate competing versions of the same real match.

```mermaid
flowchart LR
  SB[StatsBomb JSON] --> I[Python ingestion]
  CSV[Football-Data CSV] --> I
  I --> RAW[Raw files and provenance]
  RAW --> B[PySpark batch]
  B --> CP[Historical Parquet]
  B --> HM[(Mongo historical views)]
  B --> CAL[calibration.json]
  CAL --> P[Python fictional producer]
  P --> K[Kafka topic]
  K --> S[Spark Structured Streaming]
  S --> SE[(Mongo events and summaries)]
  S --> SP[Synthetic Parquet]
  HM --> A[FastAPI]
  SE --> A
  A --> G[Grafana with Infinity]
```

Say: “We preserve the source, calculate useful statistics, store results for fast reads, and show those results in a dashboard.”

## 2. Where every technology belongs

| Technology | Plain explanation | Concrete use here | Implementation |
|---|---|---|---|
| Python 3.11 | Language used to express the application's logic. | Downloading, validation, auditing, fictional event generation, database writes and API handlers. | `football/`, `docker/Dockerfile` |
| JSON | Text containing named fields, lists and nested objects. | StatsBomb inputs, manifests, calibration, Kafka payloads and REST responses. | `ingest.py`, `contracts.py`, `schemas/` |
| CSV | Text arranged as rows and columns. | Independent match result cross-check. | `history.py`, `audit.py` |
| SHA-256 | A fingerprint of file bytes. | Detect changed/corrupt source snapshots and identify batch inputs. | `fixture_cache.py`, `ingest.py`, `batch.py` |
| PySpark 3.5.7 | Python interface to Spark's table-processing engine. | Historical joins, grouping, metrics and cumulative history. | `batch.py` |
| Java 17 | Runtime required by Spark. | Runs Spark's JVM inside the Spark image. | Spark stage of `docker/Dockerfile` |
| Parquet | A typed column-oriented file format for analytical tables. | Historical match/event tables and per-simulation event archives. | `batch.publish_parquet`, `stream.process` |
| Kafka 3.9.1 | Durable ordered message log between publisher and consumer. | Carries fictional events in one topic with one partition. | `producer.py`, Compose `kafka`/`topic` |
| KRaft | Kafka's built-in metadata/controller mode. | One local process acts as broker and controller. No ZooKeeper service. | Kafka environment in Compose |
| Structured Streaming | Spark's continuous processing interface. | Reads Kafka and calls a handler on micro-batches. | `stream.py` |
| Pydantic | Validates typed Python data against rules. | Synthetic event contract, REST inputs and outputs. | `contracts.py`, `api.py`, `ledger.py` |
| MongoDB 7.0.16 | Database of structured documents. | Historical serving views, unique synthetic events, fixture identities, summaries and rejected records. | `store.py`, `mongo_schema.py` |
| PyMongo | Python driver for MongoDB. | Indexes, upserts, reads and schema installation. | `batch.py`, `ledger.py`, `stream.py`, `api.py` |
| FastAPI / Uvicorn | Web API framework and the process serving HTTP requests. | Exposes stored results as JSON and interactive `/docs`. | `api.py`, Compose `api` |
| Grafana 11.6.11 | Dashboard application. | Historical and fictional match views. | `docker/grafana/dashboards/` |
| Infinity 4.1.8 | Grafana plugin that fetches HTTP data. | Requests FastAPI JSON in Grafana's backend and maps fields to panels. | `docker/Grafana.Dockerfile`, datasource provisioning |
| Docker / Compose | Packages programs and defines how they run together. | Images, network, startup dependencies, ports and persistent storage. | `docker/`, `docker-compose.yml` |
| PowerShell / Windows launcher | Automates the ordered startup steps. | Setup, resume, live match, stop and checks. | `run.cmd`, `scripts/run.ps1` |
| pytest / HTTPX | Test runner and HTTP client. | Source checks, API tests and integration verification. | `tests/`, `requirements.txt` |
| Node.js | Utility runtime used during dashboard development. | Generates dashboard JSON. It is not a deployed service. | `scripts/build_dashboards.cjs` |

Versions above describe the repository pins. Spark runs with `local[2]`, a 768 MiB driver setting and two shuffle partitions. This is one laptop stack, not a deployed multi-machine cluster. There is no HDFS, S3, Airflow or separate frontend framework in this runtime.

## 3. Ingest historical source data

**Entry point:** `football/ingest.py`, function `ingest`. Compose runs it in the temporary `jobs` container.

StatsBomb supplies competition metadata, all season fixture results, selected event files and selected lineups. The source revision is pinned in `BASE`. Event files contain nested objects such as the event type, team, player and pass/shot outcome. Football-Data.co.uk supplies a CSV with fixture dates, team names and full-time scores. Team-name aliases allow comparison between providers.

For each source, ingestion first tries a fingerprint-verified existing raw cache. Online mode can download missing inputs with validation, bounded retries and backoff. When available, the private pinned fixture cache provides the quick sample. Offline mode avoids source HTTP requests and fails when it cannot find verified required data.

Before writing, the code checks required fields, season identity, lineup participants and event-team membership. It uses temporary `.part` files and renames completed files so a partial download does not become the official source file.

**Saved locally:**

| Path | Meaning |
|---|---|
| `data/raw/statsbomb/competitions.json` | Competition and season identities. |
| `data/raw/statsbomb/matches/11/27.json` | Season fixture metadata and official scores from StatsBomb. |
| `data/raw/statsbomb/events/<match_id>.json` | Detailed events for a selected real match. |
| `data/raw/statsbomb/lineups/<match_id>.json` | Team/player roster records for that match. |
| `data/raw/football_data_co_uk/` | Preserved result CSV. The manifest identifies publisher or pinned mirror. |
| `data/selection.json` | Explicit detailed-match selection and CSV path used by the batch. |
| `data/manifest.json` | Current run's source URLs, method, byte length, time, count and fingerprint. |
| `data/cache-index.json` | Fingerprint/provenance index used to validate reusable raw cache entries. |

Raw source files are excluded from Git and published image layers. The small private cache is prepared by `football/fixture_cache.py`; it is not embedded as raw downloadable data in the repository.

Say: “Ingestion brings data into our system and records exactly which source files we used. It has not yet calculated the dashboard statistics.”

## 4. Distinguish default sources from additional audits

`football/laliga.py` independently preserves official LaLiga result pages, validates their season/matchday identity, normalizes dates and compares the fixture results. Its raw HTML and verification outputs live under `data`. This is an optional audit, outside the standard quick-start pipeline. It does not supply the detailed pass/shot feed.

`FOOTBALL_DATA_API_KEY` enables an optional authenticated football-data.org historical request in ingestion. The verified project documentation reports no successful authenticated response. The app can work from the preserved StatsBomb data and CSV without a key. Never present optional integrations as mandatory or already exercised.

`docs/FULL_SEASON.md` records an earlier full-season run with 380 event/lineup pairs and 1,295,354 events. A fresh quick setup selects three detailed matches while retaining all 380 fixture results. Inspect `/api/historical/overview` and `data/selection.json` for the actual current coverage. Dataset size is a property of the selected snapshot, not an automatic consequence of starting the containers.

## 5. Audit the source before Spark computes statistics

**Location:** `football/audit.py`, with result normalization/reconciliation in `football/history.py`.

The audit loads the selected inputs, cross-checks match dates, mapped teams and full-time scores against the CSV, independently counts detailed events and checks their structure. It writes `data/validation.json`. A match join can be matched, missing, ambiguous or have a score conflict. Differences remain visible.

`football/quality.py` adds source quality reporting and optional comparison with Mongo. `football/verify_historical.py` independently verifies the historical serving results. These are inspection/verification tools, rather than new transport layers.

Say: “A successful download only proves we received bytes. These checks ask whether the files describe the expected matches and whether their results agree.”

## 6. Process historical data with Spark

**Entry point:** `football/batch.py`, `main` and `run`. Compose's `batch` service uses the Spark image.

1. `main` runs the source audit, loads the explicit selection and starts Spark.
2. `run` creates a typed fixture DataFrame and reads selected nested event JSON with an explicit schema.
3. It flattens nested fields into analytical columns: event ID, match ID, team ID, player ID, minute, event kind, pass completion and shot goal.
4. `team_metrics` creates a home and away perspective for each fixture, groups by team, calculates W/D/L, goals and points, and joins the detailed event statistics.
5. Player grouping counts passes and shots by `(player_id, team_id)`. Events with no player attribution still contribute to team totals.
6. `team_history` creates two perspectives per fixture and uses ordered Spark windows for match numbers and cumulative totals. The API later selects recent form from these published rows.
7. Independent source recounts and final history totals must agree with the Spark results before publication.

**DataFrame** means a table with typed columns. **Group by** means gathering rows with a common key, such as a team ID, before calculating totals. **Window** means a calculation over related rows in an order, such as adding each team's points after every fixture.

Example: a team with 28 wins and 6 draws has `28 × 3 + 6 = 90` points. A player with 8 completed passes out of 10 attempts has 80% completion. These are teaching examples of the formulas. StatsBomb marks a completed pass by omitting `pass.outcome`; an unobserved team has null event totals. Official goals include own goals, whereas shot-goal counts describe Shot records.

## 7. Save analytical files and publish historical views

The batch writes typed Parquet tables to:

```text
data/curated/competition=la_liga/season=2015_2016/matches/
data/curated/competition=la_liga/season=2015_2016/events/
```

`publish_parquet` first writes a temporary pair of tables, reads them back and checks row counts and types, then promotes the prepared directory. A previous directory supports recovery if promotion is interrupted. The event table can use multiple files with a maximum of 100,000 rows per file.

The driver uses PyMongo to publish these Mongo collections in database **football**:

| Collection | What a document represents |
|---|---|
| `historical_teams` | One team's season summary and detailed-sample metrics in a generation. |
| `historical_players` | One player/team's detailed-sample totals in a generation. |
| `historical_team_matches` | One fixture from one team's perspective, with cumulative values. |
| `historical_overview` | The active generation pointer and dataset/audit metadata, keyed `11/27`. |

A **generation** identifies a particular source-fingerprint set and metrics version. The batch upserts the indexed views first, then switches the overview to that generation. The API filters historical queries using the active generation, so a partially prepared new Mongo generation does not become the active dashboard dataset.

Parquet and Mongo publication are separate operations. There is no transaction spanning both stores. Use one batch writer. `data/batch_report.json` records processing evidence; `data/calibration.json` records probabilities for fictional event generation.

Say: “Parquet stores analytical tables on disk. Mongo stores the prepared results that the web API can read quickly.”

## 8. Generate a separate fictional match

**Location:** `football/producer.py`, functions `load_rates`, `generate` and `publish`.

The batch derives pass/shot/foul weights and completion/shot-goal probabilities. Teams with at least three observed detailed matches plus pass and shot samples receive their own rates. Others use pooled sample rates. If calibration is absent, the generator explicitly labels fallback rates. A player ID comes from the acting team's available lineup, or remains null when no roster exists.

For each new simulation, the producer chooses participants and emits validated pass, shot or foul events. The payload includes `simulation_id`, `event_id`, `sequence_no`, team IDs, event type/outcome, fictional clock and calibration source. `contracts.Event` enforces field and relationship rules. `schemas/simulation_event.schema.json` describes the portable wire constraints.

The generator is reproducible with the same simulation ID, seed, calibration, rosters and generator version. A fresh ID changes the generated sequence even with seed 7. UUIDv5 derives the event ID from simulation ID and sequence number. The payload clock starts from a fictional UTC epoch in 2000; Kafka separately records publication time. It is not the wall-clock time of a real live match.

## 9. Publish messages into Kafka

The producer uses `kafka-python` to send UTF-8 JSON to **`football.synthetic.events.v1`**, keyed by simulation ID. It waits for acknowledgment. The Compose `topic` job creates one partition with replication factor one before the producer/consumer can start.

Kafka assigns each record a partition and **offset**, its position in that partition's log. Kafka holds messages so producer and Spark do not have to run at precisely the same speed. Its log can contain earlier matches and duplicate replay messages, so a topic's final offset is not a unique-event count for one simulation.

Inside Compose, clients connect to **`kafka:9092`**. A host client can use the loopback listener on **`127.0.0.1:29092`** by default. KRaft manages broker metadata inside Kafka. A single broker has no replicated-broker fault tolerance.

## 10. Consume and validate with Structured Streaming

**Location:** `football/stream.py`, `main`, `decode` and `process`; immutable acceptance logic in `football/ledger.py`.

`main` subscribes to Kafka, requests earliest offsets for a new query, limits each trigger to 300 offsets and schedules a trigger every five seconds. On restart, its existing checkpoint determines where to resume. A processing trigger is a scheduling interval, not a latency guarantee.

`decode` extracts the key, JSON text, partition and offset and uses a Spark schema to decode the fields. `process` handles messages in partition/offset order. Pydantic validates the original payload, and the ledger compares it with Spark's decoded values and the Kafka key. Fixture participants must remain immutable.

Accepted events go to `simulation_events`. Unique indexes protect both `(simulation_id, event_id)` and `(simulation_id, sequence_no)`. Exact duplicates retain the first record and still trigger downstream repair. Invalid messages or conflicting replays go to `simulation_quarantine`, keyed by partition/offset, with a bounded reason and payload. The stream can continue processing valid records.

Say: “Kafka delivers records. Our contract decides whether each record is a valid event, and unique identities prevent an exact replay from increasing the score twice.”

## 11. Recalculate and save a fictional match

For each affected simulation, the worker reads all its unique Mongo events, creates a Spark DataFrame and recalculates event count, latest minute, goals, shots, passes, completions and fouls. It overwrites:

```text
data/synthetic/simulation_id=<id>/
```

It then replaces that simulation's document in `simulation_summaries`. The other stream collections are `simulation_fixtures` for immutable participant identities and `simulation_quarantine` for rejected records.

The checkpoint lives inside the Spark container at **`/state/checkpoints/v1`**, backed by the named **stream-state** volume. It records streaming progress. It does not hold the dashboard's match summary.

Offsets commit after the micro-batch handler succeeds. If the worker fails between Mongo event insertion, Parquet writing and summary replacement, reprocessing sees persisted events and reconstructs the derived outputs. During recovery the stores can disagree temporarily. This is eventual consistency with application deduplication, not an atomic transaction across Kafka, Mongo and Parquet.

Keep one worker per checkpoint. The application bounds a simulation to 1,800 event slots. Reading and recomputing a whole simulation makes this local recovery approach manageable; much larger workloads would need a different state/write design.

## 12. Publish results through FastAPI

**Location:** `football/api.py`. Uvicorn hosts the app on port 8000 inside its container. The API uses `store.db`, a cached PyMongo client connecting to `mongodb://mongo:27017`, database `football`.

| Route | Used for |
|---|---|
| `/health` | Is the API process alive? |
| `/ready` | Can the API ping Mongo? It does not prove a dataset is present. |
| `/api/historical/overview` | Source counts, coverage and reconciliation metadata. |
| `/api/historical/teams` and `/{team_id}` | Season standings and selected-team totals. |
| `/api/historical/players` | Player totals with team filtering and sorting. |
| `/api/historical/teams/{team_id}/matches` | Stored chronological history with an inclusive optional date cutoff. |
| `/api/historical/teams/{team_id}/form` | Most recent eligible N history rows, displayed oldest to newest. |
| `/api/metadata` | Simulation selector IDs, capped at 500. |
| `/api/simulations` and `/{simulation_id}` | Fictional match summaries. |
| `/api/simulations/{simulation_id}/events` | Unique events paged by sequence cursor. |
| `/docs` | Interactive documentation for exploring requests and JSON responses. |

The API reads Mongo serving collections. It does not scan Parquet or start Spark for each request. Most metrics are precomputed, while form totals and some response fields are calculated from already-published rows at request time. Pydantic validates parameters and response shapes. Unknown individual entities return 404; unavailable history can return 503; invalid parameters return 422.

Here, “published” means made available through the local serving API and dashboards. Compose binds the exposed services to loopback. This is not an internet deployment.

## 13. Display with Grafana and Infinity

**Location:** dashboard JSON under `docker/grafana/dashboards/`, provisioning under `docker/grafana/provisioning/`.

Grafana loads the dashboards and the provisioned **Football REST** datasource. Infinity makes HTTP requests from Grafana's backend to **`http://api:8000`** and maps returned JSON fields into tables/charts. Backend parsing and explicit column mappings are configured in the dashboard queries.

The browser opens **`http://localhost:3000`** by default. The Historical La Liga dashboard reads historical endpoints. The Synthetic Match Monitor reads simulation endpoints and refreshes every five seconds. Team/player/simulation selectors supply query parameters. Both pages support anonymous viewing in the local setup.

`localhost` means the current machine or container. Inside Grafana, `localhost:8000` would refer to Grafana's own container. Compose's service name `api` reaches the API container. That is why the browser and the datasource use different addresses.

## 14. Locate persistent storage

| Storage | Host/container relationship | What survives Stop |
|---|---|---|
| Repository `data/` | Bind-mounted as `/app/data` in application/Spark containers. | Raw sources, reports, historical and synthetic Parquet, calibration and selection. |
| `mongo` named volume | Mounted at `/data/db`. | All Mongo documents and indexes. |
| `kafka` named volume | Mounted at `/var/lib/kafka/data`. | Kafka topic log and broker data. |
| `stream-state` named volume | Mounted at `/state`. | Spark stream checkpoint and progress. |
| `grafana` named volume | Mounted at `/var/lib/grafana`. | Grafana's own database/settings. The source-of-truth dashboard definitions are mounted separately from the repository. |

Compose normally prefixes named volumes with `football-analytics_`. Docker Desktop manages their physical locations in its Linux storage. `docker compose stop` retains them. Removing a temporary job container also retains writes in mounted storage. Files saved only in a container's writable layer are a different case and can disappear when it is removed.

## 15. Trace one event in your explanation

Use a hypothetical completed pass by the home team. Give it a new simulation ID and sequence number 1.

1. `producer.generate` creates its fields and Pydantic validates them.
2. `producer.publish` sends the JSON to Kafka with the simulation ID as key.
3. Kafka appends the message and assigns its offset.
4. Spark reads it in a micro-batch and decodes the JSON.
5. The ledger validates key/participants/identity and inserts the unique Mongo event.
6. Spark recalculates totals, writes the simulation's Parquet archive and replaces its Mongo summary. Event count, pass attempts and completions each increase by one. Score stays unchanged.
7. FastAPI reads the summary when requested.
8. Grafana's next refresh requests the API through Infinity and displays the updated counters.
9. If the exact message is retried, its unique identity prevents an extra count. If a changed payload reuses that identity, quarantine records the conflict.

## 16. Questions beginners often ask

**Why keep both raw JSON and Parquet?** Raw files preserve the original evidence. Parquet stores the typed, flattened analytical tables that processing produced.

**Why Mongo as well?** It provides indexed documents for interactive API reads and the persisted unique-event ledger used during stream recovery.

**Why Kafka as well?** It separates publication from consumption and retains the transport log. It does not replace the serving database or the analytical archive.

**Does Kafka calculate the score?** Spark calculates it from accepted events. Kafka transports and stores messages.

**Does Grafana read Mongo directly?** This project routes Grafana through Infinity and FastAPI. The API reads Mongo.

**Are the live events real?** They are fictional, with probabilities derived from historical data. Historical results remain separate.

**Does starting the app process the full season?** The launcher reuses published history. A fresh empty setup uses three detailed matches unless an existing selection says otherwise. Full-season processing is an intentional separate workflow.

**What has been verified?** Earlier source/full-season checks are documented in `FULL_SEASON.md`. The new launcher has controlled tests for preservation, initialization and error handling. This restricted session cannot access the Docker engine, so a live startup and IDE launch remain to be checked in the user's session.
