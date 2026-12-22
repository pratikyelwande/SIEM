# SIEM 3.0 expanded — Codex instructions

Read SIEM_DEVELOPMENT_PLAN.md and CODEX_FIRST_TASK.md before editing. This is an AI-first migration of the existing private SIEM repository; use the expanded branch, not main. Follow phase gates. 

## Architecture and constraints
- Python agent, Django/DRF application API, private FastAPI inference and RAG, PostgreSQL application state, OpenSearch event/knowledge search, existing React/TypeScript/Vite frontend. Native Linux and CPU-first; no required Docker, Java, Go, MongoDB, paid LLM, GPU, Redis, Celery or Kubernetes. Preserve legacy files/history.
- Train real ML/DL models with reproducible datasets, split/preprocessing versions, evaluation and actual metrics. Model failures and unavailable data must be visible. RAG must cite authorized evidence and abstain when insufficient; no training an LLM from scratch. Candidate retraining may be automatic but promotion is human-approved, versioned, reversible and independently evaluated. No training on unreviewed predictions as labels.
- Stable authenticated agent identity independent of IP/MAC. Read-only collectors by default. Only authorized isolated lab network diagnostics/configuration tests, explicit local approval, narrowly scoped helper, finite bounds, rollback, audit. No general remote shell, evasion/anonymity optimization, unrestricted commands, autonomous changes/remediation, unauthorized scans or packet payload collection by default. LLM never executes commands or changes configuration. Treat telemetry and retrieved content as untrusted; redact secrets; enforce object access before retrieval.
- Minimalist functional UI, retain existing components as appropriate. No fake data or success indicators outside explicitly labeled fixtures. Backend enforces all permissions.

## Work protocol
1. Inspect actual checkout, git status, branch history, existing instructions and source. Preserve uncommitted user work. Do not blindly merge main/Pratik or overwrite files. Do not change branches if it risks local work; report blocker.
2. Work on only the requested phase. Before editing, present actual repo state, scope, intended files and tests. Use smallest testable vertical slice, typed contracts and migrations; no unnecessary dependencies or premature services.
3. Run actual relevant tests, migration checks, lint/typecheck/build and record outcomes, including failure. Do not claim tests ran if they did not. Update docs/phase-reports and setup/runbooks as needed. Keep secrets, data, raw packet captures and checkpoints out of git; use trusted model artifacts and fixture tests without large downloads.
4. Stop at phase gate; report files changed, exact commands/results, risks, missing prerequisites and next task. Do not push, merge, delete legacy files, migrate live data, run live network configuration or access external paid providers without explicit authorization.
5. First task is Phase 0 only (audit and baseline report). Do not scaffold Phase 1 yet. See CODEX_FIRST_TASK.md.
