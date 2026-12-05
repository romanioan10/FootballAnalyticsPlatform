# Gabi — Batch metrics, Parquet design and historical API

Start with football/batch.py, football/api.py and docs/METRICS.md.

**D3 validation.** Compare Spark team 220 against 28 wins, 6 draws, 4 losses and 90 points. Check null event counts for unobserved teams and read both Parquet tables after a second batch run.

**Bounded follow-up.** Profile partition sizes and add competition tiebreakers with verified source rules.

**Evidence to add.** Commit, command, input ID, expected result and observed result.
