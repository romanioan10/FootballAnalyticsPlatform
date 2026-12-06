# Tudor — Streaming reliability and recovery

Start with football/stream.py, football/ledger.py, tests/test_stream.py and scripts/smoke_test.ps1.

## Changes on feature/d3-tudor

- `stream.decode()` and `stream.ensure_indexes()` were extracted from `main()`, so tests run the exact production Kafka decode and Mongo indexes. Behaviour is unchanged.
- The worker logs `stream batch=N quarantined=K` when a micro-batch quarantines messages. Bad input is now visible in `docker compose logs stream`.
- `tests/test_stream.py` runs `stream.process` with real Spark against a disposable database in the Compose Mongo. The database is dropped after each test. The file skips in the app image and on a bare host.

| Test | Asserts |
|---|---|
| duplicates, out-of-order, restart replay | Duplicates inside one batch, shuffled sequences, and a full forward and reversed replay in later batches give 40 Mongo events, 40 Parquet rows, no quarantine and a summary equal to an independent Python recount. |
| crash between event write and archive | The Parquet write fails after events are stored. The summary and archive lag and the batch is not committed. Re-running the same batch rebuilds both completely. |
| latest valid minute | The summary minute is the maximum accepted minute, even when the last event arrives first. |
| isolated simulations | Two interleaved simulations each match their own recount and archive. |
| quarantine | Wrong key, null key, pass with goal outcome, unknown field, malformed JSON, conflicting replay and changed participants are all quarantined with a reason and never counted. A correctly keyed retry is then accepted. |

Mutation check: replacing `max(minute)` with `last(minute)` and disabling the conflicting-replay check made all four tests that existed then fail.

## Evidence (Docker Desktop, 2026-12-06, base commit dede670 + working tree above)

Environment: Windows 10, Docker 29.1.3, 12 CPUs, about 7.6 GB for Docker, offline quick mode (3 detailed matches).

| Step | Command | Expected | Observed |
|---|---|---|---|
| Baseline tests | `.\scripts\setup.ps1` | pytest passes | 10 passed, 1 skipped (stream tests skip in the app image) |
| Stream tests | `docker compose run --rm batch python -m pytest -v tests/test_stream.py` | all pass | 5 passed |
| End-to-end | `.\scripts\demo.ps1 -Offline -SimulationId tudor-01` | 90 events through Kafka → Spark → Mongo → API, totals equal a recount | 90 events. 218 vs 212, 0–0, 86 passes (58 completed), 1 shot, 3 fouls, minute 8 |
| Restart replay | `.\scripts\smoke_test.ps1 -SimulationId tudor-01 -Count 90 -Replay` | 91 unique events after the restart and the 91-event re-publication | 91 events, metrics equal the recount, stream log `batch=13 events=91` |
| Store agreement | `kafka-get-offsets.sh`, mongosh count, Spark Parquet read | Kafka messages ≥ unique events, Mongo = Parquet | Kafka offset 181. Mongo 91, Parquet 91 rows / 91 distinct IDs |
| Quarantine via Kafka | 4 bad messages + valid seq 92 published with kafka-python | 4 quarantined, summary 92 | `batch=14 quarantined=4`. Reasons were outcome incompatible, Kafka key differs, invalid JSON and conflicting replay (offsets 0/181–0/184). Summary 92 |
| Hard kill mid-run | `docker compose kill stream` 14 s into a 120-event run (`tudor-02`, seed 21, 0.25 s interval), then `docker compose up -d stream` | No loss, no double count | Summary held at 31 while down. It reached 120 events 17 s after restart. Smoke recount passed. Parquet 120/120 distinct. `tudor-01` was unchanged at 92 |

One Spark `Heartbeater` NullPointerException warning appeared at 12:57:24, during the first demo's executor registration. Processing continued and all later checks passed. It was not investigated further.

## Notes and limits

- The checkpoint commits offsets only after events, archive and summary are written. A crash in between leaves the archive and summary behind until Spark re-runs the uncommitted batch, as the crash test and hard-kill run show.
- Every affected simulation is recomputed in full from Mongo. Cost grows with simulation length (cap 1,800 events). Latency at the cap and a multi-partition topic were not measured.
- The guide's shot outcomes (`saved/off_target/blocked`) differ from the agreed contract (`goal/miss`). The contract was left unchanged; any change needs Roman and the team.
