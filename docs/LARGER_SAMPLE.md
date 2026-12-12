# Larger historical sample — 2026-12-12

This measured 3/10/20 snapshot was subsequently superseded by the [full-season run](FULL_SEASON.md). The observations below retain the original experiment and its limits.

Run `sample-6b9fa721` completed on baseline `eace077`. The active local snapshot now uses **20 detailed fixtures, 67,707 events, 19 observed teams and 324 distinct player/team rows**. Complete season results remain 380 fixtures, 20 teams, 760 team/fixture perspectives and 1,043 goals. Barcelona has no detailed events in this sample. Selection is the first N available IDs in the pinned metadata order: reproducible, but neither random nor balanced.

The original nine raw source entries still match their baseline hashes. Metadata, calibration and curated outputs were backed up under ignored `data/experiments/sample-6b9fa721/baseline`. Previous Mongo generations and all synthetic records were preserved. Raw datasets remain private/ignored; the committed [machine-readable evidence](evidence/larger-sample.json) contains measurements and derived counts, not raw events.

## Measured batch runs

Each job used a fresh container, Spark 3.5.7 `local[2]`, a 768 MiB driver and the same Docker VM (8 CPUs, 3,020,152,832 bytes / about 2.81 GiB memory). The stream was paused during these measurements and resumed afterward. App/API/Grafana/Mongo/Kafka remained available.

| Detailed fixtures | Events | Batch phase, s | Whole job, s | Container peak, MiB | Event Parquet bytes / files |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 9,687 | 77.206 | 111.443 | 904.64 | 382,225 / 1 |
| 10 | 33,145 | 68.995 | 98.859 | 890.19 | 1,291,630 / 1 |
| 20 | 67,707 | 75.529 | 102.545 | 845.06 | 2,654,869 / 1 |

Every run read back both Parquet tables with matching row counts and types. The fixture table stayed at 380 rows, one file and 8,263 bytes. All three job containers reported zero cgroup OOM/kill events. `memory.peak` includes the Python process, child JVM and charged page cache; it is not Python RSS or a hard container reservation (`memory.max` was `max`). Cache charging, JVM startup and single-run variation matter: lower later peaks/times do not demonstrate a memory improvement or a scaling law. Full-season and distributed performance remain unmeasured.

The benchmark CLI writes a fresh labelled report under `data/benchmarks`, refuses reused labels, and fails if the child fails, does not write fresh evidence, or its report disagrees with the selection. Whole-job time includes the child process/Spark startup; `batch_seconds` starts inside the batch pipeline.

## Acquisition and independent verification

Ten-match acquisition took 23.835 s; expanding from ten to twenty took 32.827 s. These include cached-file checks and requests, not twenty entirely fresh downloads. The twenty-match manifest contains 43 entries: two metadata files, twenty event/lineup pairs and one CSV.

The direct publisher CSV was reachable at `https://www.football-data.co.uk/mmz4281/1516/SP1.csv`. Its SHA-256 is `f8e59217c158bd1bac302bcfc8555b88661dfe065571809bf51c1df69753d977`. The preserved mirror remains `67723ba734cb77f5ade1c169e80ab1bface9a7e0e1765b621bbd95a15de6bc3a`. The bytes differ, but all 380 parsed date/home/away/full-time-score rows agree in both directions. No claim is made that every CSV column is byte-equivalent. The active source is the direct publisher; its manifest preserves acquisition and hashes.

| Check | Observed result |
| --- | --- |
| Source quality at 10 and 20 | Zero errors, three warnings at each size; all 380 CSV joins matched. Twenty has 67,707 valid events, 490 shots, 19,371 pass attempts and 14,723 completions. |
| Source → Mongo → REST | All 20 team views/overview metrics matched original-source recounts. All 209 player/team rows at ten and 324 at twenty matched Mongo and team-scoped API lists, including keys, counts and nullable names. API snapshots remained stable during verification. |
| Missing attribution | Twenty has 266 events without a player ID. They remain in team totals; no players are invented. No own-goal records or fixture/shot-goal discrepancies occurred in this selection. |
| Offline reuse | A subsequent `--offline --limit 20` reused all 43 raw-cache entries with the same path/hash set as acquisition. Source-to-Mongo quality verification passed again without republishing the batch. |
| Grafana | All 23 data-panel targets/five query variables and player/history/empty-state checks passed against updated REST data. After reloading Chrome, the actual cards displayed 20 fixtures and 67,707 events; Modrić displayed four shots, 214 attempts, 199 completions and 93.0%. |
| Calibration | Independently recounted raw-event probabilities matched pooled rates and all five eligible team profiles. Eligibility remains at least three observed matches plus positive shot/pass counts. Other teams retain the pooled sample fallback. |
| Real recalibrated stream | Fresh simulation `sample20-5e41fe33`, seed 7, 60 events: 31 used team profiles, 29 used pooled fallback. Generated player IDs belonged to their acting team's available lineup roster. Actual REST wire-prefix hash matched the prepared prefix; smoke compared exact REST/Mongo/Parquet rows at 60/60/60 and audited all eight validators. Exit 0. |
| Tests | 54 application/source tests passed, including nine new benchmark/verifier cases; one existing Starlette/AnyIO warning. Script parsing passed. Existing Spark code was unchanged; actual 3/10/20 batches and the recalibrated stream were exercised rather than claiming a new full recovery-suite run. |

Remaining warnings are sample coverage (20/380 fixtures), missing attribution and no authenticated optional historical API. Team/player comparisons still have unequal exposure. Five profiles do not establish opponent-conditioned realism or full-season calibration. The active generation is `63b0a43ce8d205672180e59f30d690e143147f6adc86da8ec1a0efc64b44059d`.

## Repeat the workflow

Use the existing pinned images with the checkout's helper modules mounted read-only, or rebuild the images first. Run from the repository root in PowerShell; choose unused labels and simulation IDs. Complete one stage before starting another so source selection and reports do not change during a batch. Preserve baseline metadata/calibration as above before changing an existing snapshot.

```powershell
docker compose stop stream
docker compose run --rm jobs python -m football.ingest --limit 10
docker compose run --rm jobs python -m football.quality
docker compose run --rm -v ./football:/app/football:ro batch python -m football.benchmark --label fresh-sample-10
docker compose run --rm -v ./football:/app/football:ro jobs python -m football.verify_historical
# Repeat the four commands with limit 20 and a fresh benchmark label.
docker compose up -d --wait api grafana stream
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/verify_grafana.ps1 -SimulationId <existing-settled-id>
```

After the larger raw files and cache index exist locally, `--offline --limit 20` reuses verified cache bytes. A new checkout still has the three-match quick-start fixture set; it needs the online expansion first. To retain twenty historical fixtures when running the normal demo, use `scripts/demo.ps1 -Offline -HistoricalMatches 20` (the default remains 3).

Reload the historical dashboard after publishing a batch to display the new snapshot.

Use fresh simulation IDs after recalibration. Exact replay requires the original seed, generator and calibration; the preserved three-match calibration belongs to the earlier simulations. Expanding historical input does not make old prefixes reproducible with new probabilities. Local detailed logs, reports, source manifests, baseline backups and the calibration/wire hashes are under `data/experiments/sample-6b9fa721`.

Credit StatsBomb Open Data and Football-Data.co.uk; the existing [source/attribution guide](DATA_SOURCES.md) and [credit mark](statsbomb-credit.png) still apply. The selected StatsBomb revision remains `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`.
