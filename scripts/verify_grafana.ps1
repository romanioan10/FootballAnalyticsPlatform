param(
    [switch]$StaticOnly,
    [string]$SimulationId,
    [string]$ApiUrl,
    [string]$GrafanaUrl,
    [switch]$ObserveRefresh
)
. "$PSScriptRoot/common.ps1"

function Assert($Condition, [string]$Message) {
    if (!$Condition) { throw $Message }
}
$plugin = 'yesoreyeram-infinity-datasource'
$dashboards = @('historical', 'synthetic') | ForEach-Object {
    Get-Content -Raw -Encoding UTF8 "docker/grafana/dashboards/$_.json" | ConvertFrom-Json
}
foreach ($dash in $dashboards) {
    $names = @($dash.templating.list.name)
    Assert (@($dash.panels.id | Sort-Object -Unique).Count -eq $dash.panels.Count) "Duplicate panel IDs: $($dash.uid)"
    $targets = @($dash.panels | Where-Object type -ne 'text' | ForEach-Object { $_.targets }) + @($dash.templating.list | Where-Object type -eq 'query' | ForEach-Object { $_.query.infinityQuery })
    foreach ($q in $targets) {
        Assert ($q.parser -eq 'backend' -and $q.type -eq 'json' -and $q.source -eq 'url') 'Expected backend REST JSON query'
        Assert ($q.url.StartsWith('http://api:8000/api/')) "Container URL must use api:8000: $($q.url)"
        Assert ($q.columns.Count -gt 0) "Missing explicit response columns: $($q.url)"
        Assert ($q.root_selector -notmatch '^\[\$\[') 'Nested JSONata row wrappers yield empty frames in Infinity 4.1.8; use $append(..., [])'
        foreach ($match in [regex]::Matches(($q | ConvertTo-Json -Depth 20), '\$\{([^}:]+)(?::[^}]+)?\}')) {
            Assert ($names -contains $match.Groups[1].Value) "Unbound variable: $match"
        }
    }
    foreach ($p in $dash.panels | Where-Object type -ne 'text') {
        Assert ($p.datasource.uid -eq 'football-rest' -and $p.datasource.type -eq $plugin) 'Wrong panel datasource'
        Assert ($p.gridPos.x + $p.gridPos.w -le 24) 'Panel exceeds grid width'
        Assert ($p.fieldConfig.defaults.unit -eq 'none') 'Counts and IDs must retain exact values; use field overrides for percentages'
    }
    for ($i = 0; $i -lt $dash.panels.Count; $i++) {
        for ($j = $i + 1; $j -lt $dash.panels.Count; $j++) {
            $a = $dash.panels[$i].gridPos; $b = $dash.panels[$j].gridPos
            Assert (!(($a.x -lt $b.x + $b.w) -and ($b.x -lt $a.x + $a.w) -and
                ($a.y -lt $b.y + $b.h) -and ($b.y -lt $a.y + $a.h))) 'Overlapping panels'
        }
    }
    Write-Output "STATIC OK: $($dash.uid), $($dash.panels.Count) panels, $($names.Count) variables"
}
Assert ($dashboards[1].refresh -eq '5s') 'Synthetic refresh must be 5s'
$provision = Get-Content -Raw docker/grafana/provisioning/datasources/api.yml
Assert ($provision -match 'url: http://api:8000' -and $provision -match 'allowedHosts:' -and $provision -notmatch 'localhost') 'Invalid datasource host/allowlist'
if ($StaticOnly) { return }
Assert ($SimulationId -match '^[A-Za-z0-9_-]{1,64}$') 'Supply -SimulationId for a processed simulation'
if (!$ApiUrl) { $ApiUrl = Get-LocalUrl api 8000 }
if (!$GrafanaUrl) { $GrafanaUrl = Get-LocalUrl grafana 3000 }
Assert ((Invoke-RestMethod "$ApiUrl/ready").status -eq 'ready') 'FastAPI not ready'
Assert ((Invoke-RestMethod "$GrafanaUrl/api/health").database -eq 'ok') 'Grafana not ready'
$installed = Invoke-RestMethod "$GrafanaUrl/api/plugins/$plugin/settings"
Assert ($installed.info.version -eq '4.1.8') "Expected installed Infinity 4.1.8, got $($installed.info.version)"
$source = Invoke-RestMethod "$GrafanaUrl/api/datasources/uid/football-rest"
Assert ($source.type -eq $plugin -and $source.url -eq 'http://api:8000' -and $source.access -eq 'proxy') 'Wrong live datasource provisioning'
Assert ($source.jsonData.allowedHosts -contains 'http://api:8000') 'Missing live allowed host'
$health = Invoke-RestMethod "$GrafanaUrl/api/datasources/uid/football-rest/health"
Assert ($health.status -eq 'OK') "Infinity health failed: $($health.message)"

function Expand-Query($Query, $Variables) {
    $rendered = $Query | ConvertTo-Json -Depth 30
    foreach ($key in $Variables.Keys) { $rendered = $rendered.Replace(('${' + $key + '}'), [string]$Variables[$key]) }
    Assert ($rendered -notmatch '\$\{') 'Unresolved query variable'
    return ($rendered | ConvertFrom-Json)
}
function Query-Infinity($Query, $Variables) {
    $target = Expand-Query $Query $Variables
    $target | Add-Member datasource @{ uid = 'football-rest'; type = $plugin } -Force
    $body = @{ queries = @($target); from = 'now-1h'; to = 'now' } | ConvertTo-Json -Depth 30
    $response = Invoke-RestMethod "$GrafanaUrl/api/ds/query" -Method Post -ContentType 'application/json' -Body $body
    $result = $response.results.A
    Assert (!$result.error) "Infinity error for $($target.url): $($result.error)"
    $rows = @()
    foreach ($frame in $result.frames) {
        if (!$frame.data.values -or !$frame.schema.fields) { continue }
        for ($i = 0; $i -lt $frame.data.values[0].Count; $i++) {
            $row = @{}
            for ($f = 0; $f -lt $frame.schema.fields.Count; $f++) {
                $row[$frame.schema.fields[$f].name] = $frame.data.values[$f][$i]
            }
            $rows += $row
        }
    }
    return $rows
}
function Compare-Rows($Actual, $Expected, $Columns, $Context) {
    Assert ($Actual.Count -eq $Expected.Count) "$Context row count: $($Actual.Count) vs REST $($Expected.Count)"
    for ($i = 0; $i -lt $Expected.Count; $i++) {
        foreach ($c in $Columns) {
            $wanted = $Expected[$i].($c.selector)
            $got = $Actual[$i][$c.text]
            if ($null -eq $wanted) { Assert ($null -eq $got) "$Context must preserve null for $($c.selector)" }
            elseif ($c.type -eq 'number') {
                Assert ($null -ne $got -and [math]::Abs([double]$got - [double]$wanted) -lt 0.00001) "$Context $($c.selector): $got vs REST $wanted"
            } elseif ($c.type -eq 'timestamp') {
                $epoch = ([DateTimeOffset]::ParseExact([string]$wanted, 'yyyy-MM-dd',
                    [Globalization.CultureInfo]::InvariantCulture,
                    [Globalization.DateTimeStyles]::AssumeUniversal)).ToUnixTimeMilliseconds()
                Assert ($null -ne $got -and [long]$got -eq $epoch) "$Context timestamp: $got vs UTC $wanted"
            } else { Assert ([string]$got -ceq [string]$wanted) "$Context $($c.selector): $got vs REST $wanted" }
        }
    }
}
function Player-Options($Players) {
    $label = if ($Players.Count -gt 0) { 'Choose a player' } else { 'No processed players for this team' }
    [pscustomobject]@{__text=$label; __value='none'}
    foreach ($row in $Players) {
        $name = if ($row.name) { $row.name } else { 'Unknown name' }
        [pscustomobject]@{__text=($name + ' (#' + $row.player_id + ')'); __value=[string]$row.player_id}
    }
}
function Player-Stats($Players) {
    foreach ($row in $Players) {
        $result = $row | Select-Object *
        $pct = if ($row.pass_attempts -gt 0) { 100.0 * $row.completed_passes / $row.pass_attempts } else { $null }
        $result | Add-Member pass_completion_pct $pct
        $result
    }
}
$teams = Invoke-RestMethod "$ApiUrl/api/historical/teams?limit=500"
$teams = @($teams)
$overview = Invoke-RestMethod "$ApiUrl/api/historical/overview"
$simulation = Invoke-RestMethod "$ApiUrl/api/simulations/$SimulationId"
$samplePlayers = Invoke-RestMethod "$ApiUrl/api/historical/players?team_id=220&limit=500"
Assert ($samplePlayers.Count -ge 2) 'Need two observed Real Madrid players for selector verification'
$vars = @{ simulation_id = $SimulationId; team_id = '220'; as_of = '2016-06-01'; form_window = '5';
    player_id = [string]$samplePlayers[0].player_id;
    home_team_id = [string]$simulation.home_team_id; away_team_id = [string]$simulation.away_team_id }
$known = Invoke-RestMethod "$ApiUrl/api/historical/teams/220"
Assert ($known.matches_played -eq 38 -and $known.wins -eq 28 -and $known.draws -eq 6 -and $known.losses -eq 4 -and $known.points -eq 90) 'Real Madrid historical reference failed'
foreach ($disk in $dashboards) {
    $live = (Invoke-RestMethod "$GrafanaUrl/api/dashboards/uid/$($disk.uid)").dashboard
    Assert ($live.title -eq $disk.title -and $live.panels.Count -eq $disk.panels.Count) 'Provisioned dashboard differs from disk'
    foreach ($v in $live.templating.list | Where-Object type -eq 'query') {
        $rows = @(Query-Infinity $v.query.infinityQuery $vars)
        if ($v.name -eq 'team_id') {
            Assert (@($rows | Where-Object { $_.__value -eq '220' -and $_.__text -eq 'Real Madrid' }).Count -eq 1) 'Team variable text/value mapping failed'
        } elseif ($v.name -eq 'player_id') {
            Assert ($v.allowCustomValue -eq $false) 'Player selector must use actual options, not custom IDs'
            Compare-Rows $rows @(Player-Options $samplePlayers) $v.query.infinityQuery.columns 'Player selector labels/IDs'
        } elseif ($v.name -eq 'simulation_id') {
            Assert (@($rows | Where-Object { $_.simulation_id -eq $SimulationId }).Count -eq 1) 'Simulation absent from selector (500-row cap)'
        } else {
            Assert ($rows.Count -eq 1 -and $rows[0][$v.name] -eq $vars[$v.name]) 'Participant variable disagrees with selected REST record'
        }
    }
    foreach ($p in $live.panels | Where-Object type -ne 'text') {
        $q = $p.targets[0]
        $expected = @()
        if ($disk.uid -eq 'liga-history') {
            switch ($p.id) {
                { $_ -in 2,14,15,16 } { $expected = @($overview) }
                3 { $expected = $teams }
                { $_ -in 4,5 } { $expected = @($teams | Where-Object team_id -eq 220) }
                6 { $expected = @($teams | Where-Object event_matches -gt 0 | Sort-Object @{Expression='shots';Descending=$true},team_id | Select-Object -First 10) }
                7 { $expected = @($teams | Where-Object pass_attempts -gt 0 | Sort-Object @{Expression='pass_completion_pct';Descending=$true},team_id | Select-Object -First 10) }
                { $_ -in 8,9,10,11,12 } {
                    $url = (Expand-Query $q $vars).url.Replace('http://api:8000', $ApiUrl)
                    $expected = Invoke-RestMethod $url
                    $expected = @($expected)
                }
                13 { $expected = @(Player-Stats @($samplePlayers | Where-Object player_id -eq $vars.player_id)) }
            }
        } else {
            if ($p.id -eq 2) { $expected = @($teams | Where-Object team_id -eq $simulation.home_team_id) }
            elseif ($p.id -eq 4) { $expected = @($teams | Where-Object team_id -eq $simulation.away_team_id) }
            else {
                # Bound each comparison to its own REST snapshot during an active stream.
                $current = Invoke-RestMethod "$ApiUrl/api/simulations/$SimulationId"
                $expected = @($current)
            }
        }
        $actual = @(Query-Infinity $q $vars)
        try { Compare-Rows $actual $expected $q.columns "$($disk.uid)/$($p.id)" }
        catch {
            if ($disk.uid -ne 'fictional-match' -or $p.id -in 2,4) { throw }
            # A Spark publication can occur between the REST read and the panel query.
            $current = Invoke-RestMethod "$ApiUrl/api/simulations/$SimulationId"
            Compare-Rows $actual @($current) $q.columns "$($disk.uid)/$($p.id)"
        }
        Write-Output "LIVE OK: $($disk.uid)/$($p.id) $($p.title): $($actual.Count) rows agree with REST"
    }
}
# Exercise a second team to catch fixed/unapplied filters, including an unobserved team when present.
$other = $teams | Where-Object { $_.event_matches -eq 0 } | Select-Object -First 1
if (!$other) { $other = $teams | Where-Object team_id -ne 220 | Select-Object -First 1 }
$vars.team_id = [string]$other.team_id
foreach ($p in $dashboards[0].panels | Where-Object { $_.id -in 4,5,8,9,10,11,12 }) {
    $expected = @($other)
    if ($p.id -in 8,9,10,11,12) {
        $expected = Invoke-RestMethod ((Expand-Query $p.targets[0] $vars).url.Replace('http://api:8000', $ApiUrl))
        $expected = @($expected)
    }
    Compare-Rows @(Query-Infinity $p.targets[0] $vars) $expected $p.targets[0].columns "Second team $($other.team_id)/$($p.id)"
}
# Verify an inclusive mid-season cutoff, short and long windows, and a pre-season empty state.
$vars.team_id = '220'
foreach ($case in @(@{ date='2016-01-17'; window='1' }, @{ date='2016-01-17'; window='10' },
                    @{ date='2015-01-01'; window='5' })) {
    $vars.as_of = $case.date; $vars.form_window = $case.window
    foreach ($p in $dashboards[0].panels | Where-Object { $_.id -in 10,11,12 }) {
        $url = (Expand-Query $p.targets[0] $vars).url.Replace('http://api:8000', $ApiUrl)
        $expected = Invoke-RestMethod $url
        Compare-Rows @(Query-Infinity $p.targets[0] $vars) @($expected) $p.targets[0].columns "History cutoff $($case.date)/$($p.id)"
    }
}
Write-Output 'LIVE OK: history/form team filter, inclusive cutoff, windows 1/10 and pre-season empty state'
# Player options and detail values must follow the team, including stale and empty selections.
$playerVariable = ($dashboards[0].templating.list | Where-Object name -eq 'player_id').query.infinityQuery
$playerPanel = ($dashboards[0].panels | Where-Object id -eq 13).targets[0]
$covered = $teams | Where-Object { $_.event_matches -gt 0 -and $_.team_id -ne 220 } | Select-Object -First 1
Assert ($null -ne $covered) 'Need another covered team to verify player scoping'
$otherPlayers = Invoke-RestMethod "$ApiUrl/api/historical/players?team_id=$($covered.team_id)&limit=500"
Assert ($otherPlayers.Count -gt 0) 'Other covered team has no player reference'
$stale = $samplePlayers | Where-Object { $_.player_id -notin $otherPlayers.player_id } | Select-Object -First 1
Assert ($null -ne $stale) 'Need a player absent from the other team to check stale selection'
foreach ($case in @(@{team='220'; ids=@([string]$samplePlayers[0].player_id, [string]$samplePlayers[1].player_id, 'none', '', '99999999')},
                    @{team=[string]$covered.team_id; ids=@([string]$otherPlayers[0].player_id, [string]$stale.player_id)},
                    @{team=[string]$other.team_id; ids=@('none', [string]$stale.player_id)})) {
    $vars.team_id = $case.team
    $reference = Invoke-RestMethod "$ApiUrl/api/historical/players?team_id=$($case.team)&limit=500"
    Compare-Rows @(Query-Infinity $playerVariable $vars) @(Player-Options $reference) $playerVariable.columns "Team $($case.team) player options"
    foreach ($pidValue in $case.ids) {
        $vars.player_id = $pidValue
        $expected = @(Player-Stats @($reference | Where-Object { [string]$_.player_id -ceq $pidValue }))
        Compare-Rows @(Query-Infinity $playerPanel $vars) $expected $playerPanel.columns "Team $($case.team) / player $pidValue"
    }
}
# Controlled inline frames exercise missing names and zero-attempt percentages without changing API/Mongo data.
$controlled = '[{"name":null,"player_id":999999,"team_id":220,"shots":0,"pass_attempts":0,"completed_passes":0}]'
$inlineOptions = $playerVariable | ConvertTo-Json -Depth 30 | ConvertFrom-Json
$inlinePanel = $playerPanel | ConvertTo-Json -Depth 30 | ConvertFrom-Json
foreach ($q in @($inlineOptions, $inlinePanel)) { $q.source='inline'; $q | Add-Member data $controlled }
$vars.team_id='220'; $vars.player_id='999999'
$controlledRows = $controlled | ConvertFrom-Json
Compare-Rows @(Query-Infinity $inlineOptions $vars) @(Player-Options $controlledRows) $inlineOptions.columns 'Controlled missing-name selector'
Compare-Rows @(Query-Infinity $inlinePanel $vars) @(Player-Stats $controlledRows) $inlinePanel.columns 'Controlled null completion, not zero'
Write-Output 'LIVE OK: player labels/IDs, two players, another team, stale/missing/empty selections; controlled unnamed/zero-attempt cases'
# An unknown list selection must produce no rows, not a 404 or all simulations.
$vars.simulation_id = 'grafana-missing-' + [guid]::NewGuid().ToString('N')
$eventQuery = ($dashboards[1].panels | Where-Object id -eq 6).targets[0]
Assert (@(Query-Infinity $eventQuery $vars).Count -eq 0) 'Missing simulation must be an empty frame'
$vars.simulation_id = ''
Assert (@(Query-Infinity $eventQuery $vars).Count -eq 0) 'Empty selection must not show all matches'
Write-Output 'LIVE OK: second team filter and missing/empty simulation selection'

if ($ObserveRefresh) {
    $vars.simulation_id = $SimulationId
    $first = @(Query-Infinity $eventQuery $vars)[0]['Unique processed events']
    $deadline = (Get-Date).AddSeconds(90)
    do {
        Start-Sleep 5
        $next = @(Query-Infinity $eventQuery $vars)[0]['Unique processed events']
        $rest = Invoke-RestMethod "$ApiUrl/api/simulations/$SimulationId"
        Assert ($next -le $rest.events) 'Grafana count exceeds subsequent REST count'
        if ($next -gt $first) {
            Write-Output "REFRESH OK: $SimulationId Infinity events $first -> $next, subsequent REST $($rest.events). Browser timer still requires UI observation."
            return
        }
    } while ((Get-Date) -lt $deadline)
    throw 'No processed-event increase in 90s; run a paced producer on the same simulation ID'
}
Write-Output 'LIVE OK: all panel values verified. Use a settled simulation for this snapshot comparison.'
