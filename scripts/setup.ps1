. "$PSScriptRoot/common.ps1"
if (!(Test-Path .env)) { Copy-Item .env.example .env }
Invoke-Compose --profile jobs config --quiet
Invoke-Compose build api batch grafana
Invoke-Compose run --rm --no-deps jobs python -m football.fixture_cache
Invoke-Compose run --rm --no-deps jobs python -m pytest -q
