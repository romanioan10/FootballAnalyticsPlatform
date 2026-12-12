# Gabi — Batch metrics, Parquet design and historical API

Historical batch validates the sample team's Spark totals against the independent source audit. The season Parquet directory contains typed match and event tables. Demo-size tables use one writer per table. Larger writes retain their input parallelism and limit each file to 100,000 rows. The batch reads both tables back before replacing the previous pair. The historical API includes goal difference and supports player ranking by completed passes.

## Evidence from the Windows checkout

The branch starts at main commit `9fdca96`. The pinned inputs include 380 fixtures and detail for matches `3825739`, `3825848` and `3825895`. Offline ingestion and source audit completed in 1.24 seconds on the local Windows interpreter. The audit counted 9,687 events, 76 shots, 2,984 pass attempts and 2,265 completions. All 380 fixture results matched the complementary CSV. Match `3825739` was Real Madrid 5–1 Sporting Gijón in both sources. Real Madrid (`220`) had 38 matches, 28 wins, 6 draws, 4 losses and 90 points.

`python -m unittest discover -s tests -p test_baseline.py -v` passed all nine tests with the fixture cache and a workspace temporary directory. Python compilation and `docker compose --profile jobs config --quiet` passed. The initial Docker attempt was blocked by named-pipe permissions; the Docker verification below subsequently completed with elevated Docker access.

## Docker verification completed 2026-12-07

Verified on `feature/d3-gabi` from `4bf15d3` using Docker Desktop 4.55.0 / Engine 29.1.3, Python 3.11.13, Spark 3.5.7, Java 17 and MongoDB 7.0.16. Both images built successfully and Compose configuration validation passed. The container baseline/API suite passed all 12 tests in 8.04 seconds, with one Starlette/AnyIO deprecation warning. Offline ingestion selected the pinned matches `3825739`, `3825848` and `3825895`. The Spark metrics/Parquet rerun test passed in 48.24 seconds.

Both full batch runs passed the independent source-count checks and typed Parquet read-back. Batch processing took 60.300 and 50.350 seconds respectively (excluding container startup).

| Parquet table | Rows on each run | Spark partitions | Files | Bytes on each run |
| --- | ---: | ---: | ---: | ---: |
| matches | 380 | 1 | 1 | 8,263 |
| events | 9,687 | 1 | 1 | 382,225 |

Both runs published generation `edb994404892bf71e0d4534c1c94c4f87717ccb85a5afd5320b19e5d61afa89a`. The active MongoDB generation retained exactly 20 team views and 84 player views after the rerun.

The live API readiness check passed. Historical overview returned 380 fixtures, three selected matches, 9,687 events, 76 shots, 2,984 pass attempts and 2,265 completions. Real Madrid returned 38 matches, 28 wins, six draws, four losses, 90 points, 110 goals for, 34 against and goal difference 76; its one observed event match supplied 17 shots, 786 pass attempts and 701 completions. All 14 teams with zero event matches returned null shots, pass attempts, completed passes and pass completion percentage. Team ordering matched points descending / team ID ascending. Completed-pass player ranking matched MongoDB for all 84 players, and filtering to team 220 returned its 14 players.

Local evidence is retained under ignored `data/`: `docker_batch_first.log`, `docker_batch_second.log`, `docker_batch_first.json`, `docker_batch_second.json`, `docker_api_verification.json`, and the assertion helper `verify_historical.py`. The generated `batch_report.json` describes the second run. MongoDB and the API were left running for inspection at `http://localhost:8000`. Nothing was pushed.

## Rehearse on Docker Desktop

From the repository root with the pinned fixture cache available, run the following in PowerShell.

```powershell
docker compose build jobs batch
docker compose run --rm jobs python -m pytest -q tests/test_baseline.py tests/test_api.py
docker compose run --rm jobs python -m football.ingest --offline --limit 3
docker compose run --rm batch python -m pytest -q tests/test_batch.py
docker compose run --rm batch
if ($LASTEXITCODE -ne 0) { throw 'First batch failed' }
$firstBatch = Get-Content -Raw data/batch_report.json | ConvertFrom-Json
$countViews = 'const generation = db.historical_overview.findOne({_id:"11/27"}).generation; printjson({teams:db.historical_teams.countDocuments({generation}),players:db.historical_players.countDocuments({generation})})'
$firstViews = docker compose exec -T mongo mongosh football --quiet --eval $countViews
docker compose run --rm batch
if ($LASTEXITCODE -ne 0) { throw 'Second batch failed' }
$secondBatch = Get-Content -Raw data/batch_report.json | ConvertFrom-Json
$secondViews = docker compose exec -T mongo mongosh football --quiet --eval $countViews
if ($firstBatch.generation -ne $secondBatch.generation) { throw 'Batch generation changed' }
if (($firstViews -join "") -ne ($secondViews -join "")) { throw 'Historical view counts changed' }
$secondBatch.parquet | ConvertTo-Json -Depth 6
docker compose up -d --wait api
Invoke-RestMethod http://localhost:8000/api/historical/teams/220
Invoke-RestMethod http://localhost:8000/api/historical/teams |
    Where-Object { $_.event_matches -eq 0 } |
    Select-Object team_id, event_matches, shots, pass_attempts, completed_passes
```

Expect 380 match rows, 9,687 event rows and one Parquet file per table on both runs. MongoDB should contain 20 team views in the active generation and both view counts should stay stable. In the API, expect the audited Real Madrid results and null event counts for teams with zero event matches. The batch report captures the schemas, Spark partition counts, file sizes and processing time. Use the configured API port if it differs from 8000.

Only the selected three event and lineup pairs were audited. Full-season processing remains unmeasured. The independent audit holds event IDs in driver memory and the batch collects ranked view rows before writing MongoDB. Larger runs should measure those limits and Parquet file sizes before changing partition targets. Standings currently order by points and use team ID to display ties consistently. Competition-specific tiebreakers remain follow-up work.

## Team history and recent form (2026-12-08)

Branch `feature/gabi-team-history` extends the merged baseline `2267e9b`. Spark now derives both participant perspectives for every fixture and uses ordered windows for cumulative points/goals. The batch validates the final history row for every team against its season summary before writing Mongo. The `metrics-v3-team-history` generation includes the new uniquely indexed `historical_team_matches` collection, and the overview is published after all three historical views are prepared.

New endpoints:

```text
GET /api/historical/teams/220/matches
GET /api/historical/teams/220/form?window=5
GET /api/historical/teams/220/form?window=5&as_of=2016-01-17
```

The inclusive date cutoff applies to both routes. History and selected form matches display oldest to newest, with match ID breaking same-day ties. A five-match window can contain fewer matches near the start of the season. Known teams before their first match return empty history and zero form totals. Before upgrading the batch generation, the new routes return 503 with rerun guidance. Existing API routes and event contracts remain compatible.

### Reproducible checks

```powershell
docker compose build api batch
docker compose run --rm jobs python -m football.fixture_cache
docker compose run --rm batch python -m pytest -q -rs tests/test_batch.py tests/test_stream.py tests/test_historical.py
```

`tests/test_historical.py` runs two real offline batches with a temporary data lake and a randomly named disposable Mongo database. It checks all 760 team/fixture perspectives, all 20 teams' chronological/cumulative values against an independent Python recount, stable generations/counts, both typed Parquet tables, Real Madrid's 38 matches and final 90/110/34 totals, date cutoffs and form windows, null event metrics and completed-pass rankings. Cleanup drops only its own test database. It fails if Mongo is unavailable.

`tests/test_batch.py` covers failed second-table validation, recovery after the previous directory was renamed, failed promotion with rollback, and a successful subsequent replacement. A larger generated input verifies retained writer parallelism and the 100,000-row file cap; it is a storage test, not official historical data. Setup now runs application tests separately and runs Spark/Mongo tests after checking Mongo connectivity.

### Executed verification

On 2026-12-08, `powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./scripts/setup.ps1` completed successfully: Compose validation, app/Spark/Grafana builds, verification of all nine cached source files, 24 application tests (5.02 s) and 10 Spark/Mongo tests (157.46 s), with no skips. The two test stages each reported the same Starlette/AnyIO deprecation warning. The process-scoped launcher was needed because direct script execution is disabled on this Windows machine; no machine-wide policy was changed. Python and PowerShell parsing and `git diff --check` also passed.

The subsequent offline demo batch published 760 team/fixture rows in 47.977 seconds, retaining the existing 380-match and 9,687-event Parquet tables with one file each (8,263 and 382,225 bytes). Its generation is `7d13e6b936c8d43de6ae6d8776e5b2d26c207c7083aac1a376dcdf7e47797e9d`. The refreshed HTTP API returned 38 Real Madrid matches, final cumulative points/goals 90/110/34, last-five form `WWWWW` (15 points, 12 goals for, four against), and 20 matches through the inclusive 2016-01-17 cutoff. Before publishing the new generation, the new endpoints correctly returned 503 against the old generation. API and Mongo remain healthy for inspection. Local live evidence is in ignored `data/team_history_batch.log`, `data/batch_report.json` and `data/team_history_live.json`.

### Grafana handoff for Yasmine

Use the existing `/api/historical/teams` response for the team selector. Substitute its `team_id` in the routes above.

| Panel | Endpoint and fields |
| --- | --- |
| Fixture table | `/teams/{team_id}/matches`: `date`, `opponent`, `venue`, `goals_for`, `goals_against`, `result`, `points` |
| Cumulative points | Same history rows: `date`, `cumulative_points` |
| Cumulative goals | Same history rows: `date`, `cumulative_goals_for`, `cumulative_goals_against` |
| Recent form | `/teams/{team_id}/form?window=5`: `form`, `matches_played`, `points`, W/D/L totals; `matches` contains the selected fixtures |

Endpoint paths in this table are relative to `/api/historical`. The history route returns an array; form returns an object. Both cover official fixture results across the season, independently of detailed-event coverage. The historical dashboard remains Yasmine's integration work.

## Grafana history and form follow-up — 2026-12-12

Added provisioned recent-form, chronological match-history and cumulative season points/goals panels. Team selection, an inclusive ISO cutoff date and 1/3/5/10-match windows use the existing API. Full-season and event-sample panels retain their original scope. The chart uses the actual 2015/16 season range and UTC fixture timestamps, never the current clock. Tables now explicitly preserve declared column order.

PowerShell verifier unit checks (including correct/wrong UTC timestamps) and static checks passed. Live Infinity verification exited 0 for all 19 data-panel targets and four query variables; the two new controls are textbox/custom variables. The verifier also compared another team, inclusive 2016-01-17 cutoff, windows 1/10 and a pre-season empty state. Evidence: ignored `data/history_form_grafana.log`.

Chrome at 1536×816 displayed Real Madrid through 2016-01-17 with five-match form `WWDWW`, 13 points and 25/6 goals, a populated stepped cumulative chart, and an ordered fixture table. API returned the same form. This is agent-executed UI evidence, not joint student sign-off. Historical KPI font sizing, independent player selection and fresh-machine reproduction remain open.

## MongoDB validator follow-up — 2026-12-12

Added `football.mongo_schema`: eight strict/error validators for the four historical and four streaming collections. The batch initializes its rules before preparing output; stream startup initializes its rules before indexes. The CLI defaults to read-only audit and requires `--apply` for installation. It refuses invalid existing records before changing any validators, preserves different custom rules, and never rewrites data. Application identity/replay/timestamp checks remain in place; see CONTRACTS.md for limits.

The first 24 isolated real-Mongo tests passed. Live preflight found zero invalid records across 1,546 documents (40 historical teams, 168 players, 760 team matches, one overview, three fixture headers, 571 events and three summaries; quarantine empty). Older valid generations remain intact. Installation and a separate read-only audit from the rebuilt app image both passed for all eight collections with unchanged record counts. Local evidence: `data/mongo_schema_preflight.json`, `mongo_schema_applied.json` and `mongo_schema_image_audit.json`.

The complete suite passed: **83 tests**, no skips, one existing Starlette/AnyIO deprecation warning, in 517.16 s. This includes all 28 real-Mongo schema cases and the ten existing Spark batch/history/stream integration cases. It ran in the pinned Spark runtime with the current source/tests mounted read-only and `pytest -q tests -p no:cacheprovider`; source files remained unchanged during the run. Both updated images then built successfully. The initial unscoped pytest attempt collected archived test copies inside ignored data and failed on duplicate module names; the corrected directory-scoped run passed, and setup now scopes discovery to tests too. Logs: `data/validators_full_tests_retry.log` and `mongo_validators_build.log`.

After rebuilding, `docker compose up -d --wait api grafana stream` recreated the API/worker and retained all volumes/checkpoints. The actual seeded Kafka simulation `schema-a922139f` published 20 events. The updated smoke (Count 20, request timeout 30 s) exited 0: all 19 data-panel targets/four query variables and history cutoff/window/empty-state checks passed; exact REST/Mongo/Parquet comparison passed at 20/20/20; and all eight installed validators passed a final read-only audit. The stream logged 20 events; this sample had 20 passes, 19 completions and no shots/goals/fouls. No raw files or existing records were reset. Evidence: `data/mongo_validators_smoke.log`, `data/acceptance/schema-a922139f.json` and `validators_startup.log`. The stack remains running.

The subsequent player/UX follow-up closes the player-selection and KPI/table/banner sizing items listed above. Its 23-target/five-query-variable live verification and actual name/ID search, player switch and empty-team browser observations are recorded in team/yasmine.md. The earlier 83-test result remains backend evidence; that suite was not repeated for dashboard-only changes.

## Larger-sample follow-up — 2026-12-12

Completed sequential 3/10/20 real historical ingestion/batch measurements and independent source-to-Mongo/REST verification. The active twenty-match snapshot contains 67,707 events, 19 event-covered teams and 324 player/team rows; fixture/history coverage remains all 380 matches and 760 team perspectives. The direct publisher CSV matched all 380 parsed mirror result rows, with different byte hashes. All nine original raw entries were preserved.

The new benchmark CLI records wall time, batch phase, typed/read-back Parquet evidence and fresh-container cgroup peaks (including the child JVM); stale/missing evidence and failed jobs are rejected. The independent historical verifier recounts every attributed player, checks all teams/overview and team-scoped API lists, and verifies a settled snapshot. Fifty-four application/source tests passed, including nine new cases; one existing Starlette/AnyIO warning.

The twenty-match job took 102.545 s wall / 75.529 s batch phase and peaked at 845.06 MiB including charged cache. All 23 live Grafana data targets/five query variables passed after publication. Independently recounted calibration yielded five eligible profiles; the fresh 60-event Kafka/Spark simulation sample20-5e41fe33 exercised team and pooled branches, matched the prepared wire hash, passed exact REST/Mongo/Parquet comparisons and audited all eight validators. The stack was resumed and remains running. Full timings, exact IDs, hashes, limitations and commands: [larger-sample report](../LARGER_SAMPLE.md) and [machine evidence](../evidence/larger-sample.json).

## Full-season follow-up — 2026-12-12

Completed run `season-6814275a` on baseline `bebdfea`. All 380 official LaLiga results match the fixture metadata and CSV. With the user-approved hybrid source approach, all 380 pinned StatsBomb event/lineup pairs were acquired and processed: 1,295,354 events, 20 covered teams, 546 player/team rows and 539 distinct event-attributed players. All prior 43 source entries retain their hashes; full offline reuse and the built official-source CLI passed.

The fresh Spark container took 266.895 s wall / 176.188 s batch and peaked at 974.23 MiB cgroup memory, with zero OOM events. Typed read-back passed for 380 match rows and 1,295,354 event rows in 21 event files. All team/player metrics matched raw-source Mongo/REST recounts. All 760 history rows, 60 cutoff-history queries and 180 form queries matched official results. The 58 own-goal records represent 29 paired goals, explaining all fixture/shot-goal differences.

All 20 calibration profiles passed independent recounts. The fresh 60-event simulation `season380-e4db4b85` matched its prepared wire hash and passed exact REST/Mongo/Parquet comparisons at 60/60/60, all 23 live Grafana targets/five query variables, and all eight Mongo validators. Eighty-two app/source tests passed with one existing warning; the previous recovery suite was not repeated. The stream was resumed and the stack remains available. Full source limitations, hashes, reproduction and remaining human checks: [full-season report](../FULL_SEASON.md), [machine evidence](../evidence/full-season.json). Nothing was pushed.
