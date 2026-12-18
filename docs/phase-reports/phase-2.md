# Phase 2 · Endpoint ingestion and event search

Local branch ai-siem-v3-expanded, base 1a79c144b08b0bbcffd03d398c57b5a90b9ddac3. Both phases were explicitly authorized together. Phase 3 and later work have not started. No push, commit, merge, legacy runtime startup, live database migration, external telemetry, network diagnostics, packet capture or model training.

## Changed areas

| Files | Responsibility |
|---|---|
| python_agent/{__main__,collector,transport}.py | Stable UUID, private credential state, read-only file input, isolated fixture replay, bounded checkpointed queue, retries and heartbeat |
| services/django/agents/{auth,models}.py, config/{settings,urls,limits}.py | Agent-specific bearer identity isolated from browser sessions, revocation recheck, request bounds and routes |
| services/django/telemetry/ with 0001_initial.py | PostgreSQL receipt and retry state, normalization, validation, workspace-filtered search and management commands |
| infra/opensearch/events-v1.json | Explicit types, strict mapping, non-indexed attribute object, one local shard |
| frontend/src/{App.tsx,lib/api.ts,pages/Events.tsx,pages/Agents.tsx,components/layouts/AppLayout.tsx}, frontend/vite.config.ts | Authorized real event list, details, filters, queue status, failure states and enrollment UI. /logs redirects to /events. Vite preserves the host for CSRF. |
| tests/test_agent.py, tests/fixtures/auth.jsonl, services/django/telemetry/tests.py, frontend/tests/auth.test.mjs, scripts/smoke_replay.py | Local unit tests, synthetic data and opt-in browser workflow |
| docs/native.md, docs/architecture/api.yaml, docs/phase-reports/ | Native setup, recovery, endpoint contracts and evidence |

See the Phase 1 report for additional auth and foundation files. Existing agent/, backend/, docker/ and frontend/package-lock.json have zero diff against the base. The Phase 0 report was preserved.

## Real verification

A private native PostgreSQL 16.2 cluster ran via the pgserver 0.1.4 development binaries on a local-only Unix socket. The official OpenSearch minimal Linux 2.19.3 archive passed SHA-512 verification and ran on loopback with a 384 MiB heap. Only labeled test fixtures and temporary test users were used. These are disposable test services. The native runbook describes the supported configuration and the isolated fixture variant.

| Working directory and command | Outcome |
|---|---|
| services/django — `python manage.py makemigrations telemetry`, `python manage.py migrate --noinput` | Created and applied the initial delivery schema on the disposable database |
| services/django — `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py migrate --check` | No issues, drift or unapplied migrations |
| services/django — `python manage.py test` | 8 passed, including auth, CSRF, roles, agent isolation, revocation, malformed and oversized batches, conflict rollback, duplicate delivery, redaction, search outage, scoped filters, bounded retries and failed-row recovery |
| Root — `python -m unittest discover -s tests` | 5 passed, including restart, file rotation, queue bounds, acknowledgments, retries, TLS requirement and malformed input |
| Root — `ruff check services/django tests python_agent scripts` and `ruff format --check services/django tests python_agent scripts` | Passed with Ruff 0.17.8 |
| frontend — `npm test`, `npm run typecheck`, `npm run lint`, `npm run build` | 3 contract tests passed, strict null checks passed, 0 lint errors and 8 inherited warnings, build passed. Browser compatibility database is stale. |
| services/django — `python manage.py bootstrap_events`, `python manage.py index_events --replay-indexed` | Mapping created then verified again. Reindexing 2 retained documents succeeded without duplicate IDs. |
| Root — `SIEM_DISPOSABLE_TEST=yes python scripts/smoke_replay.py` with Playwright and Chromium, Vite at 127.0.0.1:5173 and Django at 127.0.0.1:8000 | Passed twice in separate workspaces. The browser interpreter was the cloud Python runtime with backend virtualenv Python on PATH for CLI subprocesses. |
| Root — `git diff --check` and `git diff --exit-code HEAD -- agent backend docker frontend/package-lock.json` | Passed |

The first browser signup check returned 403 with the Vite shorthand proxy. Direct Django returned normal validation errors for the same empty submission. Explicit changeOrigin false corrected proxy host handling. The browser then verified CSRF signup, login, reload, registration and logout. Each full smoke run enrolled the local UUID through the browser, delivered two synthetic records twice, heartbeated, indexed exactly two receipts and found only its own two records. Message search returned one matching record and its detail contained the correct agent ID. PostgreSQL counted four indexed receipts across both runs with no outstanding rows. OpenSearch _count returned four with zero failed shards.

## Limits and next gate

No release-readiness claim. Native authenticated TLS OpenSearch, real Linux logs, sustained load, full-disk behavior, multi-worker crash timing and production backup/restore remain untested. Failure and retry tests use controlled mocks. The local minimal instance is unsuitable for live evidence. Inspect docs/native.md for retention, log rotation, credential storage and redaction constraints. Review the eight lint warnings and refresh browser data in a separate dependency review.

The next roadmap item after approval is Phase 3, dataset provenance, leakage-safe splits, reproducible preprocessing and classical ML baselines. This report includes no benchmark or detection claims.

All 13 OpenAPI paths parsed and local references resolved. After verification the disposable PostgreSQL, OpenSearch, Django and Vite processes were stopped. No service was installed globally.
