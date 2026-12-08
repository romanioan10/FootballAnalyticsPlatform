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


def match_row(**changes):
    return dict(team_id=220, name="Real Madrid", match_id=1, date="2015-09-01",
                opponent_id=1041, opponent="Sporting", venue="home", goals_for=5,
                goals_against=1, goal_difference=4, result="W", points=3, match_number=1,
                cumulative_points=3, cumulative_goals_for=5, cumulative_goals_against=1,
                cumulative_goal_difference=4, source="StatsBomb Open Data",
                processed_at="2026-12-08T00:00:00Z") | changes


def test_history_queries_and_form_use_active_generation_and_cutoff():
    client = TestClient(app)
    with patch("football.api.db") as db:
        database = db.return_value
        database.historical_overview.find_one.return_value = {"generation": "new", "history_version": 1}
        database.historical_teams.find_one.return_value = {"team_id": 220, "name": "Real Madrid"}
        cursor = database.historical_team_matches.find.return_value.sort.return_value
        cursor.limit.return_value = [match_row()]
        history = client.get("/api/historical/teams/220/matches?as_of=2015-09-02&limit=2")
        assert history.status_code == 200
        assert history.json()[0]["date"] == "2015-09-01"
        database.historical_team_matches.find.assert_called_with(
            {"generation": "new", "team_id": 220, "date": {"$lte": "2015-09-02"}})
        database.historical_team_matches.find.return_value.sort.assert_called_with([("date", 1), ("match_id", 1)])
        cursor.limit.assert_called_with(2)

        # Mongo returns newest first; clients receive form in played order.
        cursor.limit.return_value = [match_row(match_id=2, date="2015-09-02", result="D", points=1,
                                               goals_for=2, goals_against=2), match_row()]
        form = client.get("/api/historical/teams/220/form?window=2&as_of=2015-09-02")
        assert form.status_code == 200
        body = form.json()
        assert (body["form"], body["matches_played"], body["points"], body["wins"], body["draws"], body["losses"]) == ("WD", 2, 4, 1, 1, 0)
        assert (body["goals_for"], body["goals_against"], body["goal_difference"]) == (7, 3, 4)
        assert [row["match_id"] for row in body["matches"]] == [1, 2]
        database.historical_team_matches.find.return_value.sort.assert_called_with([("date", -1), ("match_id", -1)])
        cursor.limit.assert_called_with(2)


def test_history_errors_bounds_and_empty_form():
    client = TestClient(app)
    for query in ("window=0", "window=11", "as_of=invalid"):
        assert client.get("/api/historical/teams/220/form?" + query).status_code == 422
    assert client.get("/api/historical/teams/220/matches?limit=501").status_code == 422
    with patch("football.api.db") as db:
        database = db.return_value
        database.historical_overview.find_one.return_value = None
        assert client.get("/api/historical/teams/220/form").status_code == 503
        database.historical_overview.find_one.return_value = {"generation": "old"}
        database.historical_teams.find_one.return_value = {"name": "Real Madrid"}
        assert client.get("/api/historical/teams/220/matches").status_code == 503
        database.historical_teams.find_one.return_value = None
        assert client.get("/api/historical/teams/999/form").status_code == 404
        database.historical_overview.find_one.return_value = {"generation": "new", "history_version": 1}
        database.historical_teams.find_one.return_value = {"name": "Real Madrid"}
        database.historical_team_matches.find.return_value.sort.return_value.limit.return_value = []
        assert client.get("/api/historical/teams/220/matches?as_of=2010-01-01").json() == []
        body = client.get("/api/historical/teams/220/form?as_of=2010-01-01").json()
        assert (body["form"], body["matches_played"], body["points"], body["matches"]) == ("", 0, 0, [])
