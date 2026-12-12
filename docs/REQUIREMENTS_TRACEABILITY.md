# D3 requirements and implementation traceability

Reviewed 2026-12-12 against the five original files in `docs/reference`, the current code, and the team evidence. The lecturer's `SemesterProject_2026.pdf` is authoritative. D1/D2 define the agreed football scope; the Romanian aid's historical replay example does not replace D2's synthetic generator. Status describes implementation; evidence distinguishes previous checks, this rehearsal and human checks still pending.

## Lecturer's four D3 requirements

| Requirement | Status | Code and demonstration | Evidence and remaining work |
| --- | --- | --- | --- |
| Implemented pipeline components | Implemented | `football/ingest.py`, `batch.py`, `producer.py`, `stream.py`, `api.py`; `docker-compose.yml`; provisioned Grafana JSON | Historical path and streaming recovery were executed in Gabi/Tudor notes. Petri's rehearsal checks Kafka → Spark → Mongo → REST → Infinity and the separate archive. Distributed deployment is not demonstrated. |
| Current functionality | Implemented, acceptance partial | `scripts/setup.ps1`, `rehearse.ps1`, `smoke_test.ps1`, `verify_grafana.ps1`; historical history/form endpoints and synthetic match selector | Existing/new automated checks have executable commands. Fresh-machine reproduction, joint UX review and individual student explanation remain human acceptance gates. |
| Preliminary analytics | Implemented | Official season W/D/L, goals, points, chronological form; sampled shots/passes/player rankings; synthetic score/totals | Maria's independent review matched 380 CSV results and all 20 Mongo team views. Detailed event statistics cover three fixtures, not a season. Competition-specific standings tiebreakers are deferred. |
| Progress against project plan | Implemented | `D3_PROGRESS.md`, this table, team notes, `DEMO_SCRIPT.md` | Evidence is dated and bounded. D4 submissions and unmeasured extensions are listed explicitly below. |

## Pipeline, D2 milestones and engineering requirements

| Planned component or requirement | Status | Implementation / command | Scope and limitation |
| --- | --- | --- | --- |
| Multiple heterogeneous sources, including streaming | Implemented | Original StatsBomb JSON + direct publisher Football-Data CSV with preserved mirror; Python producer → Kafka | Publisher/mirror bytes differ; all 380 parsed result rows agree. Optional authenticated API absent. |
| Ingestion and identifiers | Implemented | `python -m football.ingest --limit 20`; manifest, hashes and exact mappings; optional `demo.ps1 -HistoricalMatches 20` | Twenty real event/lineup pairs verified. Direct publisher and mirror have 380 equivalent result rows but different bytes. Default quick start remains three matches; full-season event coverage is unmeasured. |
| Historical master storage | Implemented | `data/raw`, manifest and cache; `fixture_cache.py` | Raw cache is private/ignored. Local filesystem deployment is not distributed storage. |
| Batch processing and cleaned Parquet | Implemented | `docker compose run --rm batch`; `test_batch.py`, `test_historical.py` | Typed match/event read-back, safe pair promotion, reruns and rollback; original source counts retained. |
| Historical serving views and trends | Implemented | Indexed historical views; `/teams/220`, `/teams/220/matches`, `/teams/220/form`; Grafana form/history/cumulative timeline | Team, inclusive cutoff and last-N controls are provisioned and live-verified. History spans 380 fixtures; event/player metrics span only the selected sample. |
| Calibrated synthetic generation | Implemented, partial relative to D1 ambitions | `producer.py`, `data/calibration.json`, seed and simulation ID | Twenty-match calibration has five independently verified eligible team profiles plus pooled fallback. A fresh 60-event real stream exercised both and passed exact stores. Context-conditioned strength and full-season realism remain unmeasured. |
| Kafka and continuous processing | Implemented | KRaft broker/topic; real Structured Streaming Kafka source in `stream.py` | Single broker/partition and one worker. No high availability or multi-partition performance evidence. |
| Speed storage and recovery | Implemented | Unique event keys, checkpoint, replacement Mongo summaries and synthetic Parquet; `test_stream.py` and replay smoke | Eventually consistent stores; full affected simulation recomputed under an 1,800-event cap. |
| Mongo document structures and validation | Implemented | Eight strict/error collection validators in `mongo_schema.py`; automatic batch/stream initialization; read-only audit and explicit `--apply` | Existing 1,546 demo records passed preflight and all eight installed settings passed audit without data rewrites. Rules cover types/ranges and same-document arithmetic/participants; immutable identities and relationships across documents still use application checks. [Rules and limits](CONTRACTS.md#mongo-and-recovery) |
| REST and Grafana integration | Implemented, acceptance partial | Provisioned historical (16 panels) and synthetic (9 panels) dashboards; `verify_grafana.ps1` | Searchable team-scoped player selection/detail, history/form/timeline and readable exact KPI cards are live-verified. All 23 data targets/five query variables, player switches, stale/empty selections, UTC dates and history cutoffs passed. Browser checks are in Yasmine's follow-up. Joint student UX review remains open. |
| Source quality and independent validation | Implemented | `football.quality --compare-mongo`, `football.verify_historical`, `football.benchmark`; [larger-sample evidence](LARGER_SAMPLE.md) | 3/10/20 measured runs; all active twenty-match team/player counts independently checked. Source review holds event IDs in memory; full-season and distributed limits remain unmeasured. |
| Reproducibility and persisted state | Implemented, fresh-machine acceptance open | Compose pins, private fixture cache, setup and `rehearse.ps1 -Replay -CheckPersistence` | No normal command removes volumes. A second student's clean-machine rehearsal is still required. |
| Scalability considerations | Partial by design | `ARCHITECTURE.md`; partition/file report and bounded worker design | Local Spark, driver-side audit/collections and bounded simulations. No distributed/load-test success claimed. |
| AI use documented | Implemented | `AI_USAGE.md` and contribution notes | Agent execution does not establish personal student review or individual understanding. |
| Team size and participation | Open coordination | D1 names six; lecturer brief says 3–5 | Lecturer confirmation and attendance/individual explanation must be obtained by the team. No approval is inferred. |

## D4 and demonstration boundaries

Technical report and final slides are **missing final deliverables**, not prerequisites falsely presented as completed at D3. The final demonstration must integrate batch, streaming and analytics, with all members able to explain their work. The current platform supports a bounded local demonstration; a second-machine rehearsal, joint UX sign-off, full-season event measurements, distribution/high-availability claims and the six-member arrangement remain open.

Use [acceptance scenarios](ACCEPTANCE_SCENARIOS.md) for executable checks, [the walkthrough](DEMO_SCRIPT.md) for presenter order, and [the architecture questions](ARCHITECTURE_QA.md) for individual preparation. Actual current-run observations belong in [Petri's evidence](team/petri.md), not in unchecked boxes copied from a plan.
