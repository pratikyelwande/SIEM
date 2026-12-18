# Codex first task — Phase 0 only

Repository: pratikyelwande/SIEM
Target branch: ai-siem-v3-expanded
Read AGENTS.md and SIEM_DEVELOPMENT_PLAN.md in full before editing.

Objective: establish verified development baseline and reuse inventory for the AI-first rewrite. Do not implement later phases yet.

1. Confirm exact branch, commit, git status, local modifications and instructions. Inspect main, Pratik and current branch differences without merging or overwriting. If branch is unavailable or checkout is dirty in a conflicting way, stop and report.
2. Audit existing React source (auth contracts, mock pages, reusable UI), Spring Boot backend, Go agent, Docker/OpenSearch mapping and Python placeholder. Verify previous planning observations and document corrections. Identify retained assets and legacy-only files. Do not start legacy services merely to audit them.
3. Inspect actual Python/Node/npm/Linux, CPU/RAM/disk and native PostgreSQL/OpenSearch availability. Run feasible existing frontend build/typecheck/lint/tests using existing lockfile; only install dependencies with allowed network access and without changing unrelated lockfiles. Record exact commands and errors/skip reasons. Do not require Docker or GPU, install system packages with sudo or run live migrations.
4. Write docs/phase-reports/phase-0.md with branch/commit, present status, reusable file inventory, mocked/partial features, known technical debt, actual checks, resource constraints, native setup prerequisites, secret-handling gaps (do not reproduce secrets), and concrete Phase 1 proposal (Django custom user, PostgreSQL, DRF auth, agent registry and React auth contract tests). Draft ADRs/API contracts only where useful; no runtime scaffold, source rewrite, model training, live network access/configuration or destructive changes.
5. Return a concise audit summary, files changed, test commands/results, blockers and next task. Stop. Do not push/merge; await explicit Phase 1 authorization.

Acceptance: repository contents preserved, current state verified rather than assumed, phase report exists, reproducible commands documented, failures visible, no implementation outside Phase 0.
