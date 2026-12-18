from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from ml.common import FLAGS, PROTOCOLS, WINDOW


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Flow(Contract):
    kind: Literal["flow"]
    event_id: UUID
    duration: int = Field(strict=True, ge=0, le=2**31 - 1)
    protocol: str = Field(max_length=8)
    flag: str = Field(max_length=8)
    src_bytes: int = Field(strict=True, ge=0, le=2**53 - 1)
    dst_bytes: int = Field(strict=True, ge=0, le=2**53 - 1)

    @model_validator(mode="after")
    def categories(self):
        if self.protocol not in PROTOCOLS or self.flag not in FLAGS:
            raise ValueError("Unsupported flow category")
        return self


class Observation(Contract):
    event_id: UUID
    observed_at_utc: AwareDatetime
    kind: str = Field(min_length=1, max_length=64)
    component: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=2048)


class LogWindow(Contract):
    kind: Literal["window"]
    events: list[Observation] = Field(min_length=WINDOW, max_length=WINDOW)

    @model_validator(mode="after")
    def ordered(self):
        times = [e.observed_at_utc for e in self.events]
        if (
            len({e.event_id for e in self.events}) != WINDOW
            or times != sorted(times)
            or any(t.utcoffset().total_seconds() != 0 for t in times)
        ):
            raise ValueError("Expected unique, time-ordered UTC events")
        return self


class ScoreRequest(Contract):
    schema_version: Literal["1"]
    model_id: str = Field(pattern="^[a-z]{1,24}$")
    model_version: str = Field(pattern="^[a-f0-9]{64}$")
    feature_version: str = Field(min_length=1, max_length=64)
    sample: Annotated[Flow | LogWindow, Field(discriminator="kind")]


class Score(Contract):
    schema_version: Literal["1"] = "1"
    model_id: str
    model_version: str
    feature_version: str
    event_ids: list[UUID]
    score: float
    threshold: float
    score_type: str
    exceeds_threshold: bool
    unknown_tokens: int
    benchmark: str
