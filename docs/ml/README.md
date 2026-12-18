# Offline learning and private scoring

Phases 3–4 are an offline, CPU-first benchmark and a private model interface. Read the [research data card](data-card.md) for licensing, feature definitions, group selection and the limits of both tasks. The [Phase 3](../phase-reports/phase-3.md) and [Phase 4](../phase-reports/phase-4.md) reports contain the model cards. No training occurs in a web request. The endpoint collector, Django and OpenSearch need not run during training.

## Native Linux setup

From the repository root use Python 3.12 on x86-64. Keep this virtual environment separate from Django. Install the CPU build of PyTorch from its official wheel repository. This is a one-time dependency download, not a pretrained model. No GPU, containers, API keys or system changes are required.

```sh
python3 -m venv .local/ai-env
source .local/ai-env/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.9.1+cpu'
python -m pip install -r services/ai/requirements.txt
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export PYTHONHASHSEED=31415
```

For classical work alone use `python -m pip install -r ml/requirements.txt` and `python -m pytest -q ml/tests/test_classical.py`. The full test suite requires the Phase 4 dependencies. Fixture tests work without network access. One additional isolation test checks real data when .local/split-v1 exists.

## Reproduce the experiments

Use the public research data only within the terms described in [data-card.md](data-card.md). If you already have the approved files, place the three hash-matching files named in ml/datasets/sources.json in .local/data and omit --fetch. The fetch command retrieves missing files only. A missing, modified or unavailable source fails the run. No silent fixture fallback is performed.

```sh
python -m ml.data --fetch
python -m ml.baselines
python -m ml.deep
python -m pytest -q ml/tests
```

The default destinations are .local/split-v1, .local/classical-v1 and .local/deep-v1. The split holds numeric arrays, row indices, preprocessing state and a manifest. The model directories hold results.json and a subdirectory per model with a manifest, weights, metrics and neural loss.csv. Inspect before use. Keep all raw data, local model parameters and keys out of Git. Preserve the reviewed digest independently from the artifact directory.

Outputs never overwrite a completed run. To repeat in this workspace without disturbing existing outputs, use new paths.

```sh
run=$(mktemp -d .local/repeat.XXXXXX)
python -m ml.data --out "$run/split-v1"
python -m ml.baselines --dataset "$run/split-v1" --out "$run/classical-v1"
python -m ml.deep --dataset "$run/split-v1" --baselines "$run/classical-v1" --out "$run/deep-v1"
cmp "$run/split-v1/split.json" docs/ml/split-v1.json
```

Each training command accepts --config for a reviewed replacement of the matching JSON file in ml/configs. The neural command checks that the six baselines have reload evidence and the same dataset fingerprint. Features and scores are shared between evaluation and HTTP inference. Version a change to a feature transform before training again. Do not use test outcomes to select thresholds, change architectures or grant promotion. Reserve a fresh independent holdout for further tuning.

## Reading this run

- [Split provenance](split-v1.json), [classical metrics](classical-v1.json), [neural metrics](deep-v1.json), [HTTP timings](http-v1.json).
- Epoch data for the [MLP](mlp-loss.csv), [autoencoder](autoencoder-loss.csv) and [LSTM](lstm-loss.csv). Each validation minimum determines its saved checkpoint.
- Metrics index 0 is normal or untagged, index 1 is attack or tagged. AP denotes average precision. PR area in the files uses trapezoidal interpolation. The scale of reconstruction error, isolation and sequence surprise differs across models.

![Training and validation losses. The selected MLP, autoencoder and LSTM checkpoints are epochs 14, 19 and 3.](loss-curves.svg)

## Load a reviewed model locally

Scoring is private. Only load artifacts from a trusted run after checking the model card, feature definition, metrics, code revision and validation evidence. Review the SHA-256 of each manifest against a separately held version. A hash by itself does not establish trust. Skops archives can have different digests on repeat runs with equivalent predictions. Do not bypass checks, deserialize untrusted pickle files or obtain pins from an HTTP request.

The service defaults to no models. SIEM_MODEL_PINS is an explicit JSON object mapping reviewed names to 64-character SHA-256 manifest digests. Each digest pins the threshold, feature state, configuration and weight hash. Supported names are majority, logistic, forest, frequency, bigram, isolation, mlp, autoencoder, lstm and transformer. Use a private random bearer secret. The following Bash example asks for one independently reviewed MLP version. It does not update any deployment registry.

```sh
export SIEM_MODEL_ROOT="$PWD/.local"
export SIEM_INFERENCE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
read -r -p 'Reviewed MLP manifest SHA-256 > ' version
export SIEM_MODEL_PINS="$(python -c 'import json,sys; print(json.dumps({"mlp":sys.argv[1]}))' "$version")"
python -m services.ai &
server_pid=$!
# Wait for application startup to complete.
python -m services.ai.smoke
kill "$server_pid"
unset SIEM_INFERENCE_TOKEN SIEM_MODEL_PINS
```

The server binds only to 127.0.0.1:8010. The smoke command uses synthetic examples, checks all configured versions, rejects unauthenticated calls, schema errors and incorrect pins, and prints loopback p95 latency. For local rollback, stop the process, set SIEM_MODEL_ROOT and SIEM_MODEL_PINS to the previously reviewed run and restart, then verify readiness and smoke results. No automatic model discovery, replacement or promotion is implemented.

## HTTP contract

The caller owns authorization and redaction. Do not expose the bearer token, model directory or this service to the frontend. No arbitrary files, commands, uploads, training operations or provider calls are accepted. The [Phase 6 worker](../native.md#scoring-and-review) calls the Transformer only for BGL fixtures. Linux authentication observations use a separate rule.

- GET /health is liveness only. Authenticated GET /ready returns the loaded model IDs and versions, feature version and any unavailable models. Empty or partial readiness returns 503.
- POST /v1/score requires an Authorization header with the Bearer scheme and a JSON content length up to 131,072 bytes. Send schema_version "1", model_id, model_version, feature_version "flow5-bgl8-v1" and sample. The full typed contract is in services/ai/contracts.py. Generate its input schema offline with `python -c 'import json; from services.ai.contracts import ScoreRequest; print(json.dumps(ScoreRequest.model_json_schema(),indent=2))'`.
- A flow sample has kind "flow", event_id UUID, nonnegative integer duration, protocol, flag, src_bytes and dst_bytes. A log sample has kind "window" and exactly eight ordered events with distinct UUID event_id, observed_at_utc, kind, component and a redacted message. Do not mix systems, sessions or overlapping test contexts. Raw content is omitted from responses and validation errors.
- The reply includes source event IDs, schema, exact model and feature versions, benchmark, score, score type, threshold, exceeds_threshold (greater than or equal) and unknown token count. These are benchmark scores. High unknown counts indicate drift. Never use the score alone for remediation.
- A missing internal credential returns 401. Stale versions return 409, oversized bodies 413, invalid input 422, unavailable or busy scoring 503 and scoring deadline 504. Input timeout is three seconds. Only one scoring job runs at a time. A five-second response timeout does not cancel a running CPU kernel. Its slot remains occupied until completion. Restart a stuck worker under operator supervision. There is no fallback prediction.

## Phase 5 sequence comparison

Run `python -m ml.deep --transformer` after both earlier training commands. Use --dataset, --baselines and --comparison to point at a different matching split, classical run and deep run respectively. The separate output directory .local/transformer-v1 is immutable by default. Add the reviewed transformer manifest digest under the name transformer in SIEM_MODEL_PINS to load it through the existing private scoring endpoint. It accepts the same eight-event window as the LSTM. See [model card](../phase-reports/phase-5.md), [epoch losses](transformer-loss.csv) and [metrics](transformer-v1.json).
