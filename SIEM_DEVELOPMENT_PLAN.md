# SIEM 3.0 — AI-first security intelligence platform

**Expanded architectural scope | 18 December 2026**  
Repository: `pratikyelwande/SIEM` (private). This is an implementation specification, not a claim that the software has been built. AI is the primary engineering objective; cybersecurity supplies the real-world data and use cases.

## 1. Locked decisions

- Python is the primary language for the endpoint agent, backend and AI services. No Go in the new runtime.
- Django + Django REST Framework (DRF) owns application APIs, authentication, authorization, persistence, incident workflow and orchestration. FastAPI owns internal inference and RAG endpoints. React + TypeScript + Vite remains the frontend.
- PostgreSQL stores application entities; OpenSearch stores normalized events and searchable knowledge. Start with native local services; use SQLite only in isolated tests if appropriate, not as the target application database. No mandatory Docker, Kubernetes, Redis or cloud services during initial development. Add Redis/Celery only when durable asynchronous work warrants it. Docker is a later deployment option.
- NumPy, pandas, scikit-learn, PyTorch, Hugging Face Transformers, Sentence Transformers and a custom RAG pipeline. Use an interchangeable local LLM (Ollama) or explicitly approved external provider. Start with small CPU-friendly models; do not train an LLM from scratch. MLflow is optional until basic experiment tracking is working.
- Retain usable frontend assets and domain knowledge. Preserve legacy Java, Go and Docker files in Git; do not run them as required components. No destructive migration or branch merge without explicit approval.
- Flagship: real telemetry -> trained deep learning detector -> alert/incident -> evidence retrieval -> LLM investigation -> analyst review. No unrestricted shell, autonomous remediation or scanning outside authorized lab scope. Network identity diagnostics and controlled local configuration tests are retained as legacy features, not an anonymity system.

## 2. Repository audit and reuse

Read-only audit of `main` at `31a525e8977193012000198346e4c89c7a105a99` (2025-12-21). The `Pratik` branch was reported 5 commits ahead and 1 behind main, with overlapping changes. Recheck both branches and local changes before coding. This audit did not run builds or inspect live databases/local unpushed work.

| Existing path | Observed state | Decision |
|---|---|---|
| `frontend/src/components/ui/`, `layouts/`, styling, Vite/Tailwind | Established React/TS design system | Retain; verify build, lint and accessibility |
| `frontend/src/components/auth/`, `routes/`, `store/`, `lib/api.ts`, `App.tsx` | Auth API integration; `token` vs `auth_token` and Redux payload mismatch | Retain UI, repair contracts, loading states and session handling |
| `frontend/src/pages/LogAnalyzer.tsx`, `components/log-analyzer/` | Mock logs | Replace mock data with real events/search API |
| `frontend/src/pages/PortScanner.tsx`, `components/scan-scheduler/`, `components/network-config/` | Simulated scan completion, mock network interfaces, local-only schedules | Reuse presentation only; mark disabled/unimplemented features; implement authorized network diagnostics and controlled configuration tests in dedicated phases |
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
  docs/architecture/        # architecture decisions, API contracts, phase reports
  tests/                    # integration and end-to-end fixtures
  docs/                     # ADRs, data/model cards, runbooks, demo
```

## 4. Python agent

Use `psutil` for host/process/interface metrics, `platform` and `socket` for OS/network identity, `pathlib` and `uuid` for persistent agent identity, and `subprocess` for approved OS queries (argument arrays, `shell=False`, explicit executable, validated arguments, timeout, bounded output). On Linux start with read-only journal/authentication events using permitted journal access or an explicitly provided fixture; checkpoint cursor/offset and persist a bounded local spool for retry. Use HTTP client with TLS for non-local connections, per-agent credentials, batch limits, retry/backoff, heartbeat and idempotent event IDs. Keep agent identity file private; never use MAC/IP as authentication. Do not require root for the application; elevated operations are separate, narrowly authorized and implemented only after read-only telemetry is proven. No arbitrary command endpoint or LLM-issued commands. See section 11 for the legacy network module, diagnostics and change-control requirements.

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

The following sequence supersedes the earlier 0–9 roadmap. Each gate is a separate Codex task; do not skip ahead. The AI vertical slice (0–7) is the first MVP.

| Phase | Deliverable | Completion test |
|---|---|---|
| 0 — Baseline | Audit exact branch, legacy code, local changes, actual toolchain/builds; ADR and contract draft | Existing source preserved; results and blockers recorded; no runtime implementation |
| 1 — Django foundation | DRF, PostgreSQL, custom user, roles, agent registry, React auth | Auth and object-level access tests; migration checks; native setup |
| 2 — Agent & ingestion | Python host identity, per-agent heartbeat, read-only log collector, fixture replay, event mapping, real log UI | Dedup/retry/spool and malformed/unauthorized batches tested |
| 3 — Data & baseline ML | Data provenance, splits, feature extraction, reproducible sklearn baselines | Held-out metrics, no leakage, artifact reload and resource measurements |
| 4 — Deep learning | MLP, Autoencoder, LSTM, internal FastAPI serving | Saved checkpoints, loss curves, baseline comparison, schema/version checks |
| 5 — Transformers | Custom small encoder and sequence scoring | Mask/padding/OOV tests, held-out LSTM comparison, detection-delay report |
| 6 — Incident engine | Durable scoring, alert dedup, correlation, incident timeline, feedback | Real replay creates traceable alert/incident; idempotency and unavailable-model behavior |
| 7 — GenAI/RAG | Knowledge ingestion, hybrid retrieval, grounded LLM investigation and analyst UI | Retrieval metrics, access filters, citations, abstention, injection tests; AI MVP demo |
| 8 — Network visibility | Interface/identity history, public/private IP observation, bounded packet metadata and authorized route diagnostics | Fixture and authorized lab tests, history, capture limits, route unknowns, no payload by default |
| 9 — Controlled configuration | Local approved MAC/IP configuration transactions, bounded lab test cycles, restore and audit, synthetic identity-change training data | Approval/authorization, state comparison, failure/restore tests in isolated lab; no evasion features |
| 10 — Continuous learning | Data validation, drift, scheduled candidate training, model registry, approval and rollback | Reproducible candidate from approved data, rejects bad model, approved promotion and rollback independently verified |
| 11 — Unified UI & hardening | Minimalist dashboard, model metrics, network views, integration/performance/security tests and documentation | Clean native end-to-end demo, measured metrics and resources, no fake success, accessibility checks |
| 12 — Optional extensions | Authorized inventory/scanning, Redis/Celery, MLflow, deployment with Docker, GNN/VAE/LoRA when justified | New ADR and explicit approval; measurable value, not MVP requirements |

## 9. Native development and definition of done

Use Python virtual environments (separate Django/AI dependencies if needed), pinned compatible dependencies and an npm lockfile. Codex should inspect local OS/Python/Node and choose a compatible supported combination, document installation of PostgreSQL and OpenSearch on Linux, and add setup commands that work without sudo except documented system package installation. Prefer loopback bindings and explicit secrets in ignored `.env` files. Start services on demand: Django, PostgreSQL, OpenSearch, AI and frontend; do not require LLM or full model downloads for unit tests. Test fixtures and adapters should be explicitly labeled. Measure peak RAM and p95 inference latency; reduce batch/window sizes or stop inactive services if necessary. Do not assume all services fit simultaneously. Add smoke tests, `pytest`, Django migration checks, frontend typecheck/build/lint and integration tests with real services when available. CI can be introduced without Docker being mandatory on the development machine.

MVP demo: in an authorized lab replay normal and abnormal authentication sequences; log view shows actual events; trained detector returns a versioned anomaly score; incident is created; RAG retrieves real event IDs and relevant knowledge; LLM generates evidence-cited report; analyst confirms/rejects findings. Reproduce the demo from clean checkout using documented commands. Clearly separate benchmark anomalies from validated attack detection. No fabricated results, fake success toasts, or unsupported production-readiness claims.

## 10. Codex workflow

Use `ai-siem-v3-expanded` for this expanded handoff, based on the existing `ai-siem-v3` branch. Read this file and `AGENTS.md` from repo root. Start with Phase 0 only; Phase 1 is a separate task after review. Ask Codex to inspect and propose a short plan before edits, run relevant tests, record exact changes and blockers, and stop at the requested phase. Preserve prior work and avoid destructive operations. Do not push/merge or migrate live data without authorization. Later phases should be separate tasks with their own acceptance gates. The goal is for the developer to understand and be able to reproduce each training/inference mechanism, not outsource all learning.


## 11. Legacy network management and identity intelligence

Purpose: support legitimate administration and controlled security research on systems owned or explicitly authorized by the operator. The module must not claim or optimize for anonymity, bypass monitoring, evade attribution, or conceal activity. IP/MAC are observations, not trustworthy identity or authentication factors. The durable authenticated agent ID remains stable across interface changes.

### 11.1 Read-only interface and address inventory (Phase 8)
- Linux-first Python collector: display interface name, link state, observed current MAC, initial observed MAC, hardware address only if actually available and distinguish its source/unknown state, private/local IP addresses with prefix and address family, default gateway and last observation.
- Public egress IP: optional explicitly configured external lookup with consent, timeouts, caching and separate IPv4/IPv6 observations; show original baseline, current observation, timestamp and lookup error/unknown. Never conflate an interface address or gateway with externally visible egress; NAT and shared egress affect observations. Do not make third-party lookups automatically without consent.
- Preserve an append-only history with old/new address, observed time, cause if known, actor/job ID if managed, status and restoration outcome. Baseline snapshots immutable; support deliberate new baseline with an audit entry; do not silently overwrite original. Interface ID is scoped to a stable agent and may need reconciliation after hardware replacement.
- Add `NetworkInterface`, `IdentitySnapshot`, `IdentityChangeEvent` entities; expose paginated inventory and history APIs with workspace scoping. Use masking for users without appropriate permissions. Preserve stable agent ID in subsequent events.

### 11.2 Controlled network configuration tests (Phase 9)
- Allow admin to request a bounded, locally approved identity/configuration test on an owned isolated lab interface. Display original, proposed and observed current values, manual or finite test run count and interval, elapsed/completed cycles, failures, cancellation and restore status. Default one change; no indefinite background rotation; repeat controls are for reproducible controlled tests only. No automation to evade attribution/detection or bypass access policies; no public IP rotation or hopping service.
- Allow only validated local configuration actions on a designated lab interface and approved test addresses. A local operator must explicitly authorize execution; application and agent run unprivileged. Separate minimal local privileged helper, narrow typed operations, no arbitrary shell, no remote command execution, no AI-generated commands. Use dry run, preflight, lock per interface, conflict checks, connectivity risk warning, cancel, expiry, rollback/restore and post-change verification. Deny operation on the management/default route interface in the initial implementation. Freeze or disable controls if the platform cannot reliably verify restoration. Never report success merely because a subprocess returned success.
- Private IP management: show explicit static/DHCP status, permit only approved settings and verify state in isolated tests. Public IP is an observed property of upstream connectivity; allow the operator to refresh observation after independently authorized network configuration, never pretend to assign an arbitrary public IP.
- Record `NetworkChangeRequest` and `NetworkChangeRun` (requester, approver, target, finite bounds, timestamps, before/after, result, rollback). Example state machine: requested -> locally approved -> running -> verified/restored, or failed/cancelled/restore_required. Restore must remain available locally if connection is lost. Only authorized admin can propose actions; analyst UI is read-only. Test all privileged paths with fakes first, then disposable isolated lab environment. Never run live changes as part of CI or a Codex task.

### 11.3 Packet metadata and network path (Phase 8)
- Passive, opt-in metadata summaries for approved local interfaces: timestamps, direction, protocol, source/destination (redacted as appropriate), port, length, counts, bytes, flow duration. Use a bounded collector/adapter (e.g. approved Linux capture tool with explicitly assigned permissions); no payload capture by default, no credential extraction, no promiscuous capture of unrelated traffic. Limit duration/rate/storage; label incomplete/dropped packets. Replay sanitized local PCAP fixture or generated metadata for tests. Do not check raw captures into Git.
- Route diagnostics: on-demand, authorized destination only, timeouts/rate caps; render observed hops with hop number, response/unknown, RTT when measured, last observed time. Preserve distinct separate runs; a route observation is not a definitive trace of an arbitrary packet, nor proof of anonymity. No arbitrary hopping/traffic relay chain or proxy rotation.
- Entities: `FlowSummary`, `CaptureSession`, `RouteObservation`, `RouteHop`. Use OpenSearch for event/flow detail, PostgreSQL session metadata and lifecycle. UI: packet flow table, protocol/byte trend, route graph with unknown hops labeled and no invented geo coordinates. Offer pagination/filtering; distinguish missing data and no traffic.
- Optional authorized legacy port inventory (Phase 12): explicit allowlist, audit scope, rate limits, read-only service inventory, no exploitation. Reuse presentational scanner/scheduler UI only once real APIs exist; disable mock actions in production.

### 11.4 AI on network telemetry
- Immediate deterministic change detection always records observed address changes (before/after). Classify expected managed change, unexplained change or incomplete evidence; model output cannot suppress the underlying fact.
- Train a small MLP for labeled flow/identity windows if sufficient trustworthy labels; use AE for normal identity/network behavior and LSTM/Transformer on chronological identity/flow events. Candidate features: per-window counts of interface/address/link state changes, observation gaps, address-family and scope categories, connection/flow counts, protocol ratios, volume and route observation changes. Exclude raw device identifiers, direct test/job labels and future observations from learned inputs where they create leakage. Keep approved test labels separate for evaluation.
- Compare with simple rules and historical baselines. Use synthetic fixtures and explicitly authorized controlled lab sessions, split by time/host/session, keep all repetitions of a run within one split. Report false alerts, precision/recall, detection delay and confidence limitations. No model measuring degree of anonymity or advising how to evade detection.
- Feed identity changes into the event pipeline, group anomalies by stable agent in incidents, show evidence of before/after values and associated model version, and use scoped retrieval during investigation. LLM cannot approve/execute configurations.

## 12. Continuous training and MLOps (Phase 10)

Goal: collect feedback and automatically prepare *candidate* models when the approved data is sufficient, while never silently poisoning the live model. Automatic collection is not automatic ground truth.

```
Authorized telemetry + verified analyst labels
    -> dataset validation / redaction / immutable snapshot
    -> drift / schedule / minimum-data gate
    -> isolated candidate training and evaluation
    -> compare with current approved champion
    -> register candidate + metrics + model card
    -> human promotion / optional shadow inference
    -> version-pinned serving -> monitoring -> rollback
```

- Data: `DatasetSnapshot` (manifest hash, schema, provenance, license, time range, split/label versions), `AnalystFeedback` (confirmed, false positive, uncertain; reviewer and evidence), `TrainingRun`, `ModelVersion`, `EvaluationResult`, `DeploymentHistory`, `DriftReport`. Store approved model artifacts outside Git with checksums and access controls. Store metadata in PostgreSQL; searchable events in OpenSearch; bounded training exports to local storage with restricted permissions and documented retention.
- Feature pipeline: reuse deterministic training and serving transforms; preserve feature schema/version and fitting only on training partition. Quarantine malformed, duplicate, unknown-provenance or suspicious data. Do not train on raw secrets, unauthorized packets or unreviewed prompt/LLM output. Never treat detector predictions as verified labels.
- Triggers: configurable scheduled evaluation or data/drift threshold; use a durable job and a single CPU training worker initially, resource/time budget, disk quota, job cancel/retry, model family enable/disable. Require fresh eligible sample counts and representative splits; otherwise skip with a visible reason. Prevent concurrent jobs and duplicate training on same manifest/config. Do not train in the web request or restart automatically after every event.
- Per model: classical supervised/MLP retrain only on adequate verified labels; AE fit on curated likely-normal windows; LSTM/Transformer self-supervised next/masked-event objectives on quality-filtered sequences; evaluate separately against reviewed anomalies and historical fixed holdout. Never assume collected data is normal. RAG refreshes approved documents/embeddings incrementally, not LLM weights. LLM fine-tuning is optional separate research, not continuous learning by default.
- Promotion: freeze independent acceptance holdout, compare candidate and champion on same evaluation and fresh time-based validation, per-class/host performance, false alerts, p95 latency, RAM, drift and regression tests. Document thresholds in versioned config before training. Reject leakage, data quality failure, metric regression beyond agreed bounds, incompatible preprocessing or exhausted resources. Even a passing candidate is not deployed until approved by an authorized user. Use shadow mode as an optional gate. Atomic version switch, retain previous known-good version, rollback rehearsal, feature/checkpoint compatibility. No hidden update to an active model.
- UI: latest train attempt, queued/running/skipped/failed/completed states, dataset/version, actual loss/metrics, comparison, drift, candidate approval and rollback history. Label benchmark, synthetic and local data distinctly. No fabricated accuracy or progress. If no model is trained, show empty state.
- Tests: fixed fixture triggers a deterministic small candidate; missing labels skips supervised training; drift threshold produces report; deliberately poor candidate rejected; denied promotion for analyst; approve + reload + rollback verified; training failure leaves champion unaffected. Demonstrate restart recovery and reproducible manifest. Report actual CPU/RAM/duration; keep LLM and OpenSearch load controlled during training.

## 13. Minimalist frontend specification

Keep existing React + TypeScript + Vite, Tailwind and compatible shadcn/Radix primitives; Lucide icons, existing chart library if sufficient (Recharts preferred if none), simple route graph (React Flow only if needed). No mandatory new framework. Dark default, light optional, neutral surfaces (near-black #09090b, surface #18181b, muted borders), clear typography (Inter or system sans), semantic red/amber/green used sparingly, clear text labels alongside severity colors. Flat layout and subtle separators, accessible focus/contrast, no neon/cyberpunk gimmicks, unnecessary gradients, animation or decorative badges. Desktop-first with responsive tables and collapsible navigation. Prefer actual operational information to decorative cards. All figures must be backed by APIs; explicitly label fixture/demo data, empty and failure states.

| Navigation | Screen responsibilities |
|---|---|
| Overview | Event volume, active agents, alerts/incident counts, anomaly timeline, model/collector health, actionable recent alerts |
| Agents | Registry, platform/interface status, authenticated heartbeat, observed addresses, enrollment/revocation admin actions |
| Events | Search, structured filters, event detail and linked evidence, pagination |
| Detection / Alerts | Scores, threshold/model version, severity, evidence, false-positive feedback |
| Incidents | Lifecycle/owner/timeline, event evidence, review and cited AI investigation |
| AI Analyst | Scoped incident Q&A, structured findings, citation links, insufficient-evidence state, LLM service status |
| Models & Training | Models/versions, training jobs, actual loss/metrics, drift, candidate comparison, admin promotion/rollback |
| Network | Interfaces and original/current address history, authorized configuration test request/restore state, packet metadata and observed route hops |
| Settings | Roles, scope, collector settings, retention, consented integrations, audit history |

Use keyboard-accessible components, responsive density and stable filters/time range; avoid adding placeholder navigation entries until underlying route is implemented. Reuse existing page components when sensible; remove mock success timers and replace with typed API calls, cancellation, timeout and proper empty/loading/error states. Sensitive address visibility and admin actions respect backend roles. Polling with bounded intervals initially; WebSockets only if measured need. Never expose internal FastAPI or shell capabilities directly to UI.

## 14. Implementation backlog, service ownership and phase exit process

Django apps: accounts (custom user, auth, workspace/membership), agents (enrollment/heartbeat), telemetry (ingestion/jobs), detection (alerts), incidents (review/feedback), network (inventory and approval), models (registry/training orchestration), knowledge (document metadata and investigation records), audit. Start only required apps per phase; avoid empty microservices. AI modules: features, inference/model adapters, retrieval, generator, evaluation. Python agent modules: identity, collectors, spool, transport, config, diagnostics; privileged helper separate and optional. ML CLI owns training, split/evaluation and artifacts. Django owns authentication, audit and authorization, including training promotion and network change requests; never trust UI as authorization.

Additional planned Django API groups (document exact OpenAPI and permissions when implemented): /api/v1/network/interfaces, /identity-history, /captures, /flows, /routes, /change-requests; /api/v1/models, /training-runs, /evaluations, /drift, /feedback, /deployments; /api/v1/knowledge, /investigations, /audit. Network paths are conceptual groups under /api/v1/network; control actions use explicit state transitions and server-side authorization. Write contract tests before frontend integration. All control actions audit actor, scope, timestamp and outcomes; raw secrets never logged. Apply pagination, body-size/rate limits and bounded queries. Define source schema, retention, permissions and failure/recovery tests for each new entity. Use migrations per phase; avoid dual-writing legacy MongoDB.

Phase reviews: record status in docs/phase-reports/phase-N.md, exact current commit, changed files, migration/contract notes, test commands/results, untested areas and next recommended task. Work from a clean reviewed checkout, do not merge or push implementation commits without explicit instruction; preserve legacy code and user changes. Phase 0 stops after the audit. Ask before proceeding to another phase. Native Linux and CPU-first remains mandatory initially (the developer's reported laptop has 16 GB RAM and a modest CPU; recheck actual host). No need to run every service concurrently. Favor actual working vertical slices over speculative architecture.

**Definition of completion:** AI MVP is phases 0–7 and must prove a trained detector, event-to-incident evidence and cited RAG report. Expanded SIEM release is phases 0–11 including safe legacy network diagnostics, controlled lab configuration and managed retraining. Optional phase 12 is not required. A model need not beat its baseline to be a valid research result; it must be honestly evaluated. Do not call the release production-ready without separate deployment, operational and security review.

**Status:** Planning only; original audited source preserved. This expanded plan is based on existing planning branch `ai-siem-v3` at `0e75d9d69d649069aa591427d422270982721ab9`. No implementation, builds, model training or live configuration changes are claimed. Proposed defaults and acceptance metrics must be reviewed during implementation.
