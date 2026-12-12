# Historical sources and quality evidence

## Full-season follow-up, 2026-12-12

The active snapshot now covers all 380 event/lineup pairs: 1,295,354 events, 20 teams, 546 player/team rows and 539 event-attributed players. All 380 official LaLiga results match both existing result sources. Typed Parquet, source-to-Mongo/REST recounts, all history/form checks, calibration and a fresh three-store/Grafana/schema smoke passed. See the [full-season report](FULL_SEASON.md) and [machine evidence](evidence/full-season.json).

## Official LaLiga cross-check

`python -m football.laliga` acquires the public [2015/16 results archive](https://www.laliga.com/laliga-easports/resultados/2015-16/jornada-38), one page per matchday, with at least 30 seconds between request starts. Transient gateway/server failures receive at most three attempts; access failures stop the run. Original HTML and a resumable SHA-256 manifest are preserved under ignored `data/raw/laliga/2015-16/`. `--offline` requires all 38 verified cached pages.

The verifier requires 380 unique completed home/away fixtures for the 20 season teams, stable official team IDs, valid scores, the requested season/matchday and Madrid-local kickoff dates. Explicit club-slug aliases connect LaLiga identities with the existing result names; provider IDs are never interchanged. It compares all date/home/away/score rows in both directions against the selected CSV and StatsBomb fixture metadata, writing `data/laliga_verification.json` and failing on disagreements. It does not publish Mongo views or replace selection, calibration or Parquet.

This source supplies an independent official check of fixture results. The historical match-detail links sampled during this run redirected to renamed competition URLs returning 404. No LaLiga event feed or lineup export was acquired. Detailed pass/shot/foul events and lineups remain original pinned StatsBomb data, with their own manifest and attribution; official scores are never expanded into invented events.

## Larger-sample follow-up, 2026-12-12

The earlier larger-sample snapshot expanded to 20 event/lineup pairs, 67,707 events, 19 event-covered teams and 324 player/team rows. Its 43-entry manifest and original sources passed quality checks with zero errors; all 20 teams and all player rows matched Mongo and REST independently. The direct publisher CSV was retrieved: all 380 parsed result rows agree with the mirror although their byte hashes differ. At that point warnings were 20/380 coverage, 266 unattributed events and no optional authenticated API. [Measured runs and reproduction](LARGER_SAMPLE.md) · [machine evidence](evidence/larger-sample.json).

The table and observations below retain the original three-match review; they are not current coverage claims. The private bundled quick-start cache remains three matches.

Verified 2026-12-12 from the private local cache on baseline `6463602`. Counts below are observations of that snapshot, not estimates of full event coverage.

| Source | Preserved form and scope | Provenance |
| --- | --- | --- |
| StatsBomb Open Data | Original JSON: competition metadata, 380 La Liga 2015/16 fixtures, three complete event/lineup pairs | `hudl/open-data`, pinned revision `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`; per-file SHA-256 in `fixtures/checksums.json` and `data/manifest.json` |
| Football-Data season results | Original CP1252 CSV, 380 rows, 64 columns; match results and other match-level fields | Pinned mirror `rsibi/epl-prediction-2017`, revision `21a473fbe8c70b82c19e7ea287a5a9eb2387c56c`, `Data/Spain/SP1_15.csv`; SHA-256 `67723ba734cb77f5ade1c169e80ab1bface9a7e0e1765b621bbd95a15de6bc3a` |
| football-data.org | Optional authenticated historical response; none present in this selection | Access depends on token and historical entitlement. Its absence is reported; no credentials are needed for D3 |

The original publisher URL is `https://www.football-data.co.uk/mmz4281/1516/SP1.csv`. The verified local CSV is the preserved mirror, not a newly verified publisher response. Ingestion retains the selected path and acquisition method. Current publisher-byte equivalence remains unverified. CSV fields do not substitute for player/event data.

## Reproduce the review

```powershell
docker compose build jobs
docker compose run --rm jobs python -m football.ingest --offline --limit 3
docker compose run --rm jobs python -m football.quality
# After a historical batch has been published:
docker compose up -d --wait mongo
docker compose run --rm jobs python -m football.quality --compare-mongo
```

The CLI performs no HTTP requests and never edits raw files. It writes `data/quality_report.json` and `data/quality_report.md`, separate from the batch's existing `validation.json` contract. Exit 0 means no errors; warnings remain visible. Exit 1 means invalid input or a requested Mongo comparison failed. The JSON includes aggregated diagnostic counts with bounded examples, missing fields, CSV columns/null counts, representative field types, source checksums, unresolved joins and completed-pass source examples. Reports and raw datasets remain ignored by Git.

## Observed quality

- 380 valid fixtures, 20 distinct teams; 380/380 exact CSV joins and no duplicate CSV fixture keys. Both full-time columns agree for Real Madrid 5–1 Sporting Gijón, match `3825739`.
- Selected matches: `3825739`, `3825848`, `3825895`. Three cached event files and three cached lineup files; 9,687 valid events, 76 shots, 2,984 pass attempts and 2,265 completions. All nine manifest byte lengths/checksums match preserved files and available pins.
- All event team IDs belong to the relevant fixture. Forty records have no player attribution; these are reported as missing attribution, not assigned to a fabricated player. Missing player names are counted separately.
- Pass completion is counted independently from original event objects: missing/null `pass.outcome` means completed; a missing `pass` object is an error. Up to five original event IDs are retained in the report for inspection.
- Official fixture goals, including own goals, are authoritative for standings. Shot goals are reconciled separately; differences create review warnings. This selected sample has no own-goal records and no goal discrepancies.
- A read-only Mongo comparison matched all 20 teams' season/event metrics and the overview to the independent Python recount. Real Madrid's reference is 38 played, 28 wins, six draws, four losses, 90 points, 110 goals for and 34 against.

Four warnings remain: mirror provenance, three-of-380 event coverage, 40 unattributed events, and the absent authenticated historical API response. Optional bookmaker columns can contain nulls; required score/date/team fields cannot.

## Rules and limits

The review rejects malformed JSON/CSV, missing required nested fields, duplicate match/event IDs, invalid participants, invalid competition/season/date, negative scores/minutes, malformed lineup IDs, invalid pass/shot outcomes, mismatched checksums and unresolved or ambiguous cross-source joins. Unusually high scores produce a plausibility warning rather than silently changing the source. It checks completions do not exceed attempts. No fuzzy joins or synthetic replacement history are used.

The CLI is bounded to this local season and holds event IDs in driver memory. Full-season event download/throughput and larger-source schema variation remain D4 measurements. A valid local snapshot does not establish current online availability or a commercial API entitlement. Mongo comparison is optional and fails visibly if there is no compatible published dataset.

## Attribution and usage

Credit StatsBomb and include the existing [credit mark](statsbomb-credit.png) with shared analysis. The bundled [StatsBomb user agreement](../fixtures/StatsBomb-LICENSE.pdf), especially sections 1.2 and 1.4, describes use/distribution restrictions and publication attribution. The repository excludes private raw cache files from Git and published image layers. Refer to the provider terms before redistribution. Credit Football-Data.co.uk for complementary match results and retain mirror provenance.

[StatsBomb source](https://github.com/hudl/open-data) · [Football-Data archive](https://www.football-data.co.uk/spainm.php) · [Private fixture provenance](../fixtures/README.md)
