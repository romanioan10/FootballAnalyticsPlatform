# Maria — Coverage, validation and source quality

Branch `feature/d3-maria`, based on `6463602`; executed 2026-12-12. This records agent-executed work requested by Gabi, not a claim that Maria personally reviewed it.

Implemented `football.quality`, a read-only source review with separate JSON/Markdown reports and optional comparison to the active Mongo generation. Existing ingestion, batch, event and API contracts remain unchanged. See [Data sources and quality rules](../DATA_SOURCES.md).

| Executed check | Result |
| --- | --- |
| `python -m pytest -q tests/test_quality.py` in the pinned app image with the source checkout mounted read-only | 14 passed in 28.77 s. Real pinned source bytes plus deliberate corruptions exercise duplicate IDs, missing pass/team fields, invalid participants/minutes/outcomes, bad dates/scores/seasons, duplicate CSV, malformed JSON, absent lineups, manifest path confinement and disagreeing Mongo results. Mutations use temporary data lakes, never the demo sources. |
| `python -m football.quality --data-dir /review/data --compare-mongo` in the app image on the Compose network | PASS, zero errors, four warnings. 380 fixtures, 20 teams, 380 exact CSV joins; 9,687 valid events, 76 shots, 2,984 attempts, 2,265 completions; all nine source manifest entries verified. |
| Independent source-to-Mongo recount | All 20 team views and overview counts matched generation `7d13e6b936c8d43de6ae6d8776e5b2d26c207c7083aac1a376dcdf7e47797e9d`; no differing metrics. Team 220: 38 played, 28/6/4 W/D/L, 90 points, 110/34 goals. |

The first test run exposed a null-handling bug in the new review code for unobserved teams; it was corrected before the passing rerun. Missing attribution is explicit: 40 events have no player. Completed-pass examples in `data/quality_report.json` identify original match/event IDs and the missing-outcome convention for manual spot checks. Fixture goals are authoritative; this sample had no own-goal records or shot/fixture goal discrepancies.

Remaining warnings: the preserved CSV is a mirror, detailed events cover only three matches, 40 events have no player, and no authenticated API response is present. Current publisher equivalence, larger event coverage and memory/throughput remain unverified. Raw files were not deleted or changed. Human source review remains open; nothing was pushed.

Gabi's later larger-sample run supersedes the active three-match coverage/publisher-access limits above: twenty pairs and 67,707 events passed quality with zero errors; all 380 parsed direct publisher/mirror result rows matched despite different byte hashes. Attribution (266 events), 20/380 coverage and absent optional API remain explicit warnings. See ../LARGER_SAMPLE.md for dated evidence; this is agent execution, not Maria's personal review.
