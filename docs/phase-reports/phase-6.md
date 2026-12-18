# Phase 6 · Detection and incident review

Work on `ai-siem-v3-expanded` started from Phase 5 commit `1d25a93f66b4432adc32f4a299b465eca6791dd3`. Earlier phases were preserved in `394fc6c38aa9dc16d4cb47e6d4f593f89f11c358`. The push was explicitly requested. The legacy project was neither started nor migrated. No Phase 7 work or model promotion was performed.

## Scope and decisions

- Every new receipt enters the appropriate partial window in the same PostgreSQL transaction as ingestion. Duplicate IDs with identical content are acknowledged once. Conflicting IDs roll back the entire batch. Unrelated records remain searchable.
- Indexed Blue Gene/L fixture windows of eight go to the pinned, loopback-only Transformer. The worker checks model identity, feature version, benchmark, ordered evidence IDs, finite values, threshold decision and unknown count. The internal credential remains server-side. Failures never substitute a zero or fallback prediction.
- Three consecutive SSH failures on one agent and source within five minutes are a separate versioned rule. The Linux collector recognizes common sshd result prefixes before redaction. It uses collection time, which can exaggerate bursts during catch-up. The rule cannot distinguish users and has no measured attack accuracy.
- A worker lease protects against stale writes. A score, alert, correlation, timeline entry and audit record commit together. Each job at or above its threshold creates one alert. The agent, source, detector and half-hour UTC bucket of the window end determine the incident. Authentication alerts have high severity and benchmark alerts medium. These are policy defaults. Fixed boundaries can split related activity and late arrivals can reopen a resolved case.
- Workspace membership gates all reads and actions. Review requests carry a unique per-actor, per-incident UUID. Claims, releases, resolution, reopening and feedback use a row lock and leave history. Other analysts may give feedback but cannot change someone else's assignment. Feedback has no path to training.
- Initial migrations create only the new detection and incident tables. There is no historical backfill. The [OpenAPI contract](../architecture/api.yaml) documents six additional session-protected routes, CSRF for actions and 25-row pages. The [runbook](../native.md#scoring-and-review) covers startup, operator retry, retention and rollback.

## Evidence from native tests

A temporary PostgreSQL 16 database, a dedicated index on loopback OpenSearch 2.19.3, the Python endpoint, Django, FastAPI, Vite and headless Chromium ran on CPU. The first index bootstrap ran before OpenSearch was ready. Retrying after startup verified the mapping. The environment occupied port 8000, so the test used port 18000 for Django and the matching Vite proxy override. The default port is unchanged. No external inference provider was used.

| Measurement per replay | Observed |
|---|---|
| Inputs | 400 held-out Loghub BGL events and 9 explicitly synthetic authentication records |
| Duplicate replay | 818 event submissions, 409 distinct indexed events |
| Missing inference credential | 50 pending jobs with errors and null scores, two completed rule jobs, zero model alerts |
| Credential restored | 50 Transformer windows and two rule windows completed, no pending or failed jobs |
| Alert decisions | 12 benchmark alerts matching the frozen evaluation and 2 rule alerts |
| Incidents | 12 benchmark incidents and 1 authentication incident containing both rule alerts |
| Browser | Session, registration, heartbeat, filtered search, job pagination, ordered evidence, ownership, feedback, resolution, reload and logout passed |

Two independent browser runs passed in distinct workspaces on the same disposable database and index. Each workspace saw only its own 409 events, 52 jobs and 13 incidents. During the second missing-credential test the worker retried 48 jobs within the same invocation. The 98 failed attempts still represented only 50 pending jobs.

Each replay verified all 12 model alerts against the reviewed manifest version, threshold, ordered IDs and timeline links. The frozen [Phase 5 evaluation](phase-5.md) found six tagged windows and six false positives among the alerts. There were 303 unknown event signatures in 400 events. This sample is sparse, mixes nodes and does not validate production attack detection. The login exercise used synthetic fixtures. No real authentication logs were accessed.

## Verification commands

Run from the repository root with the environments and local services in the [native guide](../native.md) and [ML guide](../ml/README.md).

- `python services/django/manage.py migrate --noinput` applied cleanly on a fresh database. In `services/django`, `python manage.py check`, `python manage.py makemigrations --check --dry-run` and `python manage.py migrate --check` passed. `python manage.py test` passed 17 tests covering access, CSRF, stale leases, retries, missing evidence, invalid responses, deduplication, correlation and lifecycle.
- `python -m unittest discover -s tests` passed 6 collector tests. `python -m pytest -q ml/tests` passed 19 tests with one Starlette test-client deprecation warning.
- `python -m services.ai.smoke` ran against the reviewed Transformer with four warmups and 20 timed requests. Loopback p95 was 52.042 ms in this run. Readiness, authentication, incompatible pin and invalid schema checks passed.
- In `frontend`, `npm test` passed 4 contract tests. `npm run typecheck`, `npm run lint` and `npm run build` passed. Eight existing lint warnings and a stale Browserslist data warning remain. No package update was needed.
- `python services/django/manage.py bootstrap_events` verified the mapping. `SIEM_DJANGO_PORT=18000 SIEM_DISPOSABLE_TEST=yes SIEM_INCIDENT_TEST=yes python scripts/smoke_replay.py` used the Playwright interpreter with Django's Python on PATH for child processes. The intentional missing-credential worker invocation exited nonzero. Restoring the credential drained the jobs. The next worker run produced no duplicates.
- `ruff check services/django python_agent scripts tests ml services/ai` and `ruff format --check services/django python_agent scripts tests ml services/ai` passed. The OpenAPI YAML parsed and local references resolved. `git diff --cached --check 1a79c14` checked the entire proposed change.

## Changed files and remaining limits

- The new `services/django/detection/` and `services/django/incidents/` packages include both initial migrations, worker command, contracts, correlation and tests. Registration and ingestion changes are in `services/django/config/{settings,urls}.py` and `services/django/telemetry/views.py`.
- Endpoint and test changes are in `python_agent/collector.py`, `tests/test_agent.py`, `tests/fixtures/auth-series.jsonl`, `scripts/smoke_replay.py` and `scripts/incident_replay.py`.
- Frontend changes are in `frontend/src/App.tsx`, `frontend/src/components/layouts/AppLayout.tsx`, `frontend/src/lib/api.ts`, `frontend/src/pages/Review.tsx`, `frontend/tests/auth.test.mjs` and `frontend/vite.config.ts`.
- Documentation changes are in `README.md`, `docs/native.md`, `docs/ml/README.md`, `docs/architecture/api.yaml` and this report. Datasets, runtime state, secrets and model weights remain outside Git.

No live deployment, production-scale load, real host monitoring or disaster-recovery drill was attempted. Unfinished windows wait for more input. Data and audit history persist until a retention policy is implemented. Review the rule, severity and bucket choices before operational use. The next roadmap task, after approval, is Phase 7 scoped retrieval and cited investigation with abstention tests.
