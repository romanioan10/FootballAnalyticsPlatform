# No services are started. Exercise the actual smoke polling helper with controlled replies.
$ErrorActionPreference = 'Stop'
$parseErrors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    (Join-Path $PSScriptRoot '../scripts/smoke_test.ps1'), [ref]$null, [ref]$parseErrors)
if ($parseErrors) { throw $parseErrors[0] }
$function = $ast.FindAll({ param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Wait-Summary'
}, $true)
Invoke-Expression $function[0].Extent.Text
$api = 'http://unused.invalid'
$SimulationId = 'smoke-unit'
$RequestTimeoutSec = 15
$script:uri = $null
function Invoke-RestMethod { param($Uri, $TimeoutSec) $script:uri = $Uri; return @{events=3} }
$result = Wait-Summary 3
if ($result.events -ne 3 -or $script:uri -ne "$api/api/simulations/smoke-unit") { throw 'Incorrect summary polling' }
function Invoke-RestMethod { param($Uri, $TimeoutSec) throw 'Network unavailable' }
$failed = $false
try { Wait-Summary 3 } catch { $failed = $_.Exception.Message -match 'Network unavailable' }
if (!$failed) { throw 'Polling swallowed a non-404 network failure' }
Write-Output 'UNIT OK: expected summary returned; non-404 network failures are visible'
