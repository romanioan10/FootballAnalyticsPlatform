/* Teaching content stays separate from the viewer so it is easy to review/edit. */
window.footballSlides = [
  {
    section: 'Football Analytics Platform', title: 'From football data\nto dashboards',
    subtitle: 'A beginner walkthrough of the application, followed by a startup tutorial',
    cover: true,
    notes: 'Open with a concrete question: how does a pass in a data file become a number on a dashboard? Explain that we will follow the historical and fictional paths, then start the app through a menu. This is a technical teaching deck, so the cover intentionally uses simple typography.',
    sources: ['football/ingest.py', 'football/batch.py', 'football/stream.py', 'football/api.py']
  },
  {
    section: 'Contents', title: 'Follow the data, then run the app',
    rows: [
      ['01', 'The system and its vocabulary', 'Slides 3–5'],
      ['02', 'Historical ingestion and processing', 'Slides 6–12'],
      ['03', 'Fictional events and streaming', 'Slides 13–19'],
      ['04', 'Serving, dashboards and storage', 'Slides 20–24'],
      ['05', 'Startup tutorial and rehearsal', 'Slides 25–32']
    ],
    notes: 'The first four sections explain the application. The last section is a separate practical tutorial. Detailed code locations and explanations are in DATA_WALKTHROUGH.md. STARTUP_TUTORIAL.md contains the complete operating instructions.',
    sources: ['docs/DATA_WALKTHROUGH.md', 'docs/STARTUP_TUTORIAL.md']
  },
  {
    section: 'The system', title: 'Two questions, two processing paths',
    columns: [
      {heading: 'Historical La Liga 2015/16', lines: ['What happened during the season?', 'A batch job reads a selected snapshot and finishes.', 'Fixture results cover the season. Detailed events cover the selected matches.']},
      {heading: 'A fictional match', lines: ['What has happened so far?', 'A stream worker keeps processing arriving messages.', 'Generated events update a separate match summary.']}
    ],
    takeaway: 'The fictional match does not change the historical season results',
    notes: 'Explain batch as totaling a completed folder of receipts. Explain streaming as updating a total while more receipts arrive. The shared historical calibration influences event probabilities, not the actual historical scores.',
    sources: ['football/batch.py: main/run', 'football/producer.py: generate', 'football/stream.py: main/process']
  },
  {
    section: 'The system', title: 'A map of the whole application',
    flow: [
      {label: 'Historical', steps: ['Source files', 'Python ingest', 'Spark batch', 'Mongo views']},
      {label: 'Fictional', steps: ['Python producer', 'Kafka', 'Spark stream', 'Mongo summary']},
      {label: 'Display', steps: ['MongoDB', 'FastAPI JSON', 'Grafana Infinity', 'Browser']}
    ],
    takeaway: 'Spark also writes Parquet files. Historical calibration feeds the producer',
    notes: 'Read one row at a time. The arrows show the direction in which information moves. The historical batch writes matches/events Parquet and calibration.json. The stream writes a per-simulation Parquet archive. The API reads Mongo, so the final display row applies to both paths. This is the local adaptation of the project’s Lambda architecture.',
    sources: ['docs/ARCHITECTURE.md', 'docker-compose.yml', 'football/batch.py', 'football/stream.py']
  },
  {
    section: 'The system', title: 'Five words to learn first',
    rows: [
      ['Ingest', 'Bring source data into the application', 'Python preserves source files.'],
      ['Process', 'Calculate useful information from records', 'Spark groups events by team.'],
      ['Persist', 'Keep data beyond the current process', 'Files and Mongo retain results.'],
      ['Publish', 'Make data available to the next reader', 'Kafka accepts events. FastAPI exposes results.'],
      ['Visualize', 'Present values so people can inspect them', 'Grafana draws tables and charts.']
    ],
    notes: 'These verbs describe responsibilities rather than products. One technology can support more than one responsibility. For example, Kafka both receives published messages and persists a log, while Mongo retains both original accepted synthetic events and calculated summaries.',
    sources: ['football/ingest.py', 'football/batch.py', 'football/producer.py', 'football/api.py']
  },
  {
    section: 'Historical data', title: 'Step 1: choose the historical inputs',
    columns: [
      {heading: 'StatsBomb Open Data', lines: ['Competition and season metadata', 'All 380 fixture results', 'Selected detailed events and lineups', 'Pinned source revision for reproducibility']},
      {heading: 'Independent result checks', lines: ['Football-Data.co.uk supplies the CSV.', 'An optional LaLiga audit checks official pages.', 'An authenticated football-data.org request is optional.']}
    ],
    takeaway: 'Detailed pass and shot records come from StatsBomb',
    notes: 'Keep the providers distinct. LaLiga supplies the optional official fixture cross-check, not the pass-level feed. The verified documentation reports no successful optional authenticated football-data.org response. Explain CSV as a spreadsheet-like text table and JSON as named fields that can nest inside each other.',
    sources: ['football/ingest.py: BASE/CSV/API/MIRROR', 'football/laliga.py', 'docs/FULL_SEASON.md']
  },
  {
    section: 'Historical data', title: 'Step 2: preserve and identify each file',
    flow: [{label: 'Ingestion', steps: ['Verified cache or HTTP', 'Validate source', 'Save raw file', 'Record manifest']}],
    columns: [
      {heading: 'The data itself', lines: ['data/raw/statsbomb/', 'data/raw/football_data_co_uk/']},
      {heading: 'The evidence about the data', lines: ['manifest.json records provenance and hashes.', 'selection.json lists detailed-match inputs.', 'cache-index.json supports verified reuse.']}
    ],
    notes: 'A SHA-256 hash is a fingerprint of a file’s bytes. It helps establish that the same input was reused. The manifest includes URL, acquisition method, byte length, count and check time. Atomic .part writes protect against incomplete files. In offline mode, missing verified inputs cause failure instead of silently inventing records.',
    sources: ['football/ingest.py: atomic/obtain/ingest', 'football/fixture_cache.py']
  },
  {
    section: 'Historical data', title: 'Step 3: check that the sources agree',
    flow: [{label: 'Audit', steps: ['Fixture dates', 'Mapped team names', 'Full-time scores', 'Detailed event counts']}],
    columns: [
      {heading: 'Before Spark', lines: ['The independent audit checks structure and joins.', 'It writes data/validation.json.']},
      {heading: 'Why it matters', lines: ['Receiving a file does not prove it is correct.', 'A score conflict must stay visible.']}
    ],
    notes: 'Providers may use different team names, so history.py normalizes aliases before comparing date, home/away teams and score. Outcomes include matched, missing, ambiguous and score_conflict. Spark later compares its counts against the independent source recount. quality.py and verify_historical.py provide deeper optional checks.',
    sources: ['football/audit.py', 'football/history.py', 'football/quality.py']
  },
  {
    section: 'Historical data', title: 'Step 4: turn nested JSON into tables',
    columns: [
      {heading: 'Source record', lines: ['A JSON event nests team, player and event type.', 'A pass may contain an outcome object.', 'Each file belongs to one real match.']},
      {heading: 'Spark DataFrame', lines: ['One row per event, with typed columns.', 'event_id, match_id, team_id, player_id', 'minute, kind, complete, goal']}
    ],
    takeaway: 'A DataFrame is a table that Spark can filter, join and group',
    notes: 'Point to football/batch.py EVENT and the select call in run. PySpark is the Python interface, while Java 17 runs Spark’s JVM in the container. Explicit schemas prevent accidental type guessing. The current runtime is local[2], so it executes locally with two worker threads rather than on a multi-machine cluster.',
    sources: ['football/batch.py: EVENT/run', 'docker/Dockerfile: spark stage']
  },
  {
    section: 'Historical data', title: 'Step 5: calculate football statistics',
    rows: [
      ['Team season', 'Group both fixture perspectives by team', 'Points = 3 × wins + draws'],
      ['Event sample', 'Group processed detailed events by team', 'Pass completion = completions / attempts'],
      ['Player sample', 'Group by player ID and team ID', 'Count passes, completions and shots'],
      ['History', 'Order each team’s fixtures by date', 'Add running points and goals']
    ],
    takeaway: 'Example: 28 wins and 6 draws produce 90 points',
    notes: 'A group collects rows with the same key before aggregation. A Spark window calculates running totals within an ordered team history. Each fixture contributes a home and away perspective, yielding 760 history rows for 380 fixtures. Recent form is selected later from these stored rows. Missing player attribution does not remove the event from team totals.',
    sources: ['football/batch.py: team_metrics/event_metrics/team_history/run', 'docs/METRICS.md']
  },
  {
    section: 'Historical data', title: 'Step 6: save analytical Parquet tables',
    flow: [{label: 'Safe write', steps: ['Prepare tables', 'Read them back', 'Check rows and types', 'Promote directory']}],
    columns: [
      {heading: 'Where', lines: ['data/curated/competition=la_liga/', 'season=2015_2016/matches/', 'season=2015_2016/events/']},
      {heading: 'Why Parquet', lines: ['Stores typed columns in analytical files.', 'Keeps the processed event and match tables.', 'Supports inspection independently of the API.']}
    ],
    notes: 'Explain that matches and events are sibling tables under the season directory. publish_parquet writes temporary tables and checks their row counts and data types before promotion. It retains a recoverable previous directory during replacement. Files have a 100,000-row cap. This publication is separate from Mongo publication.',
    sources: ['football/batch.py: publish_parquet/run']
  },
  {
    section: 'Historical data', title: 'Step 7: publish Mongo serving views',
    rows: [
      ['historical_teams', 'One team’s season summary', 'Includes detailed-event coverage'],
      ['historical_players', 'One player/team’s event totals', 'Uses the processed event sample'],
      ['historical_team_matches', 'One team’s view of a fixture', 'Includes cumulative statistics'],
      ['historical_overview', 'Dataset metadata and active generation', 'Switches after the views are ready']
    ],
    takeaway: 'Indexed Mongo documents let the API answer interactive requests',
    notes: 'PyMongo writes the collected results from the Spark driver. A generation depends on input hashes and a metrics version. Upserts reuse the same keys for identical inputs. The overview publishes the active generation after the three views are prepared. Mongo schema validators reject malformed writes. Parquet and Mongo have no shared transaction.',
    sources: ['football/batch.py: run', 'football/mongo_schema.py', 'football/store.py']
  },
  {
    section: 'Fictional events', title: 'Step 8: derive generator probabilities',
    flow: [{label: 'Calibration', steps: ['Historical events', 'Count event types', 'Calculate rates', 'calibration.json']}],
    columns: [
      {heading: 'What carries over', lines: ['Pass, shot and foul weights', 'Pass completion and shot-goal probabilities', 'Available team rosters from lineups']},
      {heading: 'Coverage rules', lines: ['Eligible teams use their own observed rates.', 'Other teams use pooled sample rates.', 'Missing calibration uses a labeled fallback.']}
    ],
    notes: 'Team rates require at least three observed detailed matches plus pass and shot samples. This is statistical calibration for a fictional demo, not a match prediction model. The generator can only assign a player if a roster is available. Preserve calibration and rosters when replaying an older simulation.',
    sources: ['football/batch.py: rates/calibration', 'football/producer.py: load_rates']
  },
  {
    section: 'Fictional events', title: 'Step 9: create a validated event',
    columns: [
      {heading: 'What the producer chooses', lines: ['Home and away participants', 'Acting team and optional player', 'Pass, shot or foul, with a valid outcome']},
      {heading: 'What identifies the record', lines: ['simulation_id names the fictional match.', 'sequence_no orders its events.', 'event_id derives from that match and sequence.']}
    ],
    takeaway: 'Pydantic checks the event contract before publication',
    notes: 'The same ID, seed, calibration, rosters and generator version reproduce the event sequence. A fresh ID changes it, even with seed 7. Event identity uses UUIDv5. The payload clock uses a fictional UTC epoch in 2000, while Kafka records publication time independently. Each simulation permits at most 1,800 event slots.',
    sources: ['football/producer.py: generate/validate', 'football/contracts.py', 'schemas/simulation_event.schema.json']
  },
  {
    section: 'Fictional events', title: 'Step 10: publish the event to Kafka',
    flow: [{label: 'Transport', steps: ['Python producer', 'JSON + match key', 'Kafka log', 'Spark consumer']}],
    rows: [
      ['Topic', 'football.synthetic.events.v1', 'A named stream of messages'],
      ['Partition', 'One in this local stack', 'An ordered section of the log'],
      ['Offset', 'Position assigned by Kafka', 'Helps the consumer track progress'],
      ['KRaft', 'Built-in controller mode', 'No ZooKeeper service is needed']
    ],
    notes: 'The Compose topic job creates the topic and exits successfully. The producer uses kafka-python and waits for acknowledgment. One broker and replication factor one provide no replicated-broker resilience. Kafka retains transport records, which can include replays and earlier simulations. Its offset is not the unique count for one match.',
    sources: ['football/producer.py: TOPIC/publish/main', 'docker-compose.yml: kafka/topic']
  },
  {
    section: 'Fictional events', title: 'Step 11: consume small Spark batches',
    flow: [{label: 'Streaming', steps: ['Read Kafka', 'Decode JSON', 'Validate records', 'Process each batch']}],
    columns: [
      {heading: 'Continuous worker', lines: ['A five-second processing trigger checks for work.', 'A trigger reads at most 300 offsets.', 'foreachBatch calls the processing function.']},
      {heading: 'Progress', lines: ['A new query starts at earliest available offsets.', 'An existing checkpoint resumes its saved progress.', 'Processing may take longer than the trigger interval.']}
    ],
    notes: 'Structured Streaming keeps a query alive, but this implementation handles new arrivals as micro-batches. The DDL schema gives Spark explicit types. decode extracts value, key, partition and offset. The checkpoint is /state/checkpoints/v1 in the stream-state volume. A five-second trigger is not a guaranteed five-second end-to-end delay.',
    sources: ['football/stream.py: DDL/decode/main']
  },
  {
    section: 'Fictional events', title: 'Step 12: accept, deduplicate or quarantine',
    rows: [
      ['Valid new event', 'Contract, key and participants agree', 'Insert the immutable event.'],
      ['Exact replay', 'Same identity and payload', 'Keep one event and rebuild outputs.'],
      ['Conflicting replay', 'Same identity with changed values', 'Record the conflict in quarantine.'],
      ['Malformed event', 'Invalid fields or relationships', 'Record the reason and continue.']
    ],
    takeaway: 'Unique identities keep exact replays from inflating the score',
    notes: 'ledger.accept validates the original JSON and compares Spark’s decoded values. It enforces immutable fixture participants. Mongo unique indexes cover simulation/event ID and simulation/sequence. Quarantine records use partition/offset as their identity. Collection validators add database-level checks, while the application still enforces relationships across records.',
    sources: ['football/ledger.py: accept', 'football/stream.py: process/ensure_indexes', 'football/mongo_schema.py']
  },
  {
    section: 'Fictional events', title: 'Step 13: save the updated match',
    flow: [{label: 'Each affected match', steps: ['Unique Mongo events', 'Spark totals', 'Parquet archive', 'Mongo summary']}],
    columns: [
      {heading: 'Totals', lines: ['Latest minute and accepted event count', 'Home/away score, shots, passes and fouls']},
      {heading: 'Storage', lines: ['data/synthetic/simulation_id=<id>/', 'Mongo simulation_summaries', 'Mongo simulation_fixtures and simulation_events']}
    ],
    notes: 'The worker rereads all persisted unique events for each affected simulation, recalculates totals, overwrites its Parquet archive and replaces its summary. A goal is a shot with outcome goal. A completed pass increases attempts and completions. Bounded simulation size makes full recomputation manageable locally.',
    sources: ['football/stream.py: process', 'football/ledger.py']
  },
  {
    section: 'Fictional events', title: 'Recovery can temporarily delay results',
    flow: [{label: 'Recovery', steps: ['Worker interrupted', 'Retry uncommitted batch', 'Reuse unique events', 'Rebuild derived outputs']}],
    columns: [
      {heading: 'What persists', lines: ['Kafka log and Spark checkpoint', 'Accepted Mongo events']},
      {heading: 'What needs care', lines: ['Mongo, Parquet and summary writes are separate.', 'Outputs may disagree while recovery finishes.', 'One worker must own the checkpoint.']}
    ],
    notes: 'The micro-batch succeeds only after its handler finishes, so an interruption can cause reprocessing. Exact duplicates are included in affected simulations to complete interrupted downstream work. Explain eventual consistency as the saved views catching up after processing. Do not claim a cross-store atomic transaction or universal exactly-once delivery.',
    sources: ['football/stream.py: process/main', 'football/ledger.py: accept', 'docs/CONTRACTS.md: Mongo and recovery']
  },
  {
    section: 'Serving and storage', title: 'Step 14: expose results through FastAPI',
    flow: [{label: 'A request', steps: ['HTTP endpoint', 'Mongo query', 'Typed JSON response', 'Dashboard or user']}],
    rows: [
      ['/api/historical/overview', 'Dataset coverage and source checks'],
      ['/api/historical/teams', 'Season summaries and detailed-event statistics'],
      ['/api/historical/teams/{id}/form', 'Recent eligible fixtures and form totals'],
      ['/api/simulations/{id}', 'Current fictional match summary'],
      ['/docs', 'Interactive request explorer']
    ],
    notes: 'Uvicorn serves FastAPI inside the api container. Pydantic checks request parameters and response models. Most metrics come from precomputed views. Recent form and some response fields are calculated from already-published rows at request time. The API does not launch Spark or scan Parquet for a dashboard request. /ready only proves Mongo connectivity.',
    sources: ['football/api.py', 'football/store.py', 'docker-compose.yml: api']
  },
  {
    section: 'Serving and storage', title: 'Step 15: Grafana displays API values',
    flow: [{label: 'Panel refresh', steps: ['Grafana backend', 'Infinity plugin', 'FastAPI endpoint', 'Panel values']}],
    columns: [
      {heading: 'Historical dashboard', lines: ['Season table and selected-team details', 'Player sample, team history and recent form']},
      {heading: 'Synthetic Match Monitor', lines: ['Choose a simulation ID.', 'Watch counters update on five-second refreshes.']}
    ],
    takeaway: 'Grafana uses the Football REST datasource to fetch JSON',
    notes: 'Infinity requests http://api:8000 from inside Compose. Explicit JSON column mappings feed panels and selectors. Grafana does not directly read Mongo or Parquet in this project. Datasources and dashboards load from repository provisioning files. A new simulation may require a selector/page reload after the first processed batch.',
    sources: ['docker/grafana/provisioning/datasources/api.yml', 'docker/grafana/dashboards/historical.json', 'docker/grafana/dashboards/synthetic.json']
  },
  {
    section: 'Serving and storage', title: 'Know where the saved data lives',
    rows: [
      ['Host data/ folder', '/app/data in app/Spark containers', 'Raw files, reports, calibration and Parquet'],
      ['mongo volume', '/data/db', 'Documents, serving views and indexes'],
      ['kafka volume', '/var/lib/kafka/data', 'Kafka message log and broker data'],
      ['stream-state volume', '/state', 'Streaming checkpoint and offsets'],
      ['grafana volume', '/var/lib/grafana', 'Grafana database and settings']
    ],
    takeaway: 'Stopping containers preserves these files and volumes',
    notes: 'A bind mount connects a visible host folder with a container path. A named volume is managed by Docker Desktop. Compose normally prefixes these names with football-analytics_. Explain why a checkpoint differs from an archive: it tracks progress, while the archive holds event records. Deleting volumes is a reset, not a normal startup step.',
    sources: ['docker-compose.yml: x-app/x-spark/volumes', 'football/stream.py: checkpointLocation']
  },
  {
    section: 'Serving and storage', title: 'Docker connects the services',
    columns: [
      {heading: 'From the Windows browser', lines: ['localhost:3000 opens Grafana.', 'localhost:8000 opens FastAPI.', 'Ports can change in .env.']},
      {heading: 'Inside the Compose network', lines: ['api:8000 reaches FastAPI.', 'kafka:9092 reaches Kafka.', 'mongo:27017 reaches MongoDB.']}
    ],
    takeaway: 'Inside a container, localhost refers to that container',
    notes: 'Docker images contain dependencies. Compose defines running services, jobs, their health dependencies, network and mounts. The application and Spark images share Python code. Spark adds PySpark, Java and the Kafka connector. Ports are bound to loopback, so this is a local deployment. Mongo has no host-published port in this Compose file.',
    sources: ['docker-compose.yml', 'docker/Dockerfile', 'docker/Grafana.Dockerfile']
  },
  {
    section: 'Serving and storage', title: 'Explain coverage before comparing numbers',
    columns: [
      {heading: 'Fresh quick setup', lines: ['380 season fixture results', 'Three detailed event/lineup pairs', 'Event/player totals cover that sample']},
      {heading: 'Earlier documented full run', lines: ['380 detailed event/lineup pairs', '1,295,354 source events', 'A separate recorded run, not a startup promise']}
    ],
    takeaway: 'Check the current API overview for actual processed coverage',
    notes: 'FULL_SEASON.md records earlier evidence, not a live check performed for this presentation. Current startup preserves published history. Null event totals mean no observed sample for that team, not zero football activity. Official scores include own goals, whereas shot-goal counts only count Shot events. Do not compare them without that distinction.',
    sources: ['docs/FULL_SEASON.md', 'football/api.py: overview', 'football/batch.py: team_metrics', 'docs/METRICS.md']
  },
  {
    section: 'Startup tutorial', title: 'Prepare Docker Desktop once',
    columns: [
      {heading: 'Before launching', lines: ['Open Docker Desktop.', 'Wait for its Linux engine to be ready.', 'Keep the repository folders together.']},
      {heading: 'First setup needs internet', lines: ['Container images and Python dependencies', 'Java/Spark connector and Grafana plugin', 'Verified small source cache']}
    ],
    takeaway: 'Docker installs the app runtimes inside containers',
    notes: 'No separate local Python, Java, Kafka, Mongo, Spark or Grafana installation is needed for the menu workflow. The initial resource planning estimate is 4 CPU cores, 6–8 GB Docker memory and 8 GB disk, subject to dataset and machine use. Offline historical ingestion still requires the initial runtime and cache downloads. See STARTUP_TUTORIAL.md for prerequisites.',
    sources: ['docker/Dockerfile', 'docker/Grafana.Dockerfile', 'scripts/setup.ps1', 'docs/STARTUP_TUTORIAL.md']
  },
  {
    section: 'Startup tutorial', title: 'Start the app from one menu',
    flow: [{label: 'Your actions', steps: ['Open run.cmd', 'Choose 1: Start', 'Wait for checks', 'Use dashboard tabs']}],
    columns: [
      {heading: 'On first startup', lines: ['Missing images trigger setup and tests.', 'Missing history triggers historical processing.']},
      {heading: 'On later startups', lines: ['The launcher reuses published history.', 'Services resume with their stored data.']}
    ],
    takeaway: 'Start preserves existing historical coverage',
    notes: 'The launcher first starts and checks Mongo/API/Grafana, then asks whether the historical overview exists. For empty history it reuses an existing selection, or prepares a three-match offline selection when absent. It starts the stream after batch work. Setup is explicit after code changes because Start checks image presence, not freshness. The new workflow is control-flow tested; live Docker access was unavailable in the authoring session.',
    sources: ['run.cmd', 'scripts/run.ps1: Start-Football', 'scripts/setup.ps1']
  },
  {
    section: 'Startup tutorial', title: 'Check the historical dashboard',
    rows: [
      ['1', 'Select Real Madrid', 'Look for 38 matches and 90 points.'],
      ['2', 'Check detailed event coverage', 'Explain how many matches support pass/shot totals.'],
      ['3', 'Choose a processed player', 'An uncovered team may have no player options.'],
      ['4', 'Change the date and recent-form window', 'Watch history/form rather than season totals.'],
      ['5', 'Open the API explorer', 'Use Try it out to inspect the JSON response.']
    ],
    notes: 'Default historical dashboard URL is http://localhost:3000/d/liga-history. API explorer is http://localhost:8000/docs. The launcher prints actual mapped URLs, so use those if .env changes ports. The date and form controls do not redefine the full-season table or sampled player totals. Anonymous Grafana viewing is enabled locally.',
    sources: ['docker/grafana/dashboards/historical.json', 'football/api.py', 'scripts/run.ps1: Open-FootballPages']
  },
  {
    section: 'Startup tutorial', title: 'Start a fresh fictional match',
    flow: [{label: 'Live demo', steps: ['Open run.cmd', 'Choose 2: New match', 'Select printed live-* ID', 'Watch count reach 90']}],
    columns: [
      {heading: 'What to expect', lines: ['90 events at up to one per second', 'Spark processing and dashboard refresh delay', 'A final API summary in the console']},
      {heading: 'If the selector is empty', lines: ['Wait for the first processed micro-batch.', 'Reload the page and select the new ID.']}
    ],
    notes: 'The launcher calls live_demo.ps1, which creates a fresh ID, publishes events and waits for the summary count. It does not perform the full replay/three-store acceptance suite. Keep the console open until completion. A 90-event stream is not a full 90-minute match. Use one launcher action at a time.',
    sources: ['scripts/run.ps1: Live', 'scripts/live_demo.ps1', 'football/producer.py']
  },
  {
    section: 'Startup tutorial', title: 'Use the shared IDE run configuration',
    columns: [
      {heading: 'IntelliJ IDEA', lines: ['Finish initial menu startup first.', 'Select Football Analytics - Resume services.', 'Choose your Docker connection and click Run.', 'Use the menu for a new live match or Stop.']},
      {heading: 'Visual Studio Code', lines: ['Open Terminal, then Run Task.', 'Choose Football: Start app.', 'Choose New live match for arriving events.', 'Ctrl+Shift+B runs the default Start task.']}
    ],
    takeaway: 'IDE tasks reuse the same Compose stack and stored data',
    notes: 'The IntelliJ .run XML is a Docker Compose deployment configuration for persistent services. Its connection name is Docker and may need a local selection. It resumes services, without ingestion/tests. The VS Code tasks invoke the full PowerShell launcher. STARTUP_TUTORIAL.md gives an IntelliJ External Tool alternative for full launcher startup. XML and JSON are structurally checked, but an actual IDE/Docker run needs verification in the user’s session.',
    sources: ['.run/Football Analytics.run.xml', '.vscode/tasks.json', 'docs/STARTUP_TUTORIAL.md']
  },
  {
    section: 'Startup tutorial', title: 'Stop, resume and rebuild deliberately',
    rows: [
      ['Stop', 'Menu option 4', 'Stops services and retains data/checkpoints.'],
      ['Resume', 'Menu option 1', 'Reopens the current datasets and dashboards.'],
      ['New live activity', 'Menu option 2', 'Creates an unused simulation ID.'],
      ['Code or dependency changes', 'Menu option 3, then option 1', 'Rebuilds images and runs existing tests.']
    ],
    takeaway: 'Closing a successful launcher window leaves containers running',
    notes: 'The detached containers run independently from the launcher. Docker Desktop must remain running. Use the menu Stop action instead of relying on an IDE stop button. Old simulations retain their final counts. Do not remove volumes for an ordinary repeat demo. Running the old demo.ps1 intentionally selects and processes historical inputs again.',
    sources: ['scripts/run.ps1', 'scripts/stop.ps1', 'scripts/setup.ps1', 'scripts/demo.ps1']
  },
  {
    section: 'Startup tutorial', title: 'Use status and logs to locate a problem',
    rows: [
      ['Docker cannot connect', 'Start the Linux engine', 'Retry once Docker Desktop is ready.'],
      ['Historical data is empty', 'Check overview and recent logs', 'API readiness alone does not prove data exists.'],
      ['Synthetic match is missing', 'Wait, reload and select the new ID', 'The first Spark batch publishes the selector row.'],
      ['topic is Exited (0)', 'Treat this as a completed job', 'It only creates the Kafka topic.'],
      ['Changes do not appear', 'Choose Setup / rebuild', 'An existing image can contain older code.']
    ],
    notes: 'Menu 5 shows docker compose ps -a. Menu 6 prints recent stream/API/Grafana logs. For a failed batch, read its console error first. The launcher never resets data on failure. Port conflicts can be addressed in .env, followed by startup recreation and the printed URLs. Memory pressure calls for smaller samples or more Docker resources, not parallel Spark jobs.',
    sources: ['run.cmd', 'scripts/run.ps1', 'docker-compose.yml', 'docs/STARTUP_TUTORIAL.md']
  },
  {
    section: 'Rehearsal', title: 'Explain one pass from creation to display',
    flow: [
      {label: 'Create and transport', steps: ['Validated pass', 'Kafka record', 'Spark micro-batch', 'Unique Mongo event']},
      {label: 'Calculate and display', steps: ['Spark totals', 'Parquet + summary', 'FastAPI JSON', 'Grafana refresh']}
    ],
    takeaway: 'One completed pass adds one event, one attempt and one completion',
    notes: 'Ask the audience which stage calculates the totals and which stage shows them. Answer: Spark calculates, Grafana shows. Replay the same pass conceptually and ask why the totals do not increase twice. Close the demonstration after the new match reaches 90, then stop through the menu. Credit StatsBomb Open Data and Football-Data.co.uk when sharing data-derived results. Further explanation: DATA_WALKTHROUGH.md and STARTUP_TUTORIAL.md.',
    sources: ['football/producer.py', 'football/ledger.py', 'football/stream.py', 'football/api.py', 'docs/DATA_SOURCES.md']
  }
];
