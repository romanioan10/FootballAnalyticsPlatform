# Individual architecture questions

Every member should explain these in their own words and follow one event or fixture through the actual code. Reading this sheet does not establish individual understanding.

| Question | Answer to demonstrate in the repository |
| --- | --- |
| Why two historical sources? | StatsBomb provides detailed events and official fixture metadata; the CSV independently cross-checks match results. Names/date/home-away must map exactly. It supplies no player-level replacement events. |
| What does the lake preserve? | Original raw JSON/CSV plus provenance; curated typed Parquet for repeatable analytics. Synthetic Parquet is a separate archive. Filesystem deployment is local, not HDFS/cloud. |
| Why Spark batch? | Transform and aggregate existing fixtures/events. Show `team_metrics`, chronological `team_history`, source comparison and Parquet read-back. Dashboard calls read Mongo views instead of starting Spark. |
| Why Kafka? | Durable transport between producer and consumer, keyed by simulation ID; inspect topic offsets. Kafka transport offsets are not unique business-event counts after replay. |
| What makes this actual streaming? | `readStream.format('kafka')` feeds Spark `foreachBatch`; a new producer changes persisted simulation state without direct database fixture insertion. |
| What is synthetic? | A seeded generator creates fictional matches using observed/fallback probabilities. It is not a historical replay or live sports feed. Historical collections never include these simulated scores. |
| Why Mongo? | Indexed precomputed season views and changing simulation summaries are retrieved quickly by FastAPI. Raw events, summaries and historical generations have different keys and access patterns. |
| Why IDs and checkpoints? | Exact event retries do not duplicate immutable event rows. Spark commits offsets after downstream work; an interrupted batch can rebuild archive and summary from durable unique events. |
| Is recovery transactional? | No. Mongo events, Parquet and summary can briefly disagree after interruption. Retry repairs them; tests and the three-store smoke check verify the eventual settled result. |
| Does a goal count as two events? | No. A scoring shot is one shot event whose goal outcome also increments the appropriate score. |
| Where do form and points come from? | Official fixture scores, including own goals. Form uses latest eligible matches; cumulative values follow played dates/match IDs. Event sample coverage does not change season results. |
| Why can counts be null? | An unobserved team's event totals are unavailable. A covered team's zero is an observed zero. Missing player attribution is not invented. |
| What does FastAPI add? | Typed responses, bounded filters/limits, readiness, empty/error states and a stable interface for Grafana. API validation does not replace database-level collection validators. |
| Why Infinity and provisioning? | Grafana executes explicit REST/JSONata queries against `api:8000` on the Compose network. File provisioning makes panels/selectors reproducible; localhost belongs to the host browser. |
| Does 5-second refresh prove low latency? | No. It requests the latest published state. Measure producer/worker/API delays separately; stopped production leaves the previous summary visible. |
| What happens after stop/start? | Named volumes preserve Kafka, Mongo and checkpoints; bind-mounted files preserve the lake. A new simulation ID starts a new match. Deleting volumes would be a different, destructive scenario. |
| What is still limited? | Three detailed event fixtures, a single local broker/worker, bounded driver collections and simulation length. No distributed scaling, current publisher equivalence or final grading approval is claimed. |
| What must humans confirm? | Six members versus the brief's 3–5 guidance, joint UX decisions, fresh-machine reproduction, each contribution and final attendance/understanding. |
