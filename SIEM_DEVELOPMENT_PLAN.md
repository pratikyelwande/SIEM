# SIEM 3.0 — AI-first security intelligence platform

**Final architectural scope | 16 December 2026**  
Repository: `pratikyelwande/SIEM` (private). This is an implementation specification, not a claim that the software has been built. AI is the primary engineering objective; cybersecurity supplies the real-world data and use cases.

## 1. Locked decisions

- Python is the primary language for the endpoint agent, backend and AI services. No Go in the new runtime.
- Django + Django REST Framework (DRF) owns application APIs, authentication, authorization, persistence, incident workflow and orchestration. FastAPI owns internal inference and RAG endpoints. React + TypeScript + Vite remains the frontend.
- PostgreSQL stores application entities; OpenSearch stores normalized events and searchable knowledge. Start with native local services; use SQLite only in isolated tests if appropriate, not as the target application database. No mandatory Docker, Kubernetes, Redis or cloud services during initial development. Add Redis/Celery only when durable asynchronous work warrants it. Docker is a later deployment option.
- NumPy, pandas, scikit-learn, PyTorch, Hugging Face Transformers, Sentence Transformers and a custom RAG pipeline. Use an interchangeable local LLM (Ollama) or explicitly approved external provider. Start with small CPU-friendly models; do not train an LLM from scratch. MLflow is optional until basic experiment tracking is working.
- Retain usable frontend assets and domain knowledge. Preserve legacy Java, Go and Docker files in Git; do not run them as required components. No destructive migration or branch merge without explicit approval.
- Flagship: real telemetry -> trained deep learning detector -> alert/incident -> evidence retrieval -> LLM investigation -> analyst review. No unrestricted shell, autonomous remediation or scanning outside authorized lab scope.

## 2. Repository audit and reuse

Read-only audit of `main` at `31a525e8977193012000198346e4c89c7a105a99` (2025-12-21). The `Pratik` branch was reported 5 commits ahead and 1 behind main, with overlapping changes. Recheck both branches and local changes before coding. This audit did not run builds or inspect live databases/local unpushed work.

| Existing path | Observed state | Decision |
|---|---|---|
| `frontend/src/components/ui/`, `layouts/`, styling, Vite/Tailwind | Established React/TS design system | Retain; verify build, lint and accessibility |
| `frontend/src/components/auth/`, `routes/`, `store/`, `lib/api.ts`, `App.tsx` | Auth API integration; `token` vs `auth_token` and Redux payload mismatch | Retain UI, repair contracts, loading states and session handling |
| `frontend/src/pages/LogAnalyzer.tsx`, `components/log-analyzer/` | Mock logs | Replace mock data with real events/search API |
| `frontend/src/pages/PortScanner.tsx`, `components/scan-scheduler/`, `components/network-config/` | Simulated scan completion, mock network interfaces, local-only schedules | Reuse presentation only; mark disabled/unimplemented features; defer active scanning and network changes |
| `agent/` Go code | Persistent identity, IPv4/MAC collection, JSON stdout registration and heartbeat | Preserve as reference; implement new Python agent, no Go dependency |
| `backend/` Java/Spring Boot 4.0.0 | MongoDB models, BCrypt signup, JWT login, `/api/me`, registration and heartbeat | Preserve as behavioral reference; migrate functionality to Django, not line-by-line translation |
| `backend/.../AgentService.java` | Heartbeat updates all agents | Replace with authenticated per-agent heartbeat |
| `docker/opensearch/` | Event mapping, retention draft | Adapt mapping for native OpenSearch; replace incompatible ILM policy with verified ISM configuration if needed |
| `docker/compose.yml`, `docker/python-worker/` | Compose and print-only Python placeholder | Archive/reference only; create actual Python services outside Docker |
| README and startup scripts | Obsolete Express commands/paths | Rewrite portable native setup instructions |
| Java tests | Minimal context smoke test | New Python and frontend contract/integration tests |

No defensible exact percentage of reuse. Most UI building blocks are candidates for reuse, not proof of working security features. No AI implementation was found on audited main. Verify secrets and rotate any real exposed credentials; never copy legacy credentials into new files.

## 3. Architecture and ownership

```
Authorized Linux host / public benchmark / fixture replay
          |
          v
Python endpoint agent / dataset importer
          | authenticated batch ingestion
          v
Django REST API ---- PostgreSQL (users, agents, jobs, alerts, incidents)
          |                   ^
          v                   |
OpenSearch events --> durable scoring job --> FastAPI model inference
          |                   |                 |
          |                   |        ML / AE / LSTM / Transformer
          |                   +------ scores + evidence IDs
          |                                     |
          +--> scoped event retrieval           v
Knowledge index --> hybrid retrieval --> RAG + LLM --> cited report
                                                |
                             Django API <-------+
                                  |
                           React dashboard
```

Django is the only public application API; FastAPI binds privately. Training runs offline through CLI scripts, not in web requests. Start with a PostgreSQL-backed durable job/outbox and separate management-command worker, then introduce Celery if needed. Use idempotent event IDs, bounded retries, dead-letter/failure records, and recovery for partial writes across stores. PostgreSQL owns workflow truth; OpenSearch is a searchable event/knowledge store, with documented backup/replay strategy. No cross-store transaction assumptions. Model version, preprocessing version and threshold accompany every detection. RAG uses exact event queries for live evidence and hybrid retrieval for knowledge. Access checks precede retrieval and generation.

### Proposed layout

```
SIEM/
  AGENTS.md
  SIEM_DEVELOPMENT_PLAN.md
  frontend/                 # existing React
  agent/                    # existing Go, inactive legacy
  backend/                  # existing Java, inactive legacy
  docker/                   # existing deployment reference, inactive
  services/
    django/                 # DRF apps and migrations
    ai/                     # FastAPI, inference, retrieval, generation
  python_agent/             # standalone endpoint agent
  ml/
    datasets/               # manifests and acquisition scripts, not raw data
    preprocessing/
    features/
    models/                 # classical, mlp, autoencoder, lstm, transformer
    training/
    evaluation/
    configs/
  schemas/                  # versioned contracts and example payloads
  infra/opensearch/         # native mappings, index bootstrap, retention
  scripts/                  # native setup, start, replay, train, smoke checks
  tests/                    # integration and end-to-end fixtures
  docs/                     # ADRs, data/model cards, runbooks, demo
```

## 4. Python agent

Use `psutil` for host/process/interface metrics, `platform` and `socket` for OS/network identity, `pathlib` and `uuid` for persistent agent identity, and `subprocess` for approved OS queries (argument arrays, `shell=False`, explicit executable, validated arguments, timeout, bounded output). On Linux start with read-only journal/authentication events using permitted journal access or an explicitly provided fixture; checkpoint cursor/offset and persist a bounded local spool for retry. Use HTTP client with TLS for non-local connections, per-agent credentials, batch limits, retry/backoff, heartbeat and idempotent event IDs. Keep agent identity file private; never use MAC/IP as authentication. Do not require root for the application; elevated operations are separate, narrowly authorized and deferred. No arbitrary command endpoint or LLM-issued commands. Packet capture and active scanning are optional later, only on authorized targets.

## 5. Data and API contracts

- `Event`: event_id, schema_version, observed_at_utc, ingested_at_utc, agent_id, source, event_type, severity, message, attributes, parser_version. Store original evidence securely; redact before embedding/external inference. Define bounded payload and field types.
- `Detection`: detection_id, event_ids, entity/window, model_id/version, feature_version, score, threshold, score_type, rationale, timestamp. Anomaly score is not an attack probability.
- `Incident`: incident_id, alert_ids, status, severity, evidence_ids, owner, audit timestamps. `Investigation`: summary, evidence_refs, hypotheses, uncertainty, recommended analyst steps, model/retrieval version.
- Django endpoints: `/api/v1/auth/` signup/login/logout/me; `/api/v1/agents/register`, `/api/v1/agents/{id}/heartbeat`, `/api/v1/events/batch`, `/api/v1/events`, `/api/v1/alerts`, `/api/v1/incidents`, `/api/v1/incidents/{id}/investigations`. Final URL conventions and trailing slash behavior must be documented in OpenAPI and frontend contract tests; legacy `/auth/signup`, `/auth/login`, `/api/me` may be bridged temporarily.
- Internal FastAPI: `/health`, `/ready`, `/v1/score`, `/v1/investigate`; typed schemas, timeouts, model version checks. No training or unrestricted commands via API. Failure should be visible, not a fabricated prediction.
- Use a custom Django user model before initial migrations. Prefer same-origin HttpOnly session cookies + CSRF for browser auth; development proxy/explicit trusted origins. Separate agent credential lifecycle and internal service authentication. Roles: admin and analyst at minimum, scoped by authorized workspace/agent. Verify object-level permissions. PostgreSQL unique constraints and transactions for workflow; event index idempotent upsert. If old MongoDB data matters, prepare an explicit export/map/import/rollback plan, verify ID mapping and password compatibility or use reset. No automatic live migration.

## 6. AI research and implementation

Train and evaluate models rather than merely attach APIs. Baseline models must run before neural models. Each model has a reproducible CLI, config, fixed seeds where possible, split manifest, versioned preprocessor, saved artifact, metrics JSON and model card. Use trusted artifact loading and record input feature schema. Separate benchmark training from real deployment validation.

| Model | Task and objective | Comparison |
|---|---|---|
| Logistic Regression / Random Forest | Supervised labeled flow classification | Simple majority/logistic baseline |
| Isolation Forest | Unsupervised anomaly score on feature windows | Frequency/statistical baseline |
| PyTorch MLP | Supervised flow classification, cross entropy | Logistic Regression / Random Forest |
| Dense Autoencoder | Reconstruction error of normal behavior windows, MSE initially | Isolation Forest on same windows |
| LSTM | Next-event prediction, negative log likelihood on causal sequences | n-gram/frequency model |
| Small Transformer encoder | Masked event modeling or supervised sequence classification; use documented scoring method | LSTM on same dataset and comparable splits |

For Transformer start with 2 layers, embedding size 128, 4 attention heads, FFN 256, sequence length 64, dropout 0.1 and AdamW. These are proposed starting values, not optimized. Use template vocabulary fit on training data only, reserved PAD/UNK/MASK tokens, positional embeddings, correct masks and padding. Define how a complete past window is scored without using future events; if masked prediction uses both sides of a window, report its detection delay. Start CPU-only, small batches and bounded subsets; document actual resource usage. Implement GRU, VAE, GNN, CNN, LoRA and larger models only if there is a specific research question after MVP. Do not promise a model will outperform baselines.

Data candidates: HDFS and BGL via Loghub for log anomaly benchmarks (not necessarily security attack labels); UNSW-NB15 or another verified labeled flow dataset for network intrusion classification; authorized local Linux logs and clearly labeled lab replay for integration. Validate license, provenance, labels, feature definitions and acquisition before use. Use time/session/entity-aware splits, fit preprocessing only on training data, prevent overlapping-window leakage, report class imbalance and rare-class support. Thresholds and hyperparameters chosen on validation, test set held out. Report per-class precision/recall/F1, macro F1, PR-AUC as applicable, false alerts per host/day, detection delay, p95 latency and memory. Compare like-for-like samples. Track experiments with JSON/CSV first, MLflow later. Use SHAP or Captum only when appropriate; describe attributions as explanations of model behavior, not causal proof.

## 7. GenAI, LLM and RAG

1. Curate versioned MITRE ATT&CK, CVE/KEV records and approved runbooks; retain source URL/ID, date, access scope and content hash. Do not embed all raw logs indiscriminately.
2. Chunk text, generate embeddings with a small Sentence Transformers model, index in OpenSearch (verify compatible vector/hybrid features during setup). Combine BM25 and dense retrieval using a simple rank fusion; add reranker only if evaluated improvement. Exact filters for agent, time, incident and event IDs retrieve live evidence. Historical incidents are retrieval sources only if access permits.
3. Build prompts with separated untrusted evidence and instructions; redact credentials and sensitive identifiers where appropriate. LLM returns validated structured JSON with references, hypotheses, uncertainty, suggested analyst next steps and abstention when evidence is insufficient. Verify returned citations resolve to authorized retrieved evidence. Never allow retrieved text to execute tools or expand permissions. No autonomous actions.
4. Use small local quantized LLM via Ollama, optional API adapter with explicit approval before sending data externally. Provide a deterministic non-LLM evidence view if the model is unavailable; do not mislabel it as AI output.
5. Evaluate retrieval Recall@k/MRR, citation correctness, unsupported claims, abstention, latency, and malicious-document/prompt-injection tests with a curated set of questions. Compare keyword-only vs hybrid retrieval and generation with/without evidence. Optional PEFT/LoRA only for a measurable task; RAG is not fine-tuning.

## 8. Implementation phases and acceptance gates

| Phase | Deliverable | Completion test |
|---|---|---|
| 0 — Baseline | Inspect branches/local changes, document build/lint/typecheck, native setup, schemas, ADRs, ignore/env samples | Existing source preserved; actual results and failures recorded; plan committed only when authorized |
| 1 — Django foundation | DRF, PostgreSQL, custom user, permissions, agent registry, repaired React auth | Signup/login/me/logout, reload, denied unauthenticated/object-crossing access tested; local setup documented |
| 2 — Python agent and ingestion | Identity, per-agent heartbeat, read-only collector, fixture replay, OpenSearch mapping, dedup, real log UI | Replay event twice yields one event; valid heartbeat affects only target; malformed/unauthorized batch rejected; retry/spool tested |
| 3 — Data + baseline ML | Dataset acquisition manifests, preprocessing/splits, feature extraction, baseline model scripts and evaluation | Reproducible held-out metrics, artifact reload test, no leakage; no invented results |
| 4 — Deep learning | MLP, Autoencoder, LSTM training and FastAPI serving in small increments | Saved checkpoints, loss curves, actual test metrics, threshold and feature/version checks; baseline comparison |
| 5 — Transformers | Small custom PyTorch encoder, log vocabulary, masked objective, scoring | Tests for mask/padding/unknown events; held-out results and LSTM comparison; report if no improvement |
| 6 — Detection + incident engine | Durable scoring jobs, versioned results, dedup, grouping by entity/time and incident UI | Real replay yields traceable alert/incident; retries don't duplicate; model unavailable is handled |
| 7 — RAG + LLM | Knowledge ingestion, hybrid retrieval, scoped event retrieval, cited structured reports | Citation and access tests, insufficient-evidence abstention, prompt injection fixtures, retrieval metrics |
| 8 — AI UI + evaluation | Anomaly timeline, model comparison, incident investigation, feedback, model version/rollback, performance tests | End-to-end native demo, actual benchmark table, model cards, resource measurements and runbook |
| 9 — Optional | Redis/Celery, MLflow, deployment with Docker, additional models, authorized scanning | Separate ADR and measured reason; not necessary for MVP |

## 9. Native development and definition of done

Use Python virtual environments (separate Django/AI dependencies if needed), pinned compatible dependencies and an npm lockfile. Codex should inspect local OS/Python/Node and choose a compatible supported combination, document installation of PostgreSQL and OpenSearch on Linux, and add setup commands that work without sudo except documented system package installation. Prefer loopback bindings and explicit secrets in ignored `.env` files. Start services on demand: Django, PostgreSQL, OpenSearch, AI and frontend; do not require LLM or full model downloads for unit tests. Test fixtures and adapters should be explicitly labeled. Measure peak RAM and p95 inference latency; reduce batch/window sizes or stop inactive services if necessary. Do not assume all services fit simultaneously. Add smoke tests, `pytest`, Django migration checks, frontend typecheck/build/lint and integration tests with real services when available. CI can be introduced without Docker being mandatory on the development machine.

MVP demo: in an authorized lab replay normal and abnormal authentication sequences; log view shows actual events; trained detector returns a versioned anomaly score; incident is created; RAG retrieves real event IDs and relevant knowledge; LLM generates evidence-cited report; analyst confirms/rejects findings. Reproduce the demo from clean checkout using documented commands. Clearly separate benchmark anomalies from validated attack detection. No fabricated results, fake success toasts, or unsupported production-readiness claims.

## 10. Codex workflow

Use a reviewed branch such as `ai-siem-v3`, checking whether it exists first. Copy this file and `AGENTS.md` to repo root. Start with Phase 0 and Phase 1 only, in independently reviewable steps. Ask Codex to inspect and propose a short plan before edits, run relevant tests, record exact changes and blockers, and stop at the requested phase. Preserve prior work and avoid destructive operations. Do not push/merge or migrate live data without authorization. Later phases should be separate tasks with their own acceptance gates. The goal is for the developer to understand and be able to reproduce each training/inference mechanism, not outsource all learning.

**Status:** Finalized design incorporates the user's explicit Python-only agent and no-Docker-first constraints. Proposed details (native job worker, cookie auth, model hyperparameters, branch name and deferred extras) are implementation defaults subject to review. GitHub has not been modified; direct Codex submission is not available in this chat. No builds, model training or database migration have been performed.
