# SIEM 3.0 — instructions for Codex and coding agents

Read `SIEM_DEVELOPMENT_PLAN.md` before editing. This is an AI-first migration of `pratikyelwande/SIEM`. The plan is authoritative for scope.

## Non-negotiable architecture
- Python endpoint agent, Django/DRF application backend, internal FastAPI inference/RAG, React/TypeScript UI, PostgreSQL and OpenSearch. Reuse the existing React design system and compatible UI; replace mocks with real APIs incrementally.
- No Go agent, Java backend, MongoDB or Docker in the new runtime. Preserve existing legacy files/history until user authorizes removal. Native Linux setup with Python virtual environments. No mandatory GPU, paid LLM, Redis/Celery, Kubernetes or Docker. Optional dependencies need an explicit reason.
- Train and evaluate actual ML/DL models offline; no fabricated metrics or placeholder predictions presented as real. Keep inference schemas typed/versioned and train/test preprocessing consistent. Do not hide model/service failures.
- Treat logs and retrieved documents as untrusted. Authenticate agent/API calls, authorize per object, redact secrets, enforce retrieval scopes and cite real evidence. Python agent runs approved read-only operations only: no arbitrary shell execution; subprocess argument lists, shell=False, validation, timeouts. No LLM-controlled OS commands, autonomous remediation, or unauthorized scans.

## Workflow
1. Read existing instructions; inspect git status/branches, current source and local changes. Compare `main` and `Pratik` without blindly merging. Preserve user work. Use reviewed feature branch; do not push/merge/delete legacy files without explicit permission.
2. Work only on the requested phase and the smallest testable vertical slice. Before coding, describe actual repo state and proposed changes. Keep code simple, typed, modular and tested; avoid unrelated refactors or adding dependencies without reason.
3. Run relevant actual tests, migrations checks, lint/typecheck/build as appropriate; report commands, outcomes, failures and unverified assumptions. Update docs, schemas, model cards and setup scripts. Do not label untested work complete.
4. Pin compatible dependencies, keep secrets/raw datasets/checkpoints out of git, record reproducible dataset splits/configs and artifact hashes. No untrusted pickle loading. Use fixture tests without downloading large models. Keep services private by default.
5. End each task with files changed, tests run, actual results, remaining risks and next phase. Stop at phase boundary. Explain important design/training choices to the developer.

## First task: Phase 0 then Phase 1
Audit actual checkout and branch diff; document baseline test/build status and blockers. Scaffold native Django/DRF + PostgreSQL alongside legacy code. Add custom user before migrations, tested browser auth and permissions, agent registry/interface models, and repair existing frontend auth contract. Use same-origin secure session/CSRF by default; document development proxy and environment examples. Add portable setup commands and tests. Do not implement AI, Python collector transport, or ingestion yet; these are subsequent phases. No live database migration, deletion, push or merge. Stop after Phase 1 acceptance criteria or report blockers.
