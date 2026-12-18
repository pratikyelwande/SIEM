"""Bounded exact vector ranking over Django's already authorized OpenSearch hits."""

import hashlib
import json
import math
import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from .contracts import Contract

REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
ENCODER = "all-MiniLM-L6-v2@" + REVISION
RETRIEVER = "bm25-cosine-rrf60-v1"
Short = Annotated[str, Field(min_length=1, max_length=240)]
Vector = Annotated[list[float], Field(min_length=384, max_length=384)]
Digest = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]


class EmbedRequest(Contract):
    texts: list[Short] = Field(min_length=1, max_length=12)


class Embeddings(Contract):
    encoder: str
    vectors: list[Vector]


class Candidate(Contract):
    digest: Digest
    text: Short
    vector: Vector
    bm25: float = Field(ge=0)
    hypotheses: list[Short] = Field(min_length=1, max_length=3)
    checks: list[Short] = Field(min_length=1, max_length=3)


class Question(Contract):
    question: Short
    detector: Literal["transformer", "auth_failures"]
    event_ids: list[UUID] = Field(min_length=3, max_length=8)
    summaries: list[Short] = Field(min_length=1, max_length=3)
    uncertainty: Short
    candidates: list[Candidate] = Field(max_length=12)
    encoder: str = Field(max_length=100)

    @model_validator(mode="after")
    def validate_window(self):
        n = 8 if self.detector == "transformer" else 3
        if len(self.event_ids) != n or len(set(self.event_ids)) != n:
            raise ValueError("Incomplete event window")
        if self.encoder != ENCODER or len({c.digest for c in self.candidates}) != len(
            self.candidates
        ):
            raise ValueError("Incompatible retrieval snapshot")
        return self


@lru_cache(maxsize=1)
def encoder():
    directory = Path(os.environ["SIEM_EMBEDDING_DIR"])
    hashes = json.loads(Path(__file__).with_name("minilm.json").read_text())
    files = list(directory.rglob("*"))
    if any(p.is_symlink() for p in files) or {
        str(p.relative_to(directory)) for p in files if p.is_file()
    } != set(hashes):
        raise ValueError("Use a dedicated local encoder directory")
    for name, digest in hashes.items():
        with (directory / name).open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != digest:
                raise ValueError("Untrusted embedding artifact")
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(
        str(directory),
        device="cpu",
        local_files_only=True,
        trust_remote_code=False,
        model_kwargs={"use_safetensors": True},
    )


def embed(texts):
    rows = encoder().encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return Embeddings(
        encoder=ENCODER, vectors=[[round(float(x), 7) for x in row] for row in rows]
    )


def rank(query, candidates):
    """Return keyword and fused ranks. Zero BM25 scores never earn a lexical vote."""
    by_id = {row.digest: row for row in candidates}
    cosine = {}
    for row in candidates:
        if not math.isclose(math.hypot(*row.vector), 1.0, abs_tol=0.001):
            raise ValueError("Invalid vector norm")
        cosine[row.digest] = sum(a * b for a, b in zip(query, row.vector, strict=True))
    dense = sorted(by_id, key=lambda k: (-cosine[k], k))
    lexical = sorted(
        (k for k, row in by_id.items() if row.bm25 > 0),
        key=lambda k: (-by_id[k].bm25, k),
    )
    fused = dict.fromkeys(dense, 0.0)
    for order in [lexical, dense]:
        for index, key in enumerate(order, 1):
            fused[key] += 1 / (60 + index)
    hybrid = sorted(dense, key=lambda k: (-fused[k], -cosine[k], k))
    return lexical, hybrid, cosine
