# Team contribution entrypoints

The shared v1 contract is in CONTRACTS.md. Each owner records their rehearsal input, observation and remaining issue in their own note.

## Gabi — Batch metrics, Parquet design and historical API

Compare Spark team 220 against 28 wins, 6 draws, 4 losses and 90 points. Check null event counts for unobserved teams and read both Parquet tables after a second batch run. [Contribution note](team/gabi.md)

## Tudor — Streaming reliability and recovery

Run the seed-7 demo, restart the worker and replay the prefix. Record 91 unique events and compare the Mongo and Parquet totals. Inject an invalid outcome and inspect simulation_quarantine. [Contribution note](team/tudor.md)

## Roman — Source ingestion, Kafka and generator calibration

On an internet-connected machine fetch the publisher SP1.csv, compare its result rows to the mirror, then archive the manifest. Verify the Kafka key and the rate source on an actual message. [Contribution note](team/roman.md)

## Yasmine — Grafana provisioning, usability and comparisons

Capture both provisioned dashboards and Query Inspector results. Confirm a fresh simulation appears after reload and its event count changes on two refreshes. [Contribution note](team/yasmine.md)

## Maria — Coverage, validation and source quality

Compare both CSV score columns for match 3825739, inspect the 380 exact joins and check a sample of completed passes against original events. [Contribution note](team/maria.md)

## Petri — Requirements traceability, UX tests and live demonstration

Rehearse from a fresh checkout, record the exact build and smoke results and reconcile the lecturer's team-size rule. Time the 5–8 minute walkthrough. [Contribution note](team/petri.md)
