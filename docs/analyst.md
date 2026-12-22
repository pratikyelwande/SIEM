# Phase 7 · Incident investigations

Open **AI Analyst** and choose an incident, or open **Investigate this alert** from alert evidence. The incident shortcut targets the most recently created alert. The alert shortcut fixes the exact window. Use the suggested question or ask about the observed pattern. **E1** opens the ordered event receipts. **K1** points to the cited knowledge section. Expand the provenance to inspect the detector, document and model versions. Review the incident to record analyst feedback.

Questions and answers persist in the workspace. Do not enter sensitive identifiers or credentials. Pattern checks cannot catch every secret. A local model selects a finding, hypothesis, uncertainty and next step from a reviewed set. The app expands verified IDs into their original sentences. It cannot carry out a change or execute commands. This is narrow incident review. Actor identification, exploitation conclusions and arbitrary general questions are outside scope.

## Native setup

Use a disposable local environment and the [native guide](native.md) through Phase 6. Apply migrations with `python services/django/manage.py migrate`. Follow the [ML guide](ml/README.md) through the Transformer run for the full benchmark. The authentication rule works independently. The optional model downloads below are only for local integration. Unit tests need no live LLM, public datasets or embedding weights.

In the separate CPU inference environment, from the repository root, install the Phase 7 extension and obtain the pinned [MiniLM encoder](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41). The fetch helper verifies ten SHA-256 hashes and refuses unexpected local bytes. The runtime accepts a dedicated directory with exactly those files, safetensors weights and no remote model code.

```sh
source .local/ai-env/bin/activate
python -m pip install -r services/ai/rag-requirements.txt
python -m scripts.fetch_encoder
export SIEM_EMBEDDING_DIR="$PWD/.local/minilm/1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
export HF_HUB_OFFLINE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
```

Install a trusted [Ollama Linux distribution](https://ollama.com/download/linux) with its matching CPU libraries. Use a private account on the same host, bind only to loopback and disable cloud models. This test used the checksummed v0.6.8 archive with the bundled CPU libraries. A manual installation must preserve bin and lib/ollama under the same root. If needed, include the absolute **trusted** lib/ollama directory in the service's library search path before starting Ollama. Confirm the CPU backend loads in the service log. A model may exceed deadlines on generic CPU kernels.

```sh
export OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_NO_CLOUD=1
ollama serve
```

In a second local terminal fetch the [Qwen2.5 0.5B](https://ollama.com/library/qwen2.5:0.5b) quantized model once. Verify the full manifest digest from the local tags response against the reviewed version below. Model tags can change. Stop on mismatch and review a replacement independently. No telemetry is needed to install either model.

```sh
ollama pull qwen2.5:0.5b
curl --fail --silent http://127.0.0.1:11434/api/tags
```

In the inference shell set these values before starting FastAPI. Keep the Phase 6 Transformer pin and shared random SIEM_INFERENCE_TOKEN from the [scoring setup](native.md#scoring-and-review). Supply that same credential privately to the Django server and management commands. Restart any existing test processes with the updated environment. Only the inference process uses the generator settings. The browser regression also reads the expected digest for its assertion.

```sh
export SIEM_OLLAMA_MODEL=qwen2.5:0.5b
export SIEM_OLLAMA_DIGEST=a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67
python -m services.ai
```

FastAPI uses bearer-authenticated POST /v1/embed and POST /v1/investigate on 127.0.0.1:8010. [Request types](../services/ai/retrieval.py) and [response types](../services/ai/investigation.py) are strict. Embedding inputs have at most 12 texts of 240 characters. The analyst accepts one three- or eight-event window, approved statements and at most 12 authorized sections. One analyst request runs at a time, independently of the detector slot. A busy slot returns 503. Model calls have a 110-second socket timeout and the private analyst has a 125-second deadline. The generator receives no raw messages, user identities, addresses, workspace IDs or event UUIDs. The filtered question and reviewed source text remain untrusted data.

## Publish and withdraw a collection

Use the Django environment, the same PostgreSQL and OpenSearch settings as the server, and the workspace's numeric ID. Choose a dedicated versioned index such as `OPENSEARCH_KNOWLEDGE_INDEX=siem-knowledge-v1` in both shells. The operator needs create, mapping, refresh and write access. Django needs scoped search access to both knowledge and event indices. CLI publication is an operator action with a null web actor. Restrict shell access and retain operator logs.

```sh
python services/django/manage.py ingest_knowledge --workspace-id "$WORKSPACE_ID"
```

The [catalog](../services/django/knowledge/catalog.json) contains local editorial summaries and analyst options with source IDs, curation dates and versions. It covers SSH, Blue Gene/L, ATT&CK T1110, CVE-2024-6387 and a KEV example for CVE-2024-3400. Verify upstream advisories before operational use. It is a small snapshot, with no automatic feed updates. A section is a manually bounded semantic chunk. A SHA-256 digest includes its metadata, text and reviewed options. The OpenSearch ID also binds the workspace, encoder version and vector. The command verifies the strict mapping and publishes PostgreSQL pins only after every section is acknowledged and refreshed. Rerun after recovery. Old or partially written documents remain outside the active allowlist.

The API resolves membership and the incident's alert before search. It checks exact agent, workspace, event IDs and observation interval, then compares the indexed events with their PostgreSQL receipts. Knowledge search applies workspace, encoder and pinned document filters. The text index supplies BM25. FastAPI computes exact cosine similarity over the bounded normalized vectors and fuses ranks with reciprocal rank fusion using k=60. The local OpenSearch minimum build has no k-NN plugin. This exact scan is intended for this small corpus. Only matching detector sections reach generation. CVE and KEV inventory examples participate in evaluation, never in unsupported incident claims.

The public [investigation API](architecture/api.yaml) requires a logged-in workspace member, CSRF on POST and a unique request UUID. Retry a transport failure with that same UUID. A new attempt after a recorded outage needs a fresh UUID. Missing sources, weak similarity or unsupported questions produce an abstention. Search failures, invalid model output or unavailable services keep the deterministic evidence view, labelled separately. Click the alert to inspect receipts even while the LLM is offline.

To withdraw access, run `python services/django/manage.py ingest_knowledge --workspace-id "$WORKSPACE_ID" --disable`. This clears the active pins and suppresses withdrawn findings on subsequent history reads. It does not erase backups, PostgreSQL records or indexed copies. Investigations persist with incident, actor, original question, citations, versions and outcomes. Establish retention and access policies before using live data. To roll back, stop ingestion, preserve audit data and restore the matching catalog, database, indexes and trusted model versions in isolation.

## Reproduce the checks

Use the Phase 6 disposable browser environment with indexing and scoring workers stopped. Run from the repository root with an interpreter containing Playwright, Chromium on PATH and Django's Python resolving as `python` for subprocesses. Avoid simultaneous generation during publication. The script creates its own workspace and publishes the catalog there.

```sh
SIEM_DISPOSABLE_TEST=yes SIEM_INCIDENT_TEST=yes SIEM_ANALYST_TEST=yes python scripts/smoke_replay.py
```

For the outage check stop only the disposable Ollama process and repeat with `SIEM_ANALYST_TEST=offline`, leaving the encoder and detection service running. The browser must retain the cited window and source through reload with no AI finding.

For offline evaluation use a test environment containing both Django and inference dependencies, the same credentials, matching database and index, and a published test workspace. Keep private inference and Ollama running. The evaluator reads the full reviewed test collection including inventory examples. It uses synthetic prompts for the paired generation control.

```sh
python -m pip install -r services/django/requirements.txt
SIEM_DISPOSABLE_TEST=yes python -m scripts.evaluate_rag --workspace-id "$WORKSPACE_ID" --generation
```

The local measurement and limitations are in the [Phase 7 report](phase-reports/phase-7.md).

## Phase 12E · Network review

An identity alert or a service finding opens a separate scoped evidence review. Django verifies the originating membership and the two snapshot receipts or normalized service states. An explanation uses only an authorized, categorical observation. No command, XML, address, port number, maintenance reason or raw user text enters the private model request. The optional authenticated private endpoint is `POST /v1/network-review`. It uses the same pinned local generator and worker slot as the existing analyst. There is no network model download or training step.

The model may select a bounded possible explanation or abstain. The service validates both E1 and E2, expands accepted choices on the server and links each citation to a scoped observation. These links recheck access. With an unavailable generator, invalid answer or absent credentials, the console labels the deterministic record as Evidence only. Missing receipts and questions about who made a change yield insufficient evidence. No access to configuration controls or model promotion is granted.
