# Metric definitions

| Metric | Unit and derivation |
|---|---|
| Matches played, W/D/L | Fixture counts per team over complete StatsBomb season metadata. Each fixture contributes one row per participant. Compare official full-time goals from that participant's perspective. |
| Goals for/against, goal difference, points | Sum full-time StatsBomb fixture scores, cross-checked against the Football-Data CSV. Goal difference is goals for minus goals against. Award 3 per win, 1 per draw and 0 per loss. Competition-specific tiebreakers remain D4 work. |
| Join coverage | Exactly one SP1 result agrees on date, mapped home team, mapped away team and final score. Missing, ambiguous and score_conflict records appear in the validation report. |
| Event matches | Distinct processed match IDs for that team. Quick-mode rate denominators cover these fixtures only. Zero indicates the team has no observed event sample. |
| Shots | Count StatsBomb Shot records. Season goals use official fixture scores, which include own goals. Calibration counts goals attributed to Shot events. |
| Pass attempts / completions | Count Pass events. The StatsBomb specification defines a missing pass.outcome as completed. A missing pass object is a data error. |
| Pass completion percentage | 100 × completed / attempted. Null for zero attempts or unobserved teams. Event counts are null for unobserved teams and may be zero for observed teams. |
| Player comparisons | Pass and shot totals for each player/team across covered match events. Events without player attribution remain in team totals. |
| Team match history | Two perspectives per official fixture. Opponent, home/away venue and goals come from fixture metadata; W/D/L and 3/1/0 points use the selected team's full-time score. Own goals are already included in official scores. No event-sample estimates are used. |
| Cumulative team statistics | Running sums of points, goals for/against and goal difference, ordered by actual fixture date then match ID. Match number starts at 1 per team. Final values must equal the existing season summary. |
| Recent team form | Latest N fixtures on or before optional inclusive `as_of`; default N=5, permitted 1–10. Results and selected matches display oldest to newest. Totals cover only these selected matches. Fewer available fixtures give a shorter form; no fixtures give an empty string and zero totals. |
| Fictional score and totals | A shot whose outcome is goal contributes one shot and one goal for its acting side. Each pass or foul contributes once. Completed passes count the completed subset. Current minute is the maximum accepted minute. |
| Generator rates | Weights are observed counts of Pass, Shot and Foul Committed. Success probabilities are completions/attempts and Shot goals/shots. Teams with at least three observed matches plus pass and shot samples use team rates. Others use the pooled event sample. Before batch, explicitly marked fallback rates apply. |

[StatsBomb specification, pass outcome on p. 28](https://github.com/hudl/open-data/blob/master/doc/StatsBomb%20Open%20Data%20Specification%20v1.1.pdf)
