# Roman — ingestion, Kafka and synthetic generation

## Historical source rehearsal

On 6 December 2026, the verified StatsBomb 11/27 snapshot contained all 380 available fixtures. The quick selection used matches 3825739, 3825848 and 3825895. The season results CSV supplied 380 distinct fixtures and agreed with all 380 StatsBomb dates, participants and full-time scores. For example, both sources give Real Madrid 5–1 Sporting Gijón on 17 January 2016. The three event files contained 9,687 events, including 2,984 passes, 2,265 completions and 76 shots.

Run these in the project directory with Python dependencies installed, or prefix each Python command with `docker compose run --rm jobs`.

```powershell
python -m football.fixture_cache
python -m football.ingest --offline --limit-matches 3
python -m football.audit
python -m football.ingest --limit-matches 3
```

The first command verifies the nine private files or downloads missing fixtures. During first setup it stages each verified StatsBomb member by SHA-256. If setup is interrupted, the next run reuses completed members and publishes the ZIP once all eight are ready. Offline ingestion performs no HTTP. The online rehearsal retried the publisher after one and two seconds and received a socket permission error. It ingested the pinned SP1_15.csv mirror, SHA-256 `67723ba734cb77f5ade1c169e80ab1bface9a7e0e1765b621bbd95a15de6bc3a`. Direct publisher equivalence remains unverified. When the publisher is accessible and the verified mirror is installed, inspect `selection.json` → `csv_comparison` for differing normalized result rows. The publisher lists Primera División for 2015/16. [Football-Data archive](https://www.football-data.co.uk/spainm.php)

The workspace had no football-data.org token. With `FOOTBALL_DATA_API_KEY` in the Compose environment, online ingestion requests finished PD matches for season 2015 and records the result in `selection.json` under `api_status`. An accessible response is saved as raw JSON and reconciled independently. The batch reads the CSV via the selected path in both cases.

The manifest records the original URL, acquisition method, byte length, record count and SHA-256. Completed raw files are reusable after an interruption. Partial files are replaced atomically after validation. Run one ingestion writer at a time. A rerun verifies cached hashes and preserves raw modification times. Use `--full` for all available matches. An offline full run with only the quick fixtures stops at the first missing pair and retains the previous successful selection. Full-season event download was not exercised. The source join report in `data/validation.json` keeps unresolved match IDs, dates, teams, unmapped names and scores. Duplicate candidates are ambiguous. A unique candidate with a differing score is a score conflict.

## Synthetic generation

The producer draws new events from batch weights for passes, shots and committed fouls. A team profile requires three observed matches plus pass and shot samples. Other teams use the pooled league sample, identified in each message. Before batch, the producer labels its configured defaults as uncalibrated. When a lineup is available it samples a player from the acting team's roster. Timing, IDs and draws repeat with the same generator version, simulation ID, seed, calibration and lineup files. Use a fresh simulation ID after upgrading the generator. Replaying a historical ID with a changed payload would trigger the consumer's conflict check.

The shared v1 validator and JSON Schema accept shot outcomes `goal` and `miss`. Emitting `saved`, `off_target` or `blocked` requires a team-approved contract revision and consumer compatibility. A scoring shot is one event. The existing Spark aggregation counts it once toward shots and once toward the acting side's score.

Using the workspace batch calibration, `roman-rehearsal`, seed 7 and 90 events produced 85 passes, four fouls and one shot. All 90 used the pooled three-match sample, and 50 had a roster-backed player. The first event ID was `fa2f93e1-f2e0-5496-9e2d-c04b91d4bd2e`.

## Live demonstration and broker checks

After building the branch images with the README setup script, prepare the historical inputs and run the live segment in PowerShell. Batch startup and the final Spark micro-batch are additional to the publishing window.

```powershell
docker compose run --rm jobs python -m football.ingest --offline --limit-matches 3
docker compose run --rm batch
.\scripts\live_demo.ps1 -Seconds 90 -EventsPerSecond 1
```

The script picks a fresh simulation ID, checks that the API has no summary for that ID, and waits for the Spark-backed REST summary to reach the acknowledged count. Choose 60–120 seconds and 1–5 events per second. KRaft advertises `kafka:9092` to containers and `127.0.0.1:29092` to the host by default. For a host-side Python producer set `KAFKA_BOOTSTRAP_SERVERS` to the advertised host and configured port. The initializer waits for a healthy broker, creates the topic if needed and checks for a leader. Broker auto-creation is disabled. The producer uses the encoded simulation ID as key, all-replica acknowledgments, bounded retries and one in-flight request per connection.

```powershell
docker compose ps -a kafka topic stream
docker compose exec kafka /opt/kafka/bin/kafka-metadata-quorum.sh --bootstrap-server kafka:9092 describe --status
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --describe --topic football.synthetic.events.v1
docker compose exec kafka /opt/kafka/bin/kafka-get-offsets.sh --bootstrap-server kafka:9092 --topic football.synthetic.events.v1
```

During publication, read one new message in another terminal. Compare its printed key to the payload's simulation_id and inspect calibration_source.

```powershell
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server kafka:9092 --topic football.synthetic.events.v1 --property print.key=true --max-messages 1 --timeout-ms 30000
```

## Executed tests

| Command | Observed result |
|---|---|
| `python -m unittest discover -s tests -p test_baseline.py` | 8 passed, including raw-file repair, fixture reconciliation, contract and ledger replay. |
| `python -m unittest discover -s tests -p test_roman.py` | 9 passed. The fixture-setup interruption test reused the completed member on restart. A simulated publisher response and malformed optional API response exercised CSV selection and comparison. Other cases checked truncated-response retry, permanent API denial, interrupted selection recovery, stable and independent sequences, bounded clock, outcomes, roster and calibration choice, invalid settings and keyed acknowledgments using a producer test double. |
| `docker compose --profile jobs config --quiet` | Passed. |
| `docker version` | Docker engine pipe denied access. A separate TCP connection attempt to the configured host Kafka listener also timed out. Live topic state, broker acknowledgments and Spark offsets remain unverified in this checkout. |
| `python -m pytest -q` | The available Python 3.12 runtime lacked pytest and the API test dependencies. The two unittest suites above ran with Pydantic 2.14.1. Setup runs the full suite with the pinned dependencies inside Docker. |
A separate PowerShell check ran live_demo.ps1 with Compose and HTTP test doubles. At 60 seconds and two events per second the script passed 120 events and a 0.5-second interval to the producer, accepted the matching summary and rejected a second run with the existing ID before publication.

### Branch verification on 6 December 2026

With `DATA_DIR` pointing to an empty temporary directory, I ran the offline three-match command above, reran ingestion online and ran the audit. All nine manifest byte lengths and SHA-256 digests matched the files on disk. The audit matched all 380 CSV results and counted 9,687 events. The publisher request exhausted its retries with Windows socket error 10013, so the CSV used in this run came from the pinned mirror. No optional API token was configured.

The topic initializer now checks every reported partition for a leader and retries if the describe command fails. Running its readiness predicate against a healthy partition, a mixed healthy/leaderless topic and a header alone returned exit codes 0, 1 and 1 respectively. The producer now measures its interval between send starts, including acknowledgment time. A slow acknowledgment delays the next event without causing a burst.

The two unittest commands above passed 8 baseline and 10 Roman tests. The new pacing test uses a simulated 250 ms acknowledgment delay and checks three sends at seconds 0, 1 and 2 before a three-second deadline. Using the existing batch calibration, all 90 rehearsal messages round-tripped through the shared event validator. Compose configuration passed. The Docker engine denied access and local Python lacked pytest, so live Kafka-to-Spark delivery and the full pytest suite remain unverified in this run.
