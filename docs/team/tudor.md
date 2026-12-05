# Tudor — Streaming reliability and recovery

Start with football/stream.py and scripts/smoke_test.ps1.

**D3 validation.** Run the seed-7 demo, restart the worker and replay the prefix. Record 91 unique events and compare the Mongo and Parquet totals. Inject an invalid outcome and inspect simulation_quarantine.

**Bounded follow-up.** Exercise a crash between Mongo and archive writes and measure recovery latency.

**Evidence to add.** Commit, command, input ID, expected result and observed result.
