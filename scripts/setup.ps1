. "$PSScriptRoot/common.ps1"
if (!(Test-Path .env)) { Copy-Item .env.example .env }
Invoke-Compose --profile jobs config --quiet
Invoke-Compose build api batch grafana
Invoke-Compose run --rm --no-deps jobs python -m football.fixture_cache
Invoke-Compose run --rm --no-deps jobs python -m pytest -q tests --ignore=tests/test_batch.py --ignore=tests/test_stream.py --ignore=tests/test_historical.py --ignore=tests/test_mongo_schema.py
Invoke-Compose up -d --wait mongo
# Fail on missing Mongo instead of presenting skipped integration tests as success.
Invoke-Compose run --rm batch python -c "from football.store import db; db().command('ping')"
Invoke-Compose run --rm batch python -m pytest -q -rs tests/test_batch.py tests/test_stream.py tests/test_historical.py tests/test_mongo_schema.py
