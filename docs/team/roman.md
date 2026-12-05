# Roman — Source ingestion, Kafka and generator calibration

Start with football/ingest.py, football/producer.py and fixtures/checksums.json.

**D3 validation.** On an internet-connected machine fetch the publisher SP1.csv, compare its result rows to the mirror, then archive the manifest. Verify the Kafka key and the rate source on an actual message.

**Bounded follow-up.** Evaluate whether an entitled football-data.org account can access 2015/16. Measure team rate stability with a larger event sample.

**Evidence to add.** Commit, command, input ID, expected result and observed result.
