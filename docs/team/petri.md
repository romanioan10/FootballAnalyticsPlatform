# Petri — Requirements traceability, UX tests and live demonstration

Branch `feature/d3-petri`, based on Maria's local source-quality contribution over `6463602`. Executed 2026-12-12 at Gabi's request. These are agent-executed checks; Petri's individual review, a joint review with Yasmine and lecturer approval are not claimed.

## Delivered work

- [Requirements traceability](../REQUIREMENTS_TRACEABILITY.md) maps all four lecturer D3 requirements and relevant D2 components to actual modules, commands, evidence and limitations. D4 submissions are separate.
- [Acceptance scenarios](../ACCEPTANCE_SCENARIOS.md) distinguish real integration checks, controlled unit cases and manual/fresh-machine checks.
- `football.verify_simulation` independently recounts validated REST events and compares exact IDs/payloads, counts and summary with Mongo and synthetic Parquet. It fails on missing/duplicate events, wrong counters, changed payloads or broken pagination and writes an acceptance JSON report.
- The existing smoke script now checks the archive as well as REST and Mongo. It validates parameters/cursor progress and surfaces non-404 polling failures. The request timeout is configurable (`-RequestTimeoutSec`, default 15 s).
- `scripts/rehearse.ps1` uses a fresh ID, the real Kafka producer and Spark worker, optional prefix replay/sentinel, and optional non-destructive stop/start checks. Existing records/volumes are never reset.
- [Presentation script](../DEMO_SCRIPT.md) assigns all six presenters a planned 7.5-minute warm-stack sequence. [Architecture questions](../ARCHITECTURE_QA.md) support individual preparation; no human timing/understanding is inferred.

## Executed tests and live observations

| Check | Observed result |
| --- | --- |
| New recount tests | Seven passed, covering shuffled store order, duplicate/missing/wrong-ID events, unchanged counts with changed payload, wrong summary and pagination progress. |
| Full application suite in pinned app runtime | 45 passed, one existing Starlette/AnyIO deprecation warning. Includes 14 Maria source-quality cases and existing ingestion/API/generator tests. |
| Full Spark integration suite | `tests/test_batch.py tests/test_stream.py tests/test_historical.py`: 10 passed in 329.01 s, no skips; one existing Starlette/AnyIO warning. These checks use isolated temporary storage/databases. |
| PowerShell unit checks | `verify_smoke_unit.ps1` passed expected-count polling and rejection of non-404 network failure. `verify_grafana_unit.ps1` passed substitution, decoding, null/zero handling and rejection of wrong/missing values/parser errors. |
| Dashboard static checks and generator syntax | Both nine-panel dashboards passed; one historical and three synthetic variables. JavaScript and Python/PowerShell parsing passed. |
| Live Grafana verifier after the query fix | All 16 data-panel targets and four variable queries matched REST for `petri-refresh-632d4d1d` (180 events). A second team and missing/empty simulation selection also passed. Plugin 4.1.8, datasource health and actual queries were exercised, not inferred from Compose. |
| First live rehearsal (`petri-f98132b2`) | Producer sent 90 events; worker published 90. The newly bounded 5 s REST poll timed out under cold-start load. This run failed before replay; it is not a successful 91-event acceptance claim. Polling still surfaces non-404 failures; default HTTP timeout was made configurable and raised to 15 s. |
| Retry and persistence (`petri-308a3609`) | Completed all functional checks in 605.26 s: 90 initial events, restarted worker, replayed prefix plus sentinel, 91 unique events with identical payloads/counters across REST/Mongo/Parquet. Stopped/started stream, API, Grafana, Mongo and Kafka without deleting volumes; full panel and exact store checks passed again and the summary was unchanged. Evidence: `data/acceptance/petri-308a3609.json`, `rehearsal-petri-308a3609.json` and `data/petri_rehearsal_retry.log`. |
| Actual browser auto-refresh (`petri-f98132b2`) | On the same Chrome tab, with no reload between the observations, processed events increased 90 → 180 → 300; away goals changed 0 → 1 → 2. The seed-7 prefixes were extended using paced producers, not fabricated API records. REST at 300 matched the displayed minute 26, score 0–2, eight shots and seven fouls. |
| Refresh verifier and final archive | The first 90 s refresh probe expired before publication increased under cold/replay load; `data/petri_refresh.log` records that failure. Warm retry passed: Infinity 180 → 181 with subsequent REST 181 (`petri_refresh_retry.log`, exit 0). At the final settled 300, `football.verify_simulation` passed exact REST/Mongo/Parquet payloads and counters (`data/acceptance/petri-f98132b2.json`, exit 0). Final version-4 dashboard live verification also exited 0 (`petri_final_grafana.log`). |

Docker reports 2.813 GiB available to containers, below the README's planning estimate. One cold micro-batch reported 89.826 s against a 5 s trigger; another took 10.438 s. Five-second polling is not a proven five-second processing SLA. The 605.26 s automated rehearsal includes restarts and two Spark archive recounts; it is not a measured 7.5-minute human presentation. Show completed recovery evidence if the live slot is too short. Stop the worker for isolated batch tests and allow warmup before a presentation.

The host initially blocked direct script execution; the README's process-only `powershell.exe -NoProfile -ExecutionPolicy Bypass -File ...` launcher was used. Capturing that child process with Windows PowerShell `*>` also wrapped normal Docker stderr progress as `NativeCommandError`, giving the outer capture a nonzero result despite reaching the final pass report. The functional pass above is based on the completed assertions and both JSON reports; the captured shell status is not presented as a clean zero-exit run.

## Concrete UX/integration findings

| Severity / state | Reproduction and observation | Resolution or handoff |
| --- | --- | --- |
| High / fixed | Selected-team and synthetic queries wrapped row sequences in `[$[...]]`. A real team with valid season totals produced zero Infinity rows; removing the wrapper alone made missing selections return a query error. | Normalized rows with `$append(..., [])` in the deterministic generator, regenerated both dashboards, added a static regression guard, and passed actual valid/missing/many-row queries plus the full live verifier. No API/event schema changed. |
| Medium / fixed units | Global `short` units abbreviated 9,687 events to about 10K and 1,043 goals to 1K; participant IDs 1049 and 1041 both appeared as 1K. | Default units changed to `none`, preserving explicit percentage overrides. Regenerated version-4 dashboards, added a static guard and reran live verification. |
| Medium / fixed in later follow-up | At a 1536×816 browser viewport, the original combined historical KPI panel used very small text. | Split into four exact-value cards with explicit 42 px values. Actual browser verification is in Yasmine's later follow-up. |
| Low / fixed in later follow-up | Alphabetical fields, wide default columns and a short banner made names/W/D/L or coverage instructions difficult to read. | Declared table ordering, smaller minimum column widths and a taller, shorter-worded banner were inspected in the browser; the full form row and coverage text were visible at presentation width. |
| Workflow / documented | Loading a not-yet-published simulation ID can leave participant-name variables empty until a page reload after the first batch. Panel polling alone does not rediscover IDs. | Follow the visible reload instruction; verify selectors and names for the actual published ID. A new-machine/fully-empty-database GUI review remains separate. |

The native browser accessibility capture initially failed, but screenshot capture worked on retry. Chrome was inspected at 1536×816, the historical selector was switched to Atlético Madrid, and the synthetic monitor was opened for the actual rehearsal ID. The two visible count increases above establish browser updates for that run; no five-second processing SLA, measured timer accuracy or joint student UX approval is claimed.

## Remaining human and D4 checks

A second student must reproduce from a clean machine; the current tests isolate empty storage but do not reinstall Docker Desktop. Petri/Yasmine must review the remaining visual findings together. The lecturer must confirm six members against the brief's 3–5 guidance, and all members must demonstrate individual understanding and attendance. Final report/slides, full-season event coverage, distributed/load measurements and broader simulation realism remain open. No GitHub push or destructive reset was performed in this recorded Petri session.

Gabi's subsequent 2026-12-12 follow-up delivered the historical history/form/timeline panels and Mongo collection validators. The complete suite passed 83 tests, and an updated live smoke passed with a fresh simulation; see [Gabi's evidence](gabi.md). The later [player/UX follow-up](yasmine.md) also delivered player selection and closed the KPI/table/banner sizing findings. Joint student UX review and clean-machine reproduction remain open.
