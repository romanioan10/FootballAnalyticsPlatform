"""Version 1 wire contract shared by producer and stream decoder."""
from datetime import datetime
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, uuid5
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Positive = Annotated[int, Field(gt=0)]
SimId = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")]
# Verified against the cached season's home/away participant IDs.
TeamId = Literal[207, 208, 209, 210, 212, 213, 214, 215, 216, 217, 218, 219,
                 220, 221, 222, 223, 322, 360, 1041, 1049]
OUTCOMES = {"pass": ["completed", "incomplete"], "shot": ["goal", "miss"], "foul": ["committed"]}


def identity(simulation_id, sequence_no):
    return str(uuid5(NAMESPACE_URL, f"football/v1/{simulation_id}/{sequence_no}"))


class Event(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", json_schema_extra={
        "allOf": [{"if": {"properties": {"event_type": {"const": kind}}},
                   "then": {"properties": {"outcome": {"enum": values}}}} for kind, values in OUTCOMES.items()]})
    schema_version: Literal[1]
    competition: Literal["la_liga"]
    season: Literal["2015_2016"]
    simulation_id: SimId
    sequence_no: Annotated[int, Field(ge=1, le=1800)]
    event_id: Annotated[str, Field(pattern=r"^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")]
    match_clock_minute: Annotated[int, Field(ge=0, le=90)]
    home_team_id: TeamId
    away_team_id: TeamId
    team_id: TeamId
    player_id: Positive | None = None
    outcome: str
    event_type: Literal["pass", "shot", "foul"]
    event_timestamp: str
    calibration_source: str = Field(min_length=1)

    @field_validator("schema_version", "home_team_id", "away_team_id", "team_id", mode="before")
    @classmethod
    def integer_literal(cls, value):
        if type(value) is not int:
            raise ValueError("Expected integer")
        return value

    @model_validator(mode="after")
    def coherent(self):
        if self.home_team_id == self.away_team_id or self.team_id not in (self.home_team_id, self.away_team_id):
            raise ValueError("Invalid fixture participants")
        if self.outcome not in OUTCOMES[self.event_type]:
            raise ValueError("Outcome incompatible with event type")
        if self.event_id != identity(self.simulation_id, self.sequence_no):
            raise ValueError("Event ID does not match sequence")
        if datetime.fromisoformat(self.event_timestamp.replace("Z", "+00:00")).utcoffset() is None:
            raise ValueError("Timestamp must include timezone")
        return self
