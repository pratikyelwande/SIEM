"""A pinned triage request never selects a filesystem path or supplies model weights."""

from typing import Literal

from pydantic import Field, StrictInt, model_validator

from ml.triage import FEATURES, checked_sample, load
from ml.triage_model import restore

from .contracts import Contract


class Window(Contract):
    x: list[StrictInt] = Field(min_length=3, max_length=3)
    tokens: list[StrictInt] = Field(min_length=3, max_length=34)

    @model_validator(mode="after")
    def valid(self):
        checked_sample(self.model_dump())
        return self


class Triage(Contract):
    version: str = Field(pattern=r"^[0-9a-f]{64}$")
    workspace: StrictInt = Field(gt=0)
    features: Literal["incident-window-v1"]
    family: Literal["logistic", "mlp", "autoencoder", "lstm", "transformer"]
    source: Literal["local", "synthetic"]
    sample: Window


def predict(payload):
    meta = load(payload.version)
    score = restore(meta, payload.workspace, payload.family, payload.source)(
        payload.sample.model_dump()
    )
    return dict(
        version=payload.version,
        features=FEATURES,
        score=score,
        threshold=meta["threshold"],
    )
