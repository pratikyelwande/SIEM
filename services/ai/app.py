"""Private, fixed-version inference only. No request can choose an artifact path."""

import asyncio
import hmac
import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

import torch
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from ml.artifacts import MODELS, predict, restore, suite
from ml.common import FEATURE_VERSION, prepare, signature

from .contracts import Flow, Score, ScoreRequest
from .investigation import (
    Answer,
    NetworkReview,
    investigate,
    review_network,
    run_private,
)
from .managed import Triage
from .managed import predict as triage_predict
from .retrieval import Embeddings, EmbedRequest, Question, embed

LOG = logging.getLogger("siem.inference")
MAX_BODY = 131072


def infer(payload, metadata, model):
    task = metadata["task"]
    sample = payload.sample
    features = metadata["features"]
    if isinstance(sample, Flow):
        rows = [sample.model_dump(exclude={"kind", "event_id"})]
        ids = [sample.event_id]
        unknown = 0
    else:
        tokens = [signature(e.kind, e.component, e.message) for e in sample.events]
        rows = [tokens]
        ids = [e.event_id for e in sample.events]
        known = set(features["vocabulary"])
        unknown = sum(token not in known for token in tokens)
    x = prepare(rows, features, task)
    value = float(predict(payload.model_id, model, x)[0])
    return Score(
        model_id=payload.model_id,
        model_version=payload.model_version,
        feature_version=FEATURE_VERSION,
        event_ids=ids,
        score=value,
        score_type=metadata["score_type"],
        threshold=metadata["threshold"],
        exceeds_threshold=value >= metadata["threshold"],
        unknown_tokens=unknown,
        benchmark="kdd99-signature" if task == "flow" else "bgl-2k",
    )


def create_app():
    @asynccontextmanager
    async def lifespan(api):
        torch.set_num_threads(1)
        key = os.getenv("SIEM_INFERENCE_TOKEN", "")
        if len(key) < 32 or not key.isascii() or any(c.isspace() for c in key):
            raise RuntimeError(
                "Set a private SIEM_INFERENCE_TOKEN (at least 32 ASCII characters)"
            )
        api.state.auth = ("Bearer " + key).encode()
        root = Path(os.getenv("SIEM_MODEL_ROOT", ".local"))
        pins = json.loads(os.getenv("SIEM_MODEL_PINS", "{}"))
        if not isinstance(pins, dict) or any(name not in MODELS for name in pins):
            raise ValueError("Unknown model configuration")
        api.state.loaded = {}
        api.state.errors = {}
        for name, expected in pins.items():
            directory = root / suite(name) / name
            try:
                meta, model = restore(directory, expected)
                if meta["name"] != name:
                    raise ValueError("Mismatched model ID")
                api.state.loaded[name] = (expected, meta, model)
            except Exception as exc:
                api.state.errors[name] = type(exc).__name__
                LOG.error("Failed to load %s (%s)", name, type(exc).__name__)
        api.state.slot = asyncio.Semaphore(1)
        api.state.rag_slot = asyncio.Semaphore(1)
        with (
            ThreadPoolExecutor(max_workers=1) as pool,
            ThreadPoolExecutor(max_workers=1) as rag_pool,
        ):
            api.state.rag_pool = rag_pool
            api.state.pool = pool
            yield

    app = FastAPI(
        title="SIEM private inference",
        version="1",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.middleware("http")
    async def bound(request: Request, call_next):
        if request.url.path != "/health":
            supplied = request.headers.get("authorization", "").encode()
            if not hmac.compare_digest(supplied, app.state.auth):
                return JSONResponse({"detail": "Internal credential required"}, 401)
        if request.method == "POST":
            size = request.headers.get("content-length", "")
            if (
                not size.isascii()
                or not size.isdecimal()
                or len(size) > 7
                or int(size) > MAX_BODY
                or "transfer-encoding" in request.headers
            ):
                return JSONResponse(
                    {"detail": "A bounded content length is required"}, 413
                )
            try:
                raw = await asyncio.wait_for(request.body(), timeout=3)
            except TimeoutError:
                return JSONResponse({"detail": "Body timeout"}, 408)
            if len(raw) != int(size):
                return JSONResponse({"detail": "Length mismatch"}, 400)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        # FastAPI's default error includes the rejected input, which may be telemetry.
        return JSONResponse({"detail": "Invalid internal request"}, 422)

    @app.get("/health")
    async def health():
        return {"status": "alive"}

    @app.get("/ready")
    async def ready():
        available = {name: row[0] for name, row in app.state.loaded.items()}
        ok = bool(available) and not app.state.errors
        return JSONResponse(
            {
                "ready": ok,
                "models": available,
                "errors": app.state.errors,
                "feature_version": FEATURE_VERSION,
            },
            200 if ok else 503,
        )

    @app.post("/v1/embed")
    async def embeddings(payload: EmbedRequest) -> Embeddings:
        return await run_private(app, embed, payload.texts)

    @app.post("/v1/investigate")
    async def analyst(payload: Question) -> Answer:
        return await run_private(app, investigate, payload)

    @app.post("/v1/network-review")
    async def network_review(payload: NetworkReview):
        return await run_private(app, review_network, payload)

    @app.post("/v1/triage")
    async def triage(payload: Triage):
        return await bounded_score(triage_predict, payload)

    @app.post("/v1/score")
    async def score(payload: ScoreRequest) -> Score:
        loaded = app.state.loaded.get(payload.model_id)
        if not loaded:
            raise HTTPException(503, "Requested model unavailable")
        expected, metadata, model = loaded
        if (
            expected != payload.model_version
            or payload.feature_version != FEATURE_VERSION
        ):
            raise HTTPException(409, "Incompatible model or feature version")
        if (metadata["task"] == "flow") != isinstance(payload.sample, Flow):
            raise HTTPException(422, "Model and sample type differ")
        return await bounded_score(infer, payload, metadata, model)

    async def bounded_score(func, *args):
        slot = app.state.slot
        if slot.locked():
            raise HTTPException(503, "Scorer busy")
        await slot.acquire()
        job = asyncio.get_running_loop().run_in_executor(app.state.pool, func, *args)
        # Do not free capacity while timed-out native code is still running.
        job.add_done_callback(lambda _: slot.release())
        try:
            return await asyncio.wait_for(asyncio.shield(job), timeout=5)
        except TimeoutError as exc:
            raise HTTPException(504, "Scoring deadline exceeded") from exc
        except Exception as exc:
            LOG.error("Inference failure (%s)", type(exc).__name__)
            raise HTTPException(503, "Scoring failed") from exc

    return app


app = create_app()
