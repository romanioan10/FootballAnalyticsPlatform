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


def test_historical_goal_difference_and_completed_pass_order():
    client = TestClient(app)
    with patch("football.api.db") as db:
        collections = db.return_value
        collections.historical_overview.find_one.return_value = {"generation": "sample"}
        collections.historical_teams.find_one.return_value = dict(
            team_id=220, name="Real Madrid", matches_played=38, wins=28, draws=6,
            losses=4, goals_for=110, goals_against=34, points=90, event_matches=0,
            shots=None, pass_attempts=None, completed_passes=None, pass_completion_pct=None,
            source="StatsBomb Open Data", processed_at="2026-12-06T00:00:00Z",
        )
        team = client.get("/api/historical/teams/220")
        assert team.status_code == 200
        assert team.json()["goal_difference"] == 76
        assert team.json()["completed_passes"] is None

        response = client.get("/api/historical/players?team_id=220&sort=completed_passes")
        assert response.status_code == 200
        collections.historical_players.find.assert_called_once_with({"generation": "sample", "team_id": 220})
        collections.historical_players.find.return_value.sort.assert_called_once_with(
            [("completed_passes", -1), ("player_id", 1), ("team_id", 1)])
