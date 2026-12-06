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
