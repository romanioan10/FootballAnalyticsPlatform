# Full-season ingestion and official results verification — 2026-12-12

Run `season-6814275a` completed on baseline `bebdfea`. The active local snapshot now contains **all 380 event/lineup pairs**, **1,295,354 events**, **20 covered teams**, and **546 player/team rows representing 539 event-attributed players**. All teams have 38 event-covered fixtures. Season history contains 760 participant perspectives.

## Sources and preservation

All 38 matchdays were acquired from the [official LaLiga 2015/16 archive](https://www.laliga.com/laliga-easports/resultados/2015-16/jornada-38). Original HTML totals 15,698,413 bytes. The new `football.laliga` CLI preserves per-page URLs, acquisition times, byte lengths and SHA-256 hashes, validates season/matchday/team identity and scores, and converts kickoff dates to Europe/Madrid. All **380 official date/home/away/score rows match both StatsBomb fixture metadata and the active Football-Data.co.uk CSV**, in both directions. Season goals total 1,043.

Requests started at least 30 seconds apart, following the site's crawl delay. Gateway timeouts occurred and succeeded within the bounded retries. The public match-detail links sampled for Valencia–Real Sociedad and Granada–Barcelona on matchday 38 redirected from historical Santander slugs to renamed competition slugs returning HTTP 404. No official pass-level feed or lineups were acquired. Following the user's source choice, detailed events and lineups remain original **StatsBomb Open Data**, pinned to revision `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`. LaLiga is the independent official result cross-check; the serving API retains its existing StatsBomb/CSV source labels.

The detailed-source manifest contains 763 entries and 1,129,546,595 bytes: two metadata files, 380 event/lineup pairs and one CSV. Acquisition added 720 files. Every one of the previous snapshot's 43 source entries retains its original hash. Subsequent offline ingestion reused all 763 entries with the identical path/hash set. The built application image also passed the complete official-page verification offline.

The previous selection, manifests/cache index, calibration, reports and curated Parquet were copied to ignored `data/experiments/season-6814275a/baseline/`. Prior Mongo generations, synthetic records and stream checkpoints were retained. Raw sources and experiment artifacts remain excluded from Git and image layers. The committed [machine evidence](evidence/full-season.json) contains derived results and provenance, not raw events.

## Measured processing

One fresh-container Spark 3.5.7 `local[2]` run used a 768 MiB driver and the same 3,020,152,832-byte Docker VM. The idle stream was paused during measurement and resumed in a `finally` block. Wall time was **266.895 s**, including the independent source audit and Spark startup; the batch phase was **176.188 s**. Container cgroup peak was **1,021,554,688 bytes / 974.23 MiB**, with zero OOM/kill events. Peak includes Python, JVM and charged page cache, not RSS alone; the container cgroup limit was `max` within the Docker VM.

| Parquet table | Rows | Output partitions/files | Bytes | Largest file, bytes |
| --- | ---: | ---: | ---: | ---: |
| Matches | 380 | 1 / 1 | 8,263 | 8,263 |
| Events | 1,295,354 | 21 / 21 | 50,698,159 | 2,735,271 |

Both tables passed typed read-back and row-count checks. The existing 100,000-row file cap and input parallelism handled the full event table without code changes. This is one measurement, not a distributed benchmark, repeated scaling study or service-level guarantee.

Active generation: `1e362c6097d6a05c0eab4ed14e29d01f09f5a155798d522360cef5390666466a`.

## Independent checks

- Source quality: zero errors, three warnings. Counts are 365,288 pass attempts, 276,763 completions, 9,168 shots and 12,136 fouls. The previous partial-event-coverage warning is gone.
- All 20 team views, the overview and all 546 player/team rows matched original-source recounts in Mongo and REST. Verification used team-scoped API lists to avoid the global 500-row cap and confirmed a stable generation.
- Official-result recounts matched every one of the 760 history rows in both Mongo and REST. Another 60 cutoff-history queries and 180 form queries covered all teams, preseason empty results, the inclusive 2016-01-17 cutoff, and windows 1/5/10.
- Own goals explain all 29 shot-goal/fixture discrepancies. There are 1,014 shot goals and 29 actual own goals. The 58 own-goal records are paired `Own Goal For`/`Own Goal Against` records, not 58 goals. For every fixture and side, shot goals plus beneficiary own goals equal its official score.
- Remaining source warnings: 4,853 events without player attribution (retained in team totals), the explained own-goal distinction, and no optional authenticated football-data.org response. No missing players or goals were invented.
- Calibration probabilities and all 20 eligible team profiles matched independent raw-event recounts. Pooled completion is `0.757656972033026`; shot-goal probability is `0.1106020942408377`. The fresh seed-7, 60-event simulation `season380-e4db4b85` used team profiles for all events, and every selected player belonged to the acting team's available roster.
- Actual simulation API payloads matched the prepared wire SHA-256 `9a4341f361f56009aad3497793389d55bf6683ad8097f4079f80b4853e748a3b`. Exact three-store verification passed at **60 REST / 60 Mongo / 60 Parquet** events. Its result was 0–0, one shot, 59 passes, 35 completions and no fouls.
- All 23 live Grafana data targets/five query variables, history/player filters and controlled empty/stale/unnamed/zero-attempt cases passed. All eight installed Mongo validators passed with zero invalid documents. API, Grafana, Kafka and Mongo were healthy; the stream remained running.
- **82 application/source tests passed**, including 28 official-source cases; one existing Starlette/AnyIO deprecation warning. The application image built and its official-source CLI passed offline. The earlier complete recovery/integration suite was not repeated; the actual full batch and fresh stream above were executed.

Calibration remains mutable across simulations. Preserve the matching calibration/rosters for replay; do not replay older IDs using the new full-season calibration. The archived calibration SHA-256 for this run is `01841ba50077f9b4f9cb963aa1c7c6b48d14d7de897734068cbb9be11c10e8cd`. Fresh-machine and student review remain pending.

## Reproduce

From a checkout with Docker running and internet access:

```powershell
docker compose build jobs batch
docker compose run --rm jobs python -m football.ingest --full
docker compose run --rm jobs python -m football.laliga
# Use a fresh benchmark label. Pause an idle stream worker during measurement if needed,
# and resume it in a finally block.
docker compose run --rm batch python -m football.benchmark --label my-full-season-run
docker compose up -d --wait api grafana stream
docker compose run --rm jobs python -m football.verify_historical
```

After acquisition, both ingestors support `--offline`; the normal quick-start/demo still defaults to three matches. Official acquisition needs 38 paced requests and may take longer when gateways time out. This experiment ran the batch with current `football/` mounted read-only over the pinned Spark image, then built the updated application image; no Spark runtime/dependencies changed.

Private evidence: `data/full-season-*.log`, `data/laliga_verification.json`, `data/historical_verification.json`, `data/benchmarks/season-6814275a-380.json`, `data/experiments/season-6814275a/`, and `data/acceptance/season380-e4db4b85.json`. Local code/docs were left on `feature/laliga-official-source`; nothing was pushed. See [provider attribution and usage](DATA_SOURCES.md#attribution-and-usage).
