# Phase 11 · Unified frontend and hardening

Work started on clean `ai-siem-v3-expanded` at `67aaf9ef9e1d6f58e33317c69e062a24130dafa8`. See the [native UI runbook](../native.md#phase-11-workspace-ui) for setup, keyboard controls, test isolation and rollback. The legacy project was left in place. No new runtime dependency, external provider, real router change or live data migration was required.

## Operator experience

- The authenticated home page combines event receipts, active agents, alerts, unresolved incidents, scoring job outcomes and the number of approved triage models. The activity chart switches between receipt volume and alert creation. The last five alerts link to their evidence. A failed request replaces the summary with a retry action. Fixture sources and synthetic workspaces are labeled.
- The existing network, event, agent, health, lab, incident, advisory, scoring, investigation and training screens use one responsive layout. Authenticated screens load on demand. The existing model view retains measured results, drift and review gates. Network role masking and lab approvals remain server enforced.
- Navigation includes keyboard page search, mobile drawer, collapse controls, skip link, visible focus and an accessible chart readout. Entrance and chart motion are brief. Settings and system preferences can independently disable it. No new account, credential or telemetry data is written to browser storage.
- Settings shows the selected role, local collection and retention guidance and administrator-only workspace activity. It cannot remotely grant roles, change collectors or enable integrations. The terminal operator retains those authorities.

## Contracts and data

`GET /api/v1/workspaces/{workspace}/overview/?period=day|week` requires a session and current membership. It returns 24 hourly or 7 daily UTC buckets through the current partial interval. Server receipt time avoids reliance on untrusted endpoint clocks. Event receipts include pending or failed indexing. Recent alerts use server creation time. All current counts have separate semantics from the selected period. Agent status uses the existing three-minute check-in threshold. Job counts report recorded work, without assuming a running inference service. The dashboard reads PostgreSQL and makes no polling calls to OpenSearch, the private AI API or external services. The page requests an update every minute while visible, with cancellation and a 15-second timeout.

`GET /api/v1/workspaces/{workspace}/audit/?page=1` requires a current administrator membership. Both reports check scope before data access, use the existing session throttle, return 404 for unavailable scopes and disable response caching. Audit pages are limited to 25 records and omit raw target values. API responses exclude telemetry bodies, credentials, addresses and model files. The frontend checks scope and response shapes before rendering. Console links into pre-existing list views may span all authorized workspaces. Direct alert links are object scoped.

`telemetry.0002_receipt_ingestion_index` adds a PostgreSQL expression index over the existing agent key and the server-written ISO UTC receipt timestamp. No new tables or changes to evidence content. The summary uses database aggregates with fixed result sizes. Counts over long-lived incident and scoring history still scale with stored rows. The separate reads can reflect concurrent updates between queries.

## Changed files

- Guides and contracts — `README.md`, `docs/native.md`, `docs/architecture/api.yaml`, `docs/phase-reports/phase-11.md`.
- Django under `services/django/` — `config/urls.py`, `incidents/overview.py`, `incidents/test_overview.py`, `telemetry/models.py`, `telemetry/migrations/0002_receipt_ingestion_index.py`.
- Frontend entry points — `frontend/index.html`, `frontend/public/siem.svg`, `frontend/src/App.tsx`, `frontend/src/main.tsx`, `frontend/src/index.css`.
- Under `frontend/src/` — `lib/api.ts`, `lib/preferences.ts`, `components/auth/LoginForm.tsx`, `components/auth/SignupForm.tsx`, `components/auth/Signal.tsx`, `components/routes/PublicRoute.tsx`, `components/layouts/AppLayout.tsx`, `components/layouts/console.css`, `pages/Auth.tsx`, `pages/Overview.tsx`, `pages/overview.css`, `pages/Settings.tsx`, `pages/Events.tsx`, `pages/Models.tsx`.
- Regression coverage — `frontend/tests/overview.test.mjs`, `scripts/smoke_replay.py`, `scripts/overview_replay.py`, `scripts/learning_replay.py`.

## Verification

All browser work used headless system Chromium on loopback with disposable accounts and fixtures. The isolated native setup used PostgreSQL 16, Django on port 18011, Vite on 5173 and minimal OpenSearch 2.19.3 on 19200. OpenSearch used a 384 MiB heap, loopback-only unauthenticated disposable indexes and no live telemetry. No legacy server was started.

```sh
python services/django/manage.py migrate --noinput
python services/django/manage.py bootstrap_events
python services/django/manage.py bootstrap_flows
ruff check services/django python_agent scripts tests ml services/ai
ruff format --check services/django python_agent scripts tests ml services/ai
python -m unittest discover -s tests
(cd services/django && python manage.py test incidents.test_overview --noinput)
(cd services/django && python manage.py check && python manage.py makemigrations --check --dry-run && python manage.py migrate --check && python manage.py test --noinput)
(cd frontend && npm test && npm run typecheck && npm run lint && npm run build)
```

- Fresh migration and index bootstrap passed. No Django system issues, changes pending or missing migrations. All 28 agent tests, three targeted overview tests and the complete 64-test Django suite passed. Coverage includes anonymous and cross-workspace denial, analyst restrictions, empty periods, fixture labeling, pagination and an eight-query fixture summary.
- A separate local check resolved OpenAPI references and validated day, week and audit HTTP payloads against the documented schemas. The initial anonymous session check returned the expected 401.

The browser interpreter used Playwright with system Chromium. The child process PATH resolved Python to the Django environment. The network and lab runs used different synthetic workspaces.

```sh
SIEM_DISPOSABLE_TEST=yes SIEM_HEALTH_TEST=yes SIEM_LAB_TEST=yes SIEM_OVERVIEW_TEST=yes python scripts/smoke_replay.py
SIEM_DISPOSABLE_TEST=yes SIEM_OVERVIEW_TEST=yes SIEM_NETWORK_TEST=yes python scripts/smoke_replay.py
```

- The first visual check timed out during cold Vite dependency optimization. A retry waited for rendered content and succeeded. Event search returned a visible 503 while OpenSearch was starting. The cluster logged startup coordination retries and low file descriptor and virtual memory mapping limits before reaching green. No system settings were changed.
- The initial combined replay passed agent enrollment, indexing, search, health, simulated lab restoration, cancellation and read-only analyst checks. Its subsequent admin-history assertion timed out because the lab scenario had already downgraded that account. Moved the overview checks before any role-changing scenarios. Permissions were unchanged.
- The corrected overview and network replay passed signup, session handling, empty state, deduplication, search, fixture notice, time switching, keyboard chart navigation, injected 503, stale counter suppression, retry, keyboard page search, administrator audit, saved and system motion preferences, drawer focus return, mobile sizing, baseline review, flow filters, analyst masking, linked alert evidence and logout.
- Visual inspection covered sign-in and the populated dashboard at 1360 and 390 pixels. The check exposed an unwanted utility outline around the job chart and squeezed event search on mobile. The styles now isolate the chart and give mobile search a full row.
- With the private CPU inference service and a separate synthetic workspace, `SIEM_DISPOSABLE_TEST=yes python scripts/learning_replay.py` passed two simulated approvals, version-pinned reloads, model verification, rollback, mobile layout, read-only analyst controls and sign-out. This test exercised the release workflow only. No operational model was deployed.
- All 16 frontend tests, TypeScript, lint and production build passed. ESLint reported the eight existing Fast Refresh warnings in unchanged components. Vite reported stale Browserslist data. The initial JavaScript bundle was 430.57 kB (132.84 kB gzip). Route chunks load on demand. The overview JavaScript chunk was 9.99 kB (3.84 kB gzip).
- A local Chromium check loaded the compiled assets against the same-origin Django API. The populated overview fit widths 320, 390, 768, 1024 and 1360 pixels. Mobile navigation, full-row search and return to Overview worked. Stopping OpenSearch after the network test exposed the expected event-search failure while the overview remained usable.
- Ruff checks and formatting passed. `git diff --cached --check` passed. The staged-file secret and artifact review identified only the existing runbook command that generates a new random token locally.

## Local measurements

A separate synthetic workspace contained 14,630 receipt records across seven elapsed days, four agents, 220 scoring jobs, 20 alerts and four incidents. It was used only for rendering and read performance. These rows were generated directly in the disposable database, separate from end-to-end collector fixtures. After warmup, 20 sequential authenticated HTTP GETs per period ran against loopback Django with a two-CPU quota and 8 GiB memory limit. Times include HTTP and JSON parsing. P95 is the 19th sorted duration. This is a small development measurement without concurrent users.

| Calendar window | Receipts in range | Median | P95 | Response bytes |
|---|---:|---:|---:|---:|
| 24 UTC hours | 2,064 | 123.2 ms | 297.0 ms | 3,019 |
| 7 UTC days | 13,400 | 167.5 ms | 420.1 ms | 1,890 |

The endpoint includes the current partial interval. Records in the earlier partial day of the generated seven-day span fall outside the seven calendar buckets. A single RSS sample after the requests showed Django at 56 MiB, Vite at 176 MiB and OpenSearch at 607 MiB. These are individual processes, excluding PostgreSQL workers, browser and private inference. They do not estimate total or peak memory on the target laptop.

## Phase gate

The implementation is ready for review on the expanded branch. Next, test the local experience on the intended Linux laptop with consented logs, measure longer-running resource use, and review retention, backup, deployment and operational security before real data collection. Keep privileged changes disabled. No Phase 12 work or remote push was performed.

The browser verification used Chromium. Screen-reader testing, other browser engines, concurrent production loads, an independent security review, real router and cloud integrations, live model accuracy and laptop performance remain unverified. This phase did not rerun the separate ML benchmark suite or a live LLM retrieval evaluation.
