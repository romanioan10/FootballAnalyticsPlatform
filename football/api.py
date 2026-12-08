from datetime import date
from typing import Annotated, Literal
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, computed_field
from pymongo.errors import PyMongoError
from .contracts import Event
from .store import db

app = FastAPI(title="Football Analytics Platform", version="1.0")
Limit = Annotated[int, Query(ge=1, le=500)]


class Team(BaseModel):
    team_id: int
    name: str
    matches_played: int
    wins: int
    draws: int
    losses: int
    goals_for: int
    goals_against: int
    points: int
    event_matches: int
    shots: int | None
    pass_attempts: int | None
    completed_passes: int | None
    pass_completion_pct: float | None
    source: str
    processed_at: str

    @computed_field
    @property
    def goal_difference(self) -> int:
        return self.goals_for - self.goals_against


class Player(BaseModel):
    player_id: int
    team_id: int
    name: str | None
    shots: int
    pass_attempts: int
    completed_passes: int
    source: str
    processed_at: str


class TeamMatch(BaseModel):
    team_id: int
    name: str
    match_id: int
    date: date
    opponent_id: int
    opponent: str
    venue: Literal["home", "away"]
    goals_for: int
    goals_against: int
    goal_difference: int
    result: Literal["W", "D", "L"]
    points: int
    match_number: int
    cumulative_points: int
    cumulative_goals_for: int
    cumulative_goals_against: int
    cumulative_goal_difference: int
    source: str
    processed_at: str


class TeamForm(BaseModel):
    team_id: int
    name: str
    window: int
    as_of: date | None
    matches_played: int
    form: str
    wins: int
    draws: int
    losses: int
    points: int
    goals_for: int
    goals_against: int
    goal_difference: int
    matches: list[TeamMatch]


class Simulation(BaseModel):
    simulation_id: str
    home_team_id: int
    away_team_id: int
    minute: int
    home_score: int
    away_score: int
    shots: int
    pass_attempts: int
    completed_passes: int
    fouls: int
    events: int


class Overview(BaseModel):
    metadata_matches: int
    selected_matches: int
    csv_rows: int
    joins: dict[str, int]
    api_joins: dict[str, int] | None = None
    events: int
    shots: int
    passes: int
    completed_passes: int
    league_goals: int
    source: str
    source_csv: str
    processed_at: str


def snapshot():
    return db().historical_overview.find_one({"_id": "11/27"}) or {}


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    try:
        db().command("ping")
    except PyMongoError as err:
        raise HTTPException(503, "MongoDB unavailable") from err
    return {"status": "ready"}


@app.get("/api/historical/overview")
def overview() -> Overview | None:
    return snapshot() or None


@app.get("/api/historical/teams")
def teams(limit: Limit = 100) -> list[Team]:
    return list(db().historical_teams.find({"generation": snapshot().get("generation")})
                .sort([("points", -1), ("team_id", 1)]).limit(limit))


@app.get("/api/historical/teams/{team_id}")
def team(team_id: int) -> Team:
    row = db().historical_teams.find_one({"generation": snapshot().get("generation"), "team_id": team_id})
    if not row:
        raise HTTPException(404, "Unknown team")
    return row


def history_context(team_id, as_of):
    database = db()
    current = database.historical_overview.find_one({"_id": "11/27"}) or {}
    if not current:
        raise HTTPException(503, "Historical batch is not available; run the batch job")
    criteria = {"generation": current["generation"], "team_id": team_id}
    selected = database.historical_teams.find_one(criteria)
    if not selected:
        raise HTTPException(404, "Unknown team")
    if current.get("history_version", 0) < 1:
        raise HTTPException(503, "Team history is not available; rerun the batch job")
    if as_of is not None:
        criteria["date"] = {"$lte": as_of.isoformat()}
    return database, criteria, selected


@app.get("/api/historical/teams/{team_id}/matches")
def team_matches(team_id: int, as_of: date | None = None, limit: Limit = 100) -> list[TeamMatch]:
    database, criteria, _ = history_context(team_id, as_of)
    return list(database.historical_team_matches.find(criteria)
                .sort([("date", 1), ("match_id", 1)]).limit(limit))


@app.get("/api/historical/teams/{team_id}/form")
def team_form(team_id: int, window: Annotated[int, Query(ge=1, le=10)] = 5,
              as_of: date | None = None) -> TeamForm:
    database, criteria, selected = history_context(team_id, as_of)
    recent = list(database.historical_team_matches.find(criteria)
                  .sort([("date", -1), ("match_id", -1)]).limit(window))[::-1]
    gf, ga = (sum(row[field] for row in recent) for field in ("goals_for", "goals_against"))
    return dict(team_id=team_id, name=selected["name"], window=window, as_of=as_of,
                matches_played=len(recent), form="".join(row["result"] for row in recent),
                wins=sum(row["result"] == "W" for row in recent),
                draws=sum(row["result"] == "D" for row in recent),
                losses=sum(row["result"] == "L" for row in recent),
                points=sum(row["points"] for row in recent), goals_for=gf, goals_against=ga,
                goal_difference=gf - ga, matches=recent)


@app.get("/api/historical/players")
def players(team_id: int | None = None, sort: Literal["pass_attempts", "completed_passes", "shots"] = "pass_attempts",
            limit: Limit = 50) -> list[Player]:
    criteria = {"generation": snapshot().get("generation")}
    if team_id is not None:
        criteria["team_id"] = team_id
    return list(db().historical_players.find(criteria).sort([(sort, -1), ("player_id", 1), ("team_id", 1)]).limit(limit))


@app.get("/api/simulations")
def simulations(simulation_id: str | None = None, limit: Limit = 100) -> list[Simulation]:
    criteria = {"_id": simulation_id} if simulation_id else {}
    return list(db().simulation_summaries.find(criteria).sort("_id", 1).limit(limit))


@app.get("/api/simulations/{simulation_id}")
def simulation(simulation_id: str) -> Simulation:
    row = db().simulation_summaries.find_one({"_id": simulation_id})
    if not row:
        raise HTTPException(404, "Unknown simulation")
    return row


@app.get("/api/simulations/{simulation_id}/events")
def events(simulation_id: str, after: int = 0, limit: Limit = 100) -> list[Event]:
    return list(db().simulation_events.find({"simulation_id": simulation_id, "sequence_no": {"$gt": after}},
                                            {"_id": 0}).sort("sequence_no", 1).limit(limit))


@app.get("/api/metadata")
def metadata() -> list[dict[str, str]]:
    return [{"simulation_id": row["_id"]} for row in
            db().simulation_summaries.find({}, {"_id": 1}).sort("_id", 1).limit(500)]
