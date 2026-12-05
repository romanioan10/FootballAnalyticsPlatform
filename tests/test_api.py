from unittest.mock import patch
from fastapi.testclient import TestClient
from football.api import app


def test_empty_api_and_bounds():
    client = TestClient(app)
    with patch("football.api.db") as db:
        db.return_value.historical_overview.find_one.return_value = None
        db.return_value.historical_teams.find_one.return_value = None
        db.return_value.simulation_summaries.find_one.return_value = None
        assert client.get("/api/historical/overview").json() is None
        assert client.get("/api/historical/teams").json() == []
        assert client.get("/api/historical/teams/999").status_code == 404
        assert client.get("/api/simulations/unknown").status_code == 404
        assert client.get("/api/simulations?limit=99999").status_code == 422
        assert client.get("/api/historical/players?sort=goals").status_code == 422
        assert client.get("/ready").json() == {"status": "ready"}


def test_simulation_response():
    row = dict(simulation_id="smoke", home_team_id=220, away_team_id=322, minute=0,
               events=3, home_score=1, away_score=0, shots=1, pass_attempts=1,
               completed_passes=0, fouls=1)
    with patch("football.api.db") as db:
        db.return_value.simulation_summaries.find_one.return_value = dict(row, _id="smoke")
        assert TestClient(app).get("/api/simulations/smoke").json() == row
