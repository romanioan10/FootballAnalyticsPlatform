// Rebuild the committed, automatically provisioned dashboards: node scripts/build_dashboards.cjs
const fs = require('node:fs');
const path = require('node:path');
const ds = { type: 'yesoreyeram-infinity-datasource', uid: 'football-rest' };
const base = 'http://api:8000';
const col = (selector, text = selector, type = 'number') => ({ selector, text, type });
const name = col('name', 'Team', 'string');
function query(url, columns, root_selector = '') {
  return { refId: 'A', type: 'json', source: 'url', format: 'table', parser: 'backend',
    url: base + url, url_options: { method: 'GET' }, root_selector, columns, filters: [] };
}
function panel(id, title, type, pos, target, description = '') {
  return { id, title, type, description, datasource: ds,
    gridPos: { x: pos[0], y: pos[1], w: pos[2], h: pos[3] }, targets: [target],
    fieldConfig: { defaults: { unit: 'none', decimals: 0, noValue: 'Not available' }, overrides: [] },
    ...(type === 'table' ? { transformations: [{ id: 'organize', options: {
      indexByName: Object.fromEntries(target.columns.map((c, i) => [c.text, i])) } }] } : {}),
    options: type === 'stat' ? { reduceOptions: { calcs: ['lastNotNull'], fields: '', values: false },
      colorMode: 'none', graphMode: 'none', textMode: 'auto', orientation: 'horizontal' }
      : type === 'barchart' ? { orientation: 'horizontal', showValue: 'always',
        legend: { showLegend: false }, xField: 'Team' }
        : { showHeader: true, cellHeight: 'sm' } };
}
function note(id, title, y, content) {
  return { id, title, type: 'text', gridPos: { x: 0, y, w: 24, h: 4 }, options: { mode: 'markdown', content } };
}
function variable(name, label, target, extra = {}) {
  return { name, label, type: 'query', datasource: ds, refresh: 1, multi: false,
    includeAll: false, query: { refId: 'variable', queryType: 'infinity', infinityQuery: target },
    options: [], current: {}, ...extra };
}
function dashboard(uid, title, variables, panels, refresh = '') {
  return { uid, title, description: 'Deliverable 3 | FastAPI REST views | StatsBomb 11/27',
    schemaVersion: 39, version: 5, editable: false, timezone: 'browser', tags: ['football', 'D3'],
    refresh, time: { from: 'now-1h', to: 'now' },
    timepicker: { hidden: true, refresh_intervals: ['5s', '10s', '30s', '1m'] },
    links: [{ title: 'Historical La Liga', url: '/d/liga-history', type: 'link' },
      { title: 'SYNTHETIC monitor', url: '/d/fictional-match', type: 'link' }],
    templating: { list: variables }, panels };
}
const teams = '/api/historical/teams?limit=500';
// $append normalizes zero/one/many rows without creating nested arrays in Infinity 4.1.8.
const selectedTeam = "$append($[$string(team_id) = '${team_id}'], [])";
const resultCols = [name, col('matches_played', 'Played'), col('wins', 'W'), col('draws', 'D'),
  col('losses', 'L'), col('goals_for', 'GF'), col('goals_against', 'GA'),
  col('goal_difference', 'GD'), col('points', 'Points')];
const sampleCols = [name, col('event_matches', 'Covered matches'), col('shots', 'Shots'),
  col('pass_attempts', 'Attempted passes'), col('completed_passes', 'Completed passes'),
  col('pass_completion_pct', 'Pass completion')];
const history = dashboard('liga-history', 'Historical La Liga 2015/16', [
  variable('team_id', 'Team (history, form and player panels)', query(teams,
    [col('name', '__text', 'string'), col('team_id', '__value', 'string')]),
    { current: { text: 'Real Madrid', value: '220' }, sort: 1 }),
  { name: 'as_of', label: 'Through date (YYYY-MM-DD, inclusive)', type: 'textbox',
    query: '2016-06-01', current: { text: '2016-06-01', value: '2016-06-01' }, options: [] },
  { name: 'form_window', label: 'Recent form: last N matches', type: 'custom', query: '1,3,5,10',
    current: { text: '5', value: '5' }, options: [1, 3, 5, 10].map(n =>
      ({ text: String(n), value: String(n), selected: n === 5 })), multi: false, includeAll: false },
], [
  note(1, 'Historical sources and coverage', 0,
    '**REAL HISTORICAL DATA — La Liga 2015/16.** Season results use StatsBomb fixtures, cross-checked with Football-Data.co.uk. Event/player metrics cover only processed fixtures; unequal coverage makes raw totals unsuitable as full-season rankings. **Not available** means unobserved, never zero.\n\nThe selector filters the team detail and player panels; league comparisons stay visible. Points ties use team ID, not official head-to-head tiebreakers. If empty, run ingestion and batch, then reload. Credits: StatsBomb Open Data / Football-Data.co.uk.'),
  panel(2, 'Season and processed-sample KPIs', 'stat', [0, 4, 24, 4], query('/api/historical/overview',
    [col('metadata_matches', 'Season fixtures'), col('league_goals', 'Season goals'),
      col('selected_matches', 'Event fixtures covered'), col('events', 'Sample events')],
    "$type($) = 'object' ? [$] : []"),
    'Fixtures/goals cover the season; event fixtures and events cover only the processed sample. Missing batch data is not zero.'),
  panel(3, 'Season results | points order (ties by team ID)', 'table', [0, 34, 24, 10], query(teams, resultCols)),
  panel(4, 'Selected team | season results', 'table', [0, 44, 12, 5], query(teams, resultCols, selectedTeam)),
  panel(5, 'Selected team | event-sample coverage', 'table', [12, 44, 12, 5], query(teams, sampleCols, selectedTeam)),
  panel(6, 'Top teams by shots | covered fixtures only', 'barchart', [0, 49, 12, 9],
    query(teams, [name, col('shots', 'Shots')], '$append($[event_matches > 0]^(>shots, <team_id)[[0..9]], [])'),
    'Top 10 observed teams; raw shots from unequal sample coverage. Unobserved teams excluded.'),
  panel(7, 'Top teams by pass completion | covered fixtures only', 'barchart', [12, 49, 12, 9],
    query(teams, [name, col('pass_completion_pct', 'Pass completion')],
      '$append($[pass_attempts > 0]^(>pass_completion_pct, <team_id)[[0..9]], [])'),
    'Completed / attempted passes x 100. Only teams with observed attempts; coverage differs by team.'),
  panel(8, 'Selected team | top completed passers (sample)', 'table', [0, 58, 12, 9],
    query('/api/historical/players?team_id=${team_id}&sort=completed_passes&limit=10',
      [col('name', 'Player', 'string'), col('player_id', 'Player ID'), col('completed_passes', 'Completed passes'),
        col('pass_attempts', 'Attempted passes'), col('shots', 'Shots')]),
    'No rows means this team has no processed player events. Names may be missing; use Player ID.'),
  panel(9, 'Selected team | top shooters (sample)', 'table', [12, 58, 12, 9],
    query('/api/historical/players?team_id=${team_id}&sort=shots&limit=10',
      [col('name', 'Player', 'string'), col('player_id', 'Player ID'), col('shots', 'Shots'),
        col('completed_passes', 'Completed passes')]), 'Shots include goals. Processed sample only.'),
  panel(10, 'Selected team | recent form (oldest to newest)', 'table', [0, 8, 24, 5],
    query('/api/historical/teams/${team_id}/form?window=${form_window}&as_of=${as_of}',
      [name, col('form', 'Form', 'string'), col('matches_played', 'Played'), col('wins', 'W'),
        col('draws', 'D'), col('losses', 'L'), col('points', 'Points'), col('goals_for', 'GF'),
        col('goals_against', 'GA'), col('goal_difference', 'GD')], "$type($) = 'object' ? [$] : []"),
    'Official fixture results through the inclusive date, last N played matches. W/D/L runs oldest to newest. Before the first fixture: Played = 0 and Form is blank. Invalid dates show an API error. Season/sample panels below retain their full-season scope.'),
  panel(11, 'Selected team | match history through date', 'table', [0, 22, 24, 12],
    query('/api/historical/teams/${team_id}/matches?as_of=${as_of}&limit=500',
      [col('date', 'Date', 'string'), col('opponent', 'Opponent', 'string'), col('venue', 'Venue', 'string'),
        col('goals_for', 'GF'), col('goals_against', 'GA'), col('result', 'Result', 'string'),
        col('points', 'Points'), col('cumulative_points', 'Season points'), col('match_id', 'Match ID')]),
    'Chronological official results (date, then match ID), including all fixtures regardless of detailed event coverage. An early cutoff can correctly return no matches.'),
  panel(12, 'Selected team | cumulative season points and goals', 'timeseries', [0, 13, 24, 9],
    query('/api/historical/teams/${team_id}/matches?as_of=${as_of}&limit=500',
      [col('date', 'Date', 'timestamp'), col('cumulative_points', 'Points'),
        col('cumulative_goals_for', 'Goals for'), col('cumulative_goals_against', 'Goals against')],
      '$append($.{"date": date & "T00:00:00Z", "cumulative_points": cumulative_points, "cumulative_goals_for": cumulative_goals_for, "cumulative_goals_against": cumulative_goals_against}, [])'),
    'Cumulative official fixture totals through the selected date, plotted at UTC midnight. The chart uses the 2015/16 season range; it does not use the current wall clock.'),
]);
history.time = { from: '2015-08-01T00:00:00Z', to: '2016-06-01T00:00:00Z' };
const timeline = history.panels.find(p => p.id === 12);
timeline.options = { legend: { displayMode: 'list', placement: 'bottom' }, tooltip: { mode: 'multi' } };
timeline.fieldConfig.defaults.custom = { drawStyle: 'line', lineInterpolation: 'stepAfter',
  lineWidth: 2, fillOpacity: 0, showPoints: 'always', pointSize: 4, spanNulls: false };
for (const p of history.panels.filter(p => [5, 7].includes(p.id))) {
  p.fieldConfig.overrides.push({ matcher: { id: 'byName', options: 'Pass completion' },
    properties: [{ id: 'unit', value: 'percent' }, { id: 'decimals', value: 1 },
      { id: 'min', value: 0 }, { id: 'max', value: 100 }] });
}
const simulationUrl = '/api/simulations?simulation_id=${simulation_id}';
// The list route returns [] for an absent selection. Guard against an empty URL parameter returning all matches.
const selectedSimulation = "$append($[simulation_id = '${simulation_id}'], [])";
const simQuery = columns => query(simulationUrl, columns, selectedSimulation);
const synthetic = dashboard('fictional-match', 'Synthetic Match Monitor', [
  variable('simulation_id', 'SYNTHETIC simulation ID', query('/api/metadata',
    [col('simulation_id', 'simulation_id', 'string')]), { sort: 1 }),
  ...['home', 'away'].map(side => variable(`${side}_team_id`, `${side} team ID`,
    simQuery([col(`${side}_team_id`, `${side}_team_id`, 'string')]), { hide: 2 })),
], [
  note(1, 'SYNTHETIC / SIMULATED — never official results', 0,
    '**Fictional match generated for the Kafka → Spark → MongoDB demonstration.** Select a simulation above. Panels refresh every **5 seconds**, after Spark publishes a batch; match minute is a simulated clock.\n\n**No data?** Before the first simulation this is expected. Start the stream and producer, wait for the first batch, then **reload this page** to discover new IDs. Team names require the historical batch. Totals below combine both teams; the API does not expose per-team shot/pass/foul totals. A stopped producer leaves the last published values visible.'),
  panel(2, 'SYNTHETIC | home team', 'table', [0, 4, 6, 5], query(teams,
    [name, col('team_id', 'Team ID')], "$append($[$string(team_id) = '${home_team_id}'], [])"),
    'Historical name lookup for the simulated participant. No name before the historical batch; IDs remain in match details.'),
  panel(3, 'SYNTHETIC | home goals / away goals', 'stat', [6, 4, 12, 5],
    simQuery([col('home_score', 'Home goals'), col('away_score', 'Away goals')])),
  panel(4, 'SYNTHETIC | away team', 'table', [18, 4, 6, 5], query(teams,
    [name, col('team_id', 'Team ID')], "$append($[$string(team_id) = '${away_team_id}'], [])"),
    'Name lookup uses the same published historical team list as the home panel.'),
  panel(5, 'SYNTHETIC | match minute', 'stat', [0, 9, 8, 4], simQuery([col('minute', 'Simulated minute')]),
    'Maximum accepted match minute (0–90), not elapsed wall-clock time.'),
  panel(6, 'SYNTHETIC | processed events', 'stat', [8, 9, 8, 4], simQuery([col('events', 'Unique processed events')]),
    'Wait for Spark micro-batches. Retried events must not increase this count.'),
  panel(7, 'SYNTHETIC | shots and fouls (both teams)', 'stat', [16, 9, 8, 4],
    simQuery([col('shots', 'Shots'), col('fouls', 'Fouls')])),
  panel(8, 'SYNTHETIC | passes (both teams)', 'stat', [0, 13, 12, 5],
    simQuery([col('completed_passes', 'Completed passes'), col('pass_attempts', 'Attempted passes')])),
  panel(9, 'SYNTHETIC | selected record and participant IDs', 'table', [12, 13, 12, 5],
    simQuery([col('simulation_id', 'Simulation ID', 'string'), col('home_team_id', 'Home team ID'),
      col('away_team_id', 'Away team ID'), col('minute', 'Simulated minute')]),
    'Compare this exact simulation ID with /api/simulations/{simulation_id}. No cumulative trend is inferred from paginated events.'),
], '5s');
for (const [file, value] of [['historical', history], ['synthetic', synthetic]]) {
  fs.writeFileSync(path.join(__dirname, `../docker/grafana/dashboards/${file}.json`), JSON.stringify(value, null, 2) + '\n');
}
