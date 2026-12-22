# Phase 8.6 · Local infrastructure

Started on the clean `ai-siem-v3-expanded` branch at `78ba5410b85e33526622d35682ff338e9775040b`. The [native guide](../native.md) covers a single Linux laptop, optional AirFiber inventory exports and future servers. No paid API, cloud account, privileged software or changes to a live connection were needed.

## Scope

- Extended Django agents with machine type, an optional admin-only host label, a health sample migration, scoped history, receipt deduplication, seven-day UTC statistics and a bounded retention command. Authenticated identity remains the enrolled UUID.
- Added the Python health collector with psutil, per-interface counters, process and connection counts, optional Wi-Fi level, approved device labels and opt-in HTTPS timing. System and application file inputs send severity metadata through the existing delivery queue.
- React Agents links to a health page and filtered Events and Network views. API schemas, collector and Django tests, frontend contracts and a disposable browser replay accompany the changes.

## Checks

From the repository root, `python -m unittest discover -s tests` passed 16 tests. A local `sample("lo")` read verified disabled connectivity checks and missing router data. In `services/django`, `python manage.py makemigrations agents`, `python manage.py migrate --noinput` on disposable PostgreSQL, `python manage.py makemigrations --check --dry-run` and `python manage.py test agents telemetry --noinput` succeeded with eight tests. In `frontend`, `npm test` passed ten contracts and `npm run typecheck` passed. Ruff and Git whitespace checks passed. Full regression results follow in the Phase 9 report.

`SIEM_DISPOSABLE_TEST=yes SIEM_HEALTH_TEST=yes python scripts/smoke_replay.py` passed on Chromium with Django, Vite and OpenSearch. The test enrolled a temporary identity, received two loopback samples, displayed synthetic router data, submitted a synthetic application log entry and checked the 390-pixel layout. No live router or external connectivity check was performed.

## Limits

The actual Linux laptop, Jio AirFiber export capabilities and future AWS or physical agents were unavailable here. Router inventory requires a fresh operator-supplied export. Host counters cannot measure other Wi-Fi clients. Only health retention has an operator pruning command. No live deployment, data purge, external lookup, router change or model training occurred. The user also approved the next isolated lab phase.
