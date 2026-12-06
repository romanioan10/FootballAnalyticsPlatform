# Football Analytics Platform — Deliverable 3
## Ghid practic de pregătire + 7 prompturi Codex

**Echipă:** Team 1 – Stucanii  
**Scop:** progres demonstrabil la Deliverable 3, nu finalizarea prematură a Deliverable 4.  
**Documente de referință:** `SemesterProject_2026(1).pdf`, `Team_1_Stucanii_Deliverable_1-1.docx`, `Team_1_Stucanii_Deliverable_2.pdf`, `Explicatie_Proiect_Big_Data(1).docx`, `Big Data Pipeline.pdf`.

## A. Concluzii și precauții

1. La **D3 (Weeks 11–12)** se cer componente implementate, funcționalități curente, analize preliminare și comparație cu planul. Demo-ul end-to-end complet, codul, raportul, slide-urile și documentația finală apar explicit la D4. Un flux end-to-end minim la D3 este totuși cel mai bun mod de a demonstra progresul.
2. **Arhitectura decisă nu se schimbă:** Python + StatsBomb Open Data + a doua sursă istorică + JSON/Parquet local data lake + Spark batch + Python generator + Kafka + Spark Structured Streaming + MongoDB + FastAPI + Grafana Infinity + Docker Compose.
3. Sezonul La Liga **2015/2016** este disponibil în StatsBomb Open Data (`competition_id=11`, `season_id=27`), ca sezon complet. Totuși, la import, numărul efectiv de meciuri și disponibilitatea fișierelor trebuie verificate efectiv, nu hardcodate. Anunțul sursei: https://blogarchive.statsbomb.com/news/the-2015-16-big-5-leagues-free-data-release-la-liga/; datele: https://github.com/hudl/open-data.
4. **A doua sursă:** încercăm `football-data.org` numai dacă există cheie/istoric disponibil; fallback practic documentat: CSV `2015/16 La Liga` de pe https://www.football-data.co.uk/spainm.php (link direct listat acolo: `https://www.football-data.co.uk/mmz4281/1516/SP1.csv`). Nu folosi datele CSV ca substitut pentru evenimente detaliate/jucători.
5. **Sursa streaming este sintetică**, nu replay de rezultate istorice și nu meciuri live reale. Scurtătura „JSON fixtures -> direct Mongo -> Grafana” NU îndeplinește obiectivul de a demonstra Kafka și Spark Structured Streaming; traseul real trebuie să treacă prin ambele componente.
6. **Separare strictă:** rezultatele oficiale ale sezonului nu includ evenimentele sau scorurile simulate; colecții, directoare și endpointuri separate.
7. **Calitatea datelor:** valori lipsă și duplicate, alinierea numelor echipelor între surse, validarea metricilor, reluare fără dublă numărare, output Parquet reexecutabil, proveniența dataseturilor.
8. **AI generativ:** brief-ul cere explicit declararea utilizării lui. `docs/AI_USAGE.md` trebuie să descrie utilizarea Codex, verificarea și contribuția studenților. Nu omiteți intenționat această secțiune.
9. **Echipă de 6 vs brief de 3–5:** confirmați cu profesoara că grupul de 6 este acceptat; nu are motiv să blocheze codul.
10. **Nu promiteți „distributed scaling demonstrat”:** pipeline-ul este local; explicați doar cum poate fi extins.

## B. Ce instalăm pe laptop

| Software | Obligatoriu pe gazdă? | De ce / alternativă |
|---|---|---|
| **Docker Desktop cu Docker Compose și backend Linux/WSL 2** | **Da**, dacă rulați local containerizat pe Windows | Kafka, Mongo, Spark, FastAPI, Grafana și generatorul rulează în containere. Dacă există deja din RetailFlow, nu reinstala. |
| **WSL 2 și virtualizare BIOS/UEFI** | **Da** pentru backendul Docker WSL 2 pe Windows | Cerință de infrastructură Docker; nu trebuie un mediu Ubuntu separat dacă rulezi comenzile din PowerShell. |
| **Git** | **Practic da** | Branchuri, merge, istoric, colaborare. |
| **VS Code sau IDE existent + Codex CLI/extensie** | **Practic da** | Lucrezi cu codul; Codex trebuie să aibă acces la folderul proiectului. |
| Python instalat pe Windows | **Nu** | Python și librăriile trăiesc în imaginile Docker. Opțional pentru teste rapide. |
| Java/JDK instalat pe Windows | **Nu** | Spark/Kafka au Java în containere. |
| Apache Spark / PySpark instalat local | **Nu** | Rulează în containere; versiune Spark și Kafka connector compatibile. |
| Kafka, ZooKeeper | **Nu** | Kafka în Docker, preferabil single-broker KRaft (fără ZooKeeper). |
| MongoDB Server / Compass | **Nu** | Mongo server în Docker; Compass doar dacă vreți interfață grafică de verificare. |
| Grafana / Infinity plugin | **Nu** | Grafana și pluginul în container, instalare/provisioning declarative. |
| FastAPI / Uvicorn / biblioteci Python | **Nu** | Dependințe prin Dockerfile/lock. |
| Postman / Bruno | **Opțional** | Puteți folosi `http://localhost:8000/docs` pentru testele REST. |

**Resurse orientative:** 16 GB RAM pe laptop este un minim de lucru confortabil doar cu un workload mic și alte aplicații închise; 24–32 GB este mai bine. Cu 8 GB, stack-ul complet Kafka + Spark + Mongo + Grafana poate deveni nepractic. Planificați 15–25 GB liberi pentru imagini/volume/date, apoi măsurați consumul real. Pentru WSL 2, limita RAM/CPU se poate regla prin `%USERPROFILE%\.wslconfig` doar dacă este necesar; nu copiați valori nepotrivite pentru hardware.

**Verificări PowerShell** (din folderul dorit):

```powershell
wsl --status
wsl --update
docker --version
docker compose version
docker info --format '{{.OSType}}'
git --version
code --version
docker run --rm hello-world
```

Așteptat: Docker daemon funcțional, `OSType=linux`; dacă o comandă lipsește, instalați acel instrument. Downloaduri: https://docs.docker.com/desktop/setup/install/windows-install/, https://git-scm.com/downloads, https://code.visualstudio.com/.

**Pregătirea folderului pentru Codex**:

```powershell
mkdir FootballAnalyticsPlatform
cd FootballAnalyticsPlatform
mkdir docs
mkdir docs\reference
```

Copiați cele **cinci documente originale** în `docs/reference/`. Nu este suficient ca ele să fie doar atașate în conversația ChatGPT; Codex trebuie să le poată citi din repository. Este recomandat să începeți pe SSD și să păstrați datele brute mari și secretele în `.gitignore`.

## C. Arhitectură de construit

```mermaid
flowchart LR
 SB[StatsBomb JSON 2015/16] --> ING[Python ingestion + validation]
 CSV[football-data.co.uk CSV / API optional] --> ING
 ING --> RAW[(Local Data Lake: raw JSON/CSV)]
 RAW --> BATCH[PySpark batch + quality]
 BATCH --> CUR[(Curated Parquet)]
 BATCH --> HIST[(MongoDB historical collections)]
 BATCH --> CAL[Historical calibration statistics]
 CAL --> GEN[Python synthetic generator]
 GEN --> KAFKA[Kafka synthetic-events]
 KAFKA --> STREAM[Spark Structured Streaming]
 STREAM --> SIM[(MongoDB simulation collections)]
 STREAM --> ARC[(Data Lake synthetic archive)]
 HIST --> API[FastAPI]
 SIM --> API
 API --> GRA[Grafana + Infinity]
```

**Primele obiective vizibile pentru profesor:** 
- O rulare batch pe date reale: import, Parquet, statistici în Mongo, endpoint FastAPI, grafic Grafana.
- O simulare nouă: producătorul emite evenimente în Kafka, Spark Structured Streaming le prelucrează, Mongo se actualizează, FastAPI le returnează și Grafana le reîmprospătează.
- O verificare clară: `event_id` duplicat nu dublează statistici; repornirea workerului nu distruge datele.
- Un tabel de progres: implementat / parțial / pentru D4, cu dovezi și limitări.

### Metrici agreate pentru prima iterație

**Istoric:** meciuri, victorii/egaluri/înfrângeri, goluri marcate/primite, puncte, șuturi, pase încercate/reușite, procent de pase reușite; top jucători după pase reușite/șuturi (doar pentru jucători cu date detaliate). O metrică se calculează o singură dată în batch și are definiție în `docs/METRICS.md`.

**Simulat:** `minute`, `event_count`, scor acasă/deplasare, pase reușite/total, șuturi, faulturi, posesie **numai dacă implementarea o justifică**. Model de evenimente inițial recomandat: `pass` (`outcome=completed|incomplete`), `shot` (`outcome=goal|saved|off_target|blocked`) și `foul`; scorul crește numai la `shot.outcome=goal`. Nu generați în plus un eveniment separat `goal` care ar dubla numărătoarea șuturilor.

## D. Reguli pentru colaborare

- Un **singur repository** creat de promptul general; ulterior fiecare coleg pornește din aceeași bază, pe un branch separat.
- `docs/CONTRACTS.md` și `docs/METRICS.md` sunt **contracte comune**. Schimbările incompatibile trebuie propuse, nu făcute unilateral.
- Nicio persoană nu își creează o a doua aplicație, un al doilea Docker Compose sau dashboarduri izolate de API.
- Folosiți un mod rapid (`--limit-matches 3` sau profil `demo`) pentru prezentare, iar `--full` pentru întreg sezonul.
- Nu publicați automat pe GitHub; după validare, decideți dacă repo-ul rămâne local/privat.
- Înregistrarea contribuțiilor AI este obligatorie; toți colegii trebuie să înțeleagă arhitectura și implementarea, nu doar să ruleze Codex.

---

# PROMPT 0 — CODEX / BAZA COMUNĂ A PROIECTULUI

```text
You are acting as the lead data engineer and full-stack implementation agent for a university Big Data project. Implement the working baseline of a SINGLE repository, starting from the files already present in the current folder. DO THE IMPLEMENTATION, not just a plan or generic explanation. Work iteratively, prioritizing a verified end-to-end vertical slice. Never claim something works unless you actually ran an appropriate test. Do not push to GitHub or deploy online.

PROJECT TITLE: Football Analytics Platform: Historical and Real-Time Match Analysis Using Big Data Technologies.
TEAM: Team 1 – Stucanii (six students). CURRENT MILESTONE: Deliverable 3 — Progress Demonstration, weeks 11–12 (NOT the final delivery).

FIRST: read all source files under docs/reference, especially:
- SemesterProject_2026(1).pdf (authoritative lecturer requirements)
- Team_1_Stucanii_Deliverable_1-1.docx (accepted proposal)
- Team_1_Stucanii_Deliverable_2.pdf (accepted refined architecture and implementation plan)
- Explicatie_Proiect_Big_Data(1).docx (pedagogical aid; subordinate to the two deliverables)
- Big Data Pipeline.pdf (lecturer's conceptual pipeline slides)
Use local PDF/DOCX extraction tools if available; explain explicitly if a reference cannot be read. Do not silently substitute assumed requirements.

IMPORTANT REQUIREMENTS AND NON-NEGOTIABLE DECISIONS:
1) Integrate heterogeneous sources, including historical data and REAL synthetic streaming through Kafka. Keep all synthetic results strictly separate from historical official results.
2) Historical scope: Spanish La Liga 2015/2016; StatsBomb Open Data, competition_id=11 and season_id=27. Source: https://github.com/hudl/open-data. Verify actual available coverage from the metadata, do not hardcode a count without checking. Original files include matches, detailed events and lineups. Preserve raw downloaded files, credit StatsBomb and respect dataset usage terms. Use retries/timeouts/rate limiting and an offline fixture fallback, but never mislabel fake data as official data.
3) Secondary real historical source: football-data.org API only when historical access and API key are available; otherwise use the historical La Liga 2015/16 CSV listed at https://www.football-data.co.uk/spainm.php (expected direct link: https://www.football-data.co.uk/mmz4281/1516/SP1.csv). Download and preserve the CSV. Use explicit team-name mappings/date/home-away checks to align match records. Do not assume football-data.org free access includes 2015/16. Document unmatched or ambiguous joins; do not silently fuzzy match. The CSV has match results / available match-level fields, not player-level event data.
4) Technology architecture fixed by Deliverable 2: Python ingestion and synthetic producer; local filesystem data lake with original JSON/CSV and cleaned, partitioned Parquet; PySpark batch processing; Apache Kafka for synthetic event ingestion; Spark Structured Streaming for real-time processing; MongoDB as speed/serving store (separate collections for historical and synthetic); FastAPI REST serving; Grafana with Infinity data-source plugin; Docker Compose with persistent volumes, local single-machine deployment.
5) Only one supported runtime stack. Prefer compatible, version-pinned container images and matching Spark-Kafka connector artifact/Scala binary version. Use Kafka KRaft single broker instead of requiring ZooKeeper if supported by chosen version. Reconcile Kafka internal Docker listener vs optional host listener; never advertise localhost to other containers. Spark streaming must genuinely read Kafka, parse events and calculate match metrics (not a Python consumer disguised as Spark). Do not install Spark/Kafka/Java/Mongo/Grafana natively on Windows.
6) Aim for a modest local-resource profile on Windows 11 / Docker Desktop WSL2. No Kubernetes, HDFS, cloud, Airflow, Terraform, custom React frontend, ML, or heavyweight observability for D3. No credentials in Git, no unbounded data downloads at startup, and no docker compose down -v in normal scripts.
7) Lecturer requires generative AI development usage to be explicitly documented. Create docs/AI_USAGE.md accurately. Avoid claims of distributed scaling/high availability demonstrated locally.

EXECUTION PLAN. Implement in the following priority order. Complete as many priorities as reliably possible, but do not sacrifice a runnable foundation to optional extras.

P0 — REPOSITORY, CONTRACTS AND INFRASTRUCTURE:
- Inspect the initial working directory and avoid overwriting pre-existing user work. Establish a clean Python monorepo with a simple dependency layout, .gitignore, .env.example, README.md, docs/, tests/, scripts/, data/ and docker/. Use sensible packages rather than monolithic scripts. Include a small .gitattributes if helpful. Do not include multi-GB datasets in Git.
- Create docker-compose.yml for MongoDB (persistent), one Kafka KRaft broker (persistent), a reusable Spark/PySpark image or job runner, FastAPI and Grafana (persistent). The synthetic producer can be an on-demand container. The stream processor is a separate long-running container. Add service health checks / robust startup retries; meaningful log labels; ports configurable by env (suggest host 8000 for API, 3000 Grafana, optional 29092 Kafka; Mongo need not be public). Document resource estimates and operating modes. Use verified image tags / compatibility, avoid unpinned latest when possible. Ensure Grafana Infinity plugin is provisioned in the image/container (current Docker option may be GF_PLUGINS_PREINSTALL / pinned version). Define data source and basic dashboard provisioning with API base URL on the internal Docker network, not localhost.
- Define versioned event schema / JSON examples in schemas/simulation_event.schema.json and docs/CONTRACTS.md; Mongo document schemas and indexes; docs/METRICS.md (exact metric definitions, units and missing values). Explicitly fix the synthetic stream types to pass, shot and foul, with outcome=goal on shot; goal counts exactly once as a shot outcome. Include simulation_id, event_id, sequence_no, competition, season, match_clock_minute, home/away participant IDs, team_id, optional player_id, outcome, event timestamp, and schema_version; validate all fields. For controlled replay, deterministic seed plus deterministic event IDs for a fixed simulation_id; a new simulation_id represents a new match.
- Provide reproducible PowerShell helpers scripts/setup.ps1, scripts/start.ps1, scripts/demo.ps1 and scripts/stop.ps1, with clear manual equivalent commands. Do not ask a script to install unrelated system software, do not destroy Docker volumes.

P1 — MINIMUM TRUE HISTORICAL PIPELINE:
- Python ingestion CLI that downloads competition/match metadata and N StatsBomb event/lineup files (quick mode default N=3) into data/raw/statsbomb/ and CSV into data/raw/football_data_co_uk/. Add retry/timeouts, skip existing correct files, detect corrupt/incomplete JSON/CSV, log ingestion manifest (source/url/time/checksum/count) and support repeat runs. Support full-season ingestion by explicit --full flag, NOT automatic startup.
- PySpark batch transform raw events and fixtures into data/curated/competition=la_liga/season=2015_2016/... Parquet (matches, events, optionally players). Validate required fields and unique event IDs; handle missing nested JSON fields and data types correctly. Match data from the secondary CSV using transparent normalized team mappings; report join coverage, unresolved matches and row counts. Repeated runs must replace/refresh target partitions idempotently.
- PySpark aggregate at least league/team and player-level preliminary statistics with correct semantics: matches played (not event row count), W/D/L, goals for/against, points, shots, pass attempts, completed passes, pass completion %, top players for passes/shots. Clearly distinguish match-level results vs event-level estimates, and calculate only metrics supported by data. For passes from StatsBomb, confirm meaning of missing pass.outcome instead of guessing. Save aggregate source provenance and processed_at. Upsert to Mongo historical collections with stable keys and indexes. Produce calibration JSON or collection of rate parameters for synthetic generator based on processed historical matches; include deterministic league-wide fallback when team sample is insufficient.
- Demonstrate CLI commands that return non-empty real records/metrics and produce a small validation report (input counts, outputs, sample team result). Never create mock 'historical' records to make a chart look populated.

P2 — MINIMUM TRUE SYNTHETIC STREAMING PIPELINE:
- Implement Python generator CLI using historical calibration when available (fallback must be explicitly labelled); home and away teams from actual historical team IDs, non-negative match clock, coherent participants, configurable event interval, --seed, --simulation-id and --max-events/--duration for demo, strict ordered sequence. Publish JSON events to Kafka topic 'football.synthetic.events.v1', with keys by simulation_id; flush and report published counts. Events are **fictional matches informed by historical probabilities**; never replay an actual historical fixture under a false 'live' label.
- Implement Spark Structured Streaming that reads Kafka events continuously using the matching connector package, parses and validates schema, handles invalid/unknown events to a dead-letter or quarantine output with diagnostics, and computes score, shots, pass attempts/completions, fouls and current match minute. Use real Spark DataFrame processing/aggregations; do not replace streaming with a plain Python Kafka consumer. Write results to simulation_* Mongo collections distinct from historical_*.
- Crucial correctness: event_id unique (simulation_id, event_id); apply idempotent upserts for raw processed events, durable Spark checkpoint directory and replay-safe summary updates. Do not naïvely increment Mongo counters within foreachBatch because replay after a crash would double count. A valid local D3 design is: deduplicate events by unique key in Mongo, recompute affected simulation summaries from distinct events using Spark aggregation per micro-batch, and overwrite/upsert summaries; document this bounded local demo approach and its future optimization. Persist a separate synthetic event archive in data/synthetic/ as Parquet with deterministic or documented replay semantics. Include one duplicate-event and one restart/replay test; verify final counts.
- Provide a one-command example to launch the streaming worker, then start a short reproducible producer run. The API/dashboard must show that the numbers change from actual streaming input.

P3 — SERVING, VISUALIZATIONS AND D3 DEMO:
- FastAPI with health/readiness endpoints and structured JSON endpoints, minimum: GET /api/historical/overview, GET /api/historical/teams, GET /api/historical/teams/{team_id}, GET /api/historical/players, GET /api/simulations, GET /api/simulations/{simulation_id}, GET /api/simulations/{simulation_id}/events. Implement filtering, deterministic sorting, sensible limits, Pydantic response models, Mongo access with indexes, correct empty-state responses; OpenAPI at /docs. Add /api/metadata or similar for Grafana variable values. No authentication required for local classroom demo; bind appropriate ports and document that restriction.
- Provision Grafana Infinity REST data source and at least TWO useful dashboards: 'Historical La Liga 2015/16' (standings/team comparisons, shots/passes/player overview with explicit coverage labels) and 'Synthetic Match Monitor' (simulation selector, score/shots/passes/fouls/progress, auto refresh e.g. 5s). Dashboards must query FastAPI, not Mongo directly, and be importable without manually assembling panels. Avoid fictitious pre-filled panels.
- README with runbook and commands for Windows/PowerShell including quick setup, sample ingestion, PySpark batch job, simulation start, Kafka/Spark streaming verification, how to check Mongo and Grafana, URLs, stopping/starting without data loss and reset-only-with-warning. Include troubleshooting for ports, RAM, missing Kafka connector, absent plugin, API unreachable from Grafana, no internet during download, source 429, empty dashboard.
- docs/ARCHITECTURE.md with a compact Mermaid diagram and data-flow rationale; docs/D3_PROGRESS.md with table (D2 target, implemented, tested evidence, partial or postponed to D4); docs/DEMO_SCRIPT.md for a 5–8 minute demonstration showing data sources, Data Lake, batch, REST, Grafana, streaming, retry/duplicate test and what is left. docs/AI_USAGE.md describing Codex/AI assistance, areas reviewed by humans, test limitations.
- Automated lightweight tests (pytest) for data validation, team mapping, metrics, deterministic generator, duplicate event behavior and API responses; optional integration smoke requiring Docker. Offer scripts/smoke_test.ps1 that checks actual running components. Tests must have meaningful assertions.

P4 — OPTIONAL ONLY IF P0–P3 WORK:
- Better error messages and pipeline metrics, additional top-player trend charts, polished Grafana panel names and English descriptions, full 380-match ingestion path, CI smoke-test template. These must not block a verified minimal end-to-end D3 demo.

IMPORTANT BOUNDARIES FOR SIX TEAMMATES:
- Build a WORKING BASELINE for every layer, but leave clear, bounded improvement work for the six roles. Create docs/TASKS_D3.md with separate responsibility sections: (1) Gabi = batch metrics, Parquet design, historical API; (2) Tudor = Spark streaming reliability, replay testing; (3) Roman = source ingestion, Kafka/generator calibration; (4) Yasmine = Grafana provisioning, usability, comparison dashboards; (5) Maria = source coverage, data quality, validation; (6) Petri = requirements traceability, UX/test scenarios, live demo. Do NOT leave them a broken scaffold; remaining tasks are enhancements and validation of a runnable base.
- Avoid churn in shared API/event contracts; document them. Create docs/team/{gabi,tudor,roman,yasmine,maria,petri}.md as concise suggested contribution entrypoints.

WORKFLOW AND OUTPUT:
1. Read references. Record factual discrepancies/risks (including lecturer brief of 3–5 students vs current team of six) without blocking engineering. Confirm source availability via HTTP in this environment, if network access exists. Do not fabricate downloaded data or tests if external network or Docker is unavailable.
2. Write a short implementation plan and then IMPLEMENT concrete files. Run what can be run; incrementally debug to a passing vertical slice. Use a staged build and a fast 2–3 match mode; use full-season mode only on explicit request or when resources allow.
3. Ensure code lint/tests/build (when available) and capture exact commands, outputs, passed/failed checks, resource constraints and any known blockers. Do not claim Grafana panels work without verifying queries / dashboard provisioning as far as the current environment permits.
4. At completion, report: (a) files/modules created, (b) exact run commands, (c) validated flow, (d) what still fails or needs manual verification, (e) remaining work mapped to all six teammates, (f) actual D3 readiness status. If your context/time budget is limited, prioritize finishing a working slice instead of half-implementing every possible feature.

START IMPLEMENTING NOW.
```

---

# PROMPT 1 — ALEXANDRU-GABRIEL OANEA (GABI): BATCH PROCESSING + DATA ARCHITECTURE

```text
You are contributing to the existing Team 1 Stucanii Football Analytics Platform repository. The baseline was generated earlier. This is Deliverable 3 (Progress Demonstration), not the final delivery. Read README.md, docs/CONTRACTS.md, docs/METRICS.md, docs/ARCHITECTURE.md, docs/D3_PROGRESS.md, docs/TASKS_D3.md and original docs/reference/ before changing code. Do NOT create a separate project, do not refactor unrelated services, and do not break teammate interfaces. Work in a dedicated feature branch named feature/d3-gabi (or explain if Git context prevents it). Implement code and run tests; don't stop at planning.

ROLE: historical data architecture, PySpark batch processing, historical API support.

TASKS:
1) Inspect the existing raw->curated Parquet->Spark batch->Mongo historical pipeline and actually run the smallest supported historical fixture/smoke path. Document the real input counts and available columns.
2) Improve the Parquet layout for competition/season partitions, schemas and data types, avoiding excessive small files while keeping a safe demo mode. Check repeated runs are idempotent and do not produce duplicate Mongo stats.
3) Implement or refine verified calculations: played, W/D/L, points (3-1-0), goals for/against, goal difference, shots, pass attempts, completed passes, pass completion %, top players by successful passes and shots. Be explicit whether each metric comes from match results, StatsBomb event rows, or the complementary CSV. Never invent absent stats. Add stable source IDs, season, source coverage, calculated_at as needed.
4) Validate one known fixture against its raw JSON/CSV record and include unit tests for W/D/L and pass definitions. Handle missing fields, own goals or inconsistencies explicitly rather than hiding them.
5) Make historical Mongo upserts stable and ensure indexes; if the API lacks a necessary historical endpoint, extend the existing FastAPI module in a backwards-compatible way, coordinating with the contract. Do not modify the Grafana dashboards.
6) Add a small benchmark or processing report with row counts, execution time, partition count and full-season scalability limitations, without promising distributed scaling.

ACCEPTANCE: one reproducible batch run produces curated Parquet and nonempty historical Mongo/API metrics based on REAL records; rerunning does not increase totals or duplicate records; pytest relevant tests pass. Add your concrete changes and evidence in docs/team/gabi.md and update only your own subsection of docs/D3_PROGRESS.md if clearly safe. Report files changed, commands/results and outstanding issues. No GitHub push, no removing volumes, no invented success.
```

---

# PROMPT 2 — TUDOR-IOAN POPA: SPARK STRUCTURED STREAMING

```text
You are extending the pre-existing Football Analytics Platform from the shared baseline for Deliverable 3. Read docs/reference, README.md, docs/CONTRACTS.md, docs/METRICS.md and docs/TASKS_D3.md. Use a dedicated feature branch feature/d3-tudor. Preserve the shared event schema and existing API endpoints; do not create an alternate Kafka consumer or another visualization app. Implement real code and tests, not only suggestions.

ROLE: streaming calculations, Kafka->Spark Structured Streaming->MongoDB correctness and recovery.

TASKS:
1) Inspect the Kafka topic and Spark Structured Streaming job; verify it consumes actual producer messages on the internal Docker network, validates JSON schema and computes per-simulation/per-team counts in Spark.
2) Ensure correct metrics from agreed event semantics: pass attempts/success, shots (including goal shots), goals only when shot.outcome=goal, fouls, home/away score and latest valid minute. Invalid events must be quarantined or reported, not silently counted.
3) Harden replay/duplicate handling: unique (simulation_id,event_id) event storage, checkpoint persistence and stable Mongo summary upserts. NEVER naively $inc counters in replayable foreachBatch. If your design recomputes from deduplicated event storage, make the aggregation use Spark and document local-demo limitations.
4) Write and execute controlled tests for duplicate event IDs, out-of-order sequences, consumer restart, reprocessing already-consumed offsets where possible, and two simulations remaining isolated. Assert final Mongo totals equal deduplicated input event totals; inspect logs for errors.
5) Verify synthetic events are archived separately from historical raw/curated data and document recovery semantics. Add a minimal streaming-health diagnostic in existing logs/endpoints if useful, but avoid extra services.

ACCEPTANCE: a short producer run demonstrably updates simulation Mongo summaries through Kafka+Spark; a duplicate and restart scenario do not double count; API values remain consistent; relevant tests pass. Document run steps and real evidence in docs/team/tudor.md. Report failures truthfully; no GitHub push and no destructive Docker commands.
```

---

# PROMPT 3 — RAUL-IOAN ROMAN: INGESTION + KAFKA + GENERATOR

```text
You are working in the EXISTING shared repository for the Football Analytics Platform, Deliverable 3. Read docs/reference, README.md, docs/CONTRACTS.md, docs/METRICS.md and docs/TASKS_D3.md. Work in feature/d3-roman; do not replace another student's streaming processor and do not change the event schema unilaterally. Implement code and execute tests.

ROLE: ingestion from historical sources; Kafka configuration; reproducible synthetic event generation.

TASKS:
1) Verify StatsBomb competition_id=11, season_id=27 and its matches/events/lineups downloads. Improve download retry/backoff, timeouts, source attribution, SHA-256 manifest, interrupted-download recovery, rerun skipping and explicit --limit-matches/--full options. Preserve raw files unmodified. Keep demo mode fast and offline fixture mode honest.
2) Validate complementary 2015/16 La Liga match-results CSV from football-data.co.uk; if a football-data.org token exists, probe historical availability without assuming access. Ensure historical CSV is really ingested and that source mapping failures are documented. Do not add a new paid dependency.
3) Improve Kafka KRaft topic initialization, startup readiness, producer retry logic, partition key by simulation_id and internal/external listeners; document broker/topic verification commands.
4) Implement/refine historically calibrated synthetic probabilities from existing batch outputs, with league-average fallback clearly flagged. Respect two distinct teams, valid players if player roster is available, monotonic match clock and sequence, configurable event speed, stable seed and event IDs for reproducibility. Only pass, shot (outcome=goal|saved|off_target|blocked) and foul according to the agreed schema. Do not replay an actual match as if it were synthetic and do not count goals twice.
5) Tests: reproducibility with same seed/simulation ID, different simulation IDs for independent runs, monotonic sequence, no negative time, validation of outcomes, Kafka publishing count and invalid-configuration errors. Provide a small script and steps to start a 60–120 second live demonstration, with a way to control event rate rather than overloading the laptop.

ACCEPTANCE: source ingestion produces valid on-disk files/manifests, generator produces schema-valid events and publishes to the already-existing Kafka topic, Spark consumer can read them, reruns are predictable. Record tests/commands and improvements in docs/team/roman.md. No GitHub push, no new frontend, no destruction of persistent data.
```

---

# PROMPT 4 — YASMINE-VALENTINA POPA: GRAFANA + DASHBOARDS

```text
You are building on the EXISTING Football Analytics Platform baseline, for Deliverable 3. Read docs/reference, docs/CONTRACTS.md, docs/METRICS.md, README.md and docs/TASKS_D3.md. Work on feature/d3-yasmine. You own Grafana dashboards and their REST integration, NOT a new React frontend or a second API. The authoritative serving layer remains FastAPI. Implement actual provisioned dashboards and verify them, not only mockups.

ROLE: Grafana visualization, Infinity REST data source, variables and usability.

TASKS:
1) Verify Grafana container installs and enables the Infinity data-source plugin, and that data-source provisioning points to the FastAPI container hostname, never localhost from inside the Grafana container. Diagnose plugin version, permissions, JSON root field/parser, endpoint schema and Grafana network issues.
2) Create or improve automatically provisioned dashboard 'Historical La Liga 2015/16'. Use real FastAPI data and show clear panels: summary KPIs; team standings or table (W/D/L, goals, points); top teams by shots/pass completion; top players by passes or shots; team selector/filter as supported. Distinguish full-season metrics from subset coverage and label missing data explicitly. Use English titles/units and readable layout, not fabricated panels.
3) Create or improve automatically provisioned dashboard 'Synthetic Match Monitor': select simulation_id; show home/away team names, current score, match minute, shots, completed/attempted passes, fouls, perhaps trend over minute if endpoint supports it; configure auto-refresh (e.g. 5 seconds) and graceful empty state before any simulation exists. Always label SYNTHETIC / SIMULATED clearly.
4) Verify HTTP responses and Grafana panels against the same simulation record and historical example; do not change API contracts without raising a minimal documented proposal. If a truly necessary backwards-compatible endpoint is missing, add it with tests, but keep focus on dashboards.
5) Add dashboard screenshots or a reproducible textual panel inventory, datasource provision file and quick demo navigation to docs/team/yasmine.md. Record real verification commands and outstanding manual UI checks.

ACCEPTANCE: dashboards appear after docker compose startup without manual panel building, display actual historical and synthetic REST data, filter works, simulated statistics refresh after Kafka->Spark->Mongo processing. Provide concrete evidence and report honest limitations. No new custom frontend, no GitHub push, no synthetic data masquerading as official.
```

---

# PROMPT 5 — MARIA ELENA CRIVAT: DATASET QUALITY + VALIDATION

```text
You are an engineer responsible for source-data reliability in the EXISTING Football Analytics Platform repository (Deliverable 3). Read the five original docs/reference documents, docs/CONTRACTS.md, docs/METRICS.md, docs/TASKS_D3.md and current ingestion/batch code. Work in branch feature/d3-maria. Do not create a replacement pipeline or alter the event/API contracts without agreement. Build checks that run on real data; avoid invented results.

ROLE: historical dataset assessment, provenance, quality rules and independently verified metrics.

TASKS:
1) Audit actual StatsBomb La Liga 2015/16 source scope (competition_id 11 / season_id 27): number of match metadata records downloaded, number of detailed events/lineups files, total events ingested, missing player/team IDs and representative JSON schemas. Record coverage and any download limitations; verify rather than assuming every file exists.
2) Audit the complementary football-data.co.uk 2015/16 La Liga CSV or accessible football-data.org endpoint: file provenance, columns, valid match/date/team values, nulls, duplicates, expected vs actual match count, team alias mapping coverage and unmatched records. Do not merge ambiguous matches automatically.
3) Implement a reusable data-quality CLI or pytest suite (under existing package) with rules: required fields, unique match/event IDs, valid team participants, date/season checks, nonnegative minute and event count, valid outcomes, successful passes <= pass attempts, score plausibility and join coverage. Distinguish errors/warnings and provide machine-readable JSON quality report plus readable Markdown summary.
4) Independently calculate a small reference fixture or team sample from original StatsBomb JSON and compare against PySpark batch output in Mongo. Be explicit about full-time result as source of truth vs event-based goals; flag discrepancies. Add tests for malformed or duplicate input and missing nested fields.
5) Create docs/DATA_SOURCES.md and docs/team/maria.md explaining provenance, license/attribution, dataset limitations, historical API access restrictions, quality evidence and remaining risk for D4. Update only your assigned D3 progress subsection.

ACCEPTANCE: repeatable data-quality command with truthful counts, explicit pass/fail/warnings, sample source-to-batch validation and tests. Do not require commercial API keys to run D3. No GitHub push or deletion of downloaded raw files.
```

---

# PROMPT 6 — ALEX PETRISOR (PETRI): REQUIREMENTS + UX + FUNCTIONAL TESTING

```text
You are the requirements, UX and end-to-end testing contributor for the EXISTING Team 1 Stucanii Football Analytics Platform, Deliverable 3. Read SemesterProject_2026(1).pdf, the two team deliverables and the pipeline document under docs/reference, plus README.md, docs/ARCHITECTURE.md, docs/CONTRACTS.md, docs/TASKS_D3.md and the current code. Use branch feature/d3-petri. Implement tests and concrete demonstration artifacts, not just theoretical notes. Do not build a parallel web app or alter shared schemas.

ROLE: requirements traceability, real-user demo flow, dashboards usability and functional/integration testing.

TASKS:
1) Build docs/REQUIREMENTS_TRACEABILITY.md mapping EACH D3 professor requirement and the relevant D2 planned milestones to actual code modules, demo commands, existing evidence and statuses: implemented, partial, missing. Preserve the distinction between D3 and final D4 requirements. Mention the brief's 3–5-member guidance vs six-member roster as a coordination issue for teacher confirmation.
2) Create practical acceptance scenarios and scripts for: new empty install; ingestion of small real data; batch Parquet+Mongo; historical API answers; historical Grafana filters; new simulation through Kafka + Spark; Grafana refresh; duplicate event; restart of streaming; empty or malformed data; missing network or CSV fallback; persistence after docker compose stop/start. Clearly identify which are automated, which require manual GUI work.
3) Implement tests/smoke_test.ps1 or existing project's equivalent (and Python/API tests where appropriate) that checks service health, a historical team record, a simulation summary and consistency between JSON response/expected counters. Do not hardcode random or unverified totals; make test fixtures deterministic.
4) Review the Grafana dashboard layout and English labels with Yasmine: intuitive historical-vs-simulated separation, team/player selector, clear status, good empty/error state, metric units, descriptive naming, reasonable refresh. Record concrete findings and minimal issues, not subjective vague comments.
5) Draft docs/DEMO_SCRIPT.md for a 5–8 minute D3 progress demo with the order of operations, exact commands, presenters, what the lecturer should see, fallback if downloads fail, what is ready, what is partial, and honest D4 next steps. Add a short individual architecture Q&A sheet so every student understands why we use Kafka, Spark batch/stream, data lake, Mongo, FastAPI, Grafana.
6) Complete docs/team/petri.md with tested evidence and a list of genuine issues with severity and reproduction steps; update the progress/traceability section without erasing others' work.

ACCEPTANCE: someone new can follow the smoke checks and DEMO_SCRIPT to demonstrate the working baseline; failures are visible; D3 requirements are matched to actual implemented components; presentation does not exaggerate functionality. No GitHub push, no destructive reset and no invented successful test reports.
```

---

## E. Ordinea corectă de utilizare

1. Instalează/verifică Docker Desktop + WSL 2 + Git + IDE/Codex. Copiază cele 5 documente în `docs/reference`.
2. Deschide folderul în Codex și trimite integral **Prompt 0**. Păstrează raportul final și nu confunda un plan generat cu o implementare verificată.
3. Rulează local comenzile README și verifică: date reale în data lake, Parquet, colecții Mongo, endpoints FastAPI, Grafana, Kafka producer, Spark worker. Dacă există blocaje, corectează-le în baza comună înainte de a o distribui.
4. Creează un Git baseline commit și **abia apoi** șase branchuri separate. Fiecare student primește repository-ul comun și **promptul său**. Nu trimite colegilor doar promptul fără baza de cod.
5. Integrează PR-urile/branchurile în ordinea dependentă: Roman/Maria (surse), Gabi (batch/contracte), Tudor (stream), Yasmine (Grafana), Petri (testare demo); cu toate acestea, colegii pot lucra în paralel în fișiere proprii dacă interfețele sunt deja stabile.
6. Pregătiți prezentarea D3 din rezultate reale și demonstrați o modificare vizibilă în statistici prin fluxul Kafka+Spark (nu doar un JSON static).

## F. Checklist de acceptare D3 (de bifat după rulare, nu din presupuneri)

- [ ] Cele cinci documente au fost puse în repository și înțelese de Codex.
- [ ] Un singur `docker compose` definește serviciile și volumele necesare.
- [ ] Datele originale StatsBomb și CSV sunt salvate fără modificare și documentate.
- [ ] Un sample real este transformat în Parquet de PySpark batch.
- [ ] MongoDB are colecții **historical** cu statistici reale și chei stabile.
- [ ] FastAPI răspunde cu rezultate reale la endpointuri istorice.
- [ ] Grafana afișează cel puțin un panou istoric real prin Infinity -> FastAPI.
- [ ] Generatorul transmite evenimente **sintetice** în Kafka.
- [ ] Spark Structured Streaming consumă din Kafka și actualizează Mongo **simulation**.
- [ ] API și Grafana afișează scorul/statisticile din simularea curentă și se actualizează.
- [ ] Evenimentele sintetice sunt arhivate separat de datele oficiale.
- [ ] Testul de duplicat/restart nu dublează scorul.
- [ ] Sunt documentate limitările, stadiul D3 vs D2 și utilizarea AI.
- [ ] Toți cei șase membri pot explica arhitectura și contribuția proprie.
- [ ] Există confirmare administrativă pentru componența de șase membri.

## G. Surse de verificare publică (pe lângă documentele atașate)

- StatsBomb 2015/16 La Liga release: https://blogarchive.statsbomb.com/news/the-2015-16-big-5-leagues-free-data-release-la-liga/
- StatsBomb Open Data: https://github.com/hudl/open-data
- Historical La Liga CSV listing: https://www.football-data.co.uk/spainm.php
- football-data.org pricing / restrictions: https://www.football-data.org/pricing
- Spark Structured Streaming Kafka connector: https://spark.apache.org/docs/latest/streaming/structured-streaming-kafka-integration.html
- Grafana Docker plugin installation: https://grafana.com/docs/grafana/latest/setup-grafana/installation/docker/
- Docker Desktop on Windows / WSL 2: https://docs.docker.com/desktop/setup/install/windows-install/

**Notă:** Acest document definește sarcini/prompturi, nu pretinde că aplicația a fost deja generată ori testată. Rezultatele efective trebuie verificate pe laptop, după Codex.
