# Phase 8 · Network visibility

Implemented on `ai-siem-v3-expanded` from the clean Phase 7 commit `af25f9d4e69ea9a69763c1b2015185d05dcc129b`. GitHub matched that base. Phase 8 is local and stops before Phase 9. Legacy files, other branches and user work were preserved.

## Findings

The existing agent enrollment, delivery receipts, scoring worker and correlation pipeline handled network history without a separate service. The agent UUID stayed constant as the fixture's observed MAC and addresses changed. The original and active baselines are independent. Selecting the latest snapshot records the previous selection, workspace audit event, user and time. The application exposes no device configuration actions.

One browser replay submitted two distinct synthetic observations and repeated the second. PostgreSQL retained two snapshots, two route runs, two capture sessions, five flow summaries and one change. The scoring worker created one alert and one incident with two ordered evidence IDs. Network events index field names and status. Detailed addresses stay behind workspace and role checks. Browser tests confirmed these behaviors.

| Check | Result |
|---|---|
| Read-only collector | A local Linux loopback read returned both address families. Unknown link state, hardware address and gateway stayed unknown. |
| Egress history | Stubbed IPv4 success and IPv6 timeout were cached separately. An error preserved the prior successful value. Default operation made no external lookup. |
| Capture limits | Extra payload fields, bad ports, unrelated endpoints, oversized batches, excessive duration and dropped packets marked complete were rejected. A 64-row capture returned 14 rows on page three. |
| Flow detail | The earlier complete fixture had zero traffic. The incomplete capture recorded two drops and five summaries, three TCP. Missing, partial and mismatched search results failed closed. |
| Route evidence | Hop 2 stayed unknown without invented RTT. A temporary private Unix socket simulated the approved site adapter. Tests covered destination rejection, cooldown and missing adapter. |
| Baseline and scope | An identical request was idempotent. Stale selection returned 409. Analysts received masked details and 403 for selection. A nonmember received 404 before search. |
| Review | The evidence link opened the matching history row at desktop and 390-pixel widths. A subsequent analyst login state masked endpoints, MACs, gateways, ports and route addresses. |
| Recovery | After three independent browser runs, replaying all 12 retained events produced zero delivery errors. The before and after inventory, history and flow responses matched byte for byte. The database retained six snapshots, six captures, six runs, 15 summaries and three incidents. |

The deterministic rule `network-rule-v1` recorded three changed fields in the paired fixture. IPv6 lookup failure kept the evidence classification incomplete. A separate test grouped two unexplained changes for the same agent into one incident. These synthetic cases cannot estimate attack precision, recall, false positives or detection delay in the field. No reviewed network training corpus was available. No learned network model was trained and no unrelated model was used. AI investigation abstains for this detector.

## Checks performed

The native stack used disposable PostgreSQL database `siem_phase8`, loopback OpenSearch 2.19.3 with separate event and flow indexes, Django on port 18000, Vite on 5173 and headless Chromium. All test services were stopped after verification. The [runbook](../network.md) covers prerequisites and reproduction.

| Command | Result |
|---|---|
| In `services/django`, `python manage.py makemigrations network` then `python manage.py migrate --noinput` | Generated and applied the initial network migration on a fresh database |
| `python services/django/manage.py check`, `python services/django/manage.py makemigrations --check --dry-run`, `python services/django/manage.py migrate --check` | Clean, no pending changes |
| `python services/django/manage.py bootstrap_events` and `python services/django/manage.py bootstrap_flows` | Both mappings verified, including repeat flow bootstrap |
| In `services/django`, `python manage.py test --noinput` | 33 passed |
| `python -m unittest discover -s tests` | 13 passed |
| `python -m pytest -q ml/tests` | 25 passed with one existing Starlette test-client deprecation warning |
| `ruff check services/django python_agent scripts tests ml services/ai` and `ruff format --check services/django python_agent scripts tests ml services/ai` | Passed, 90 formatted files |
| In `frontend`, `npm run test`, `npm run typecheck`, `npm run lint`, `npm run build` | Seven tests passed. Typecheck, lint and production build passed with eight existing Fast Refresh warnings and stale Browserslist data. |
| `SIEM_DISPOSABLE_TEST=yes SIEM_NETWORK_TEST=yes python scripts/smoke_replay.py` | Three successful replays using Playwright's Python with the Django environment on PATH. The final two also verified analyst masking. |
| `python services/django/manage.py index_events --replay-indexed` then `python services/django/manage.py score_events` | All 12 receipts reindexed. No additional scoring or incidents. |

A supplemental PyYAML and JSON Schema check resolved local OpenAPI references and validated 14 bodies after translating OpenAPI nullable types. Inputs included the two labeled fixtures and 12 scoped responses from three disposable workspaces. The initial schema check found duplicate YAML anchors, which were removed. The first Django test run found an authentication test that bypassed authentication and a mistaken retry order assertion. Both were corrected before the full suite passed. Ruff also found one import ordering issue, since corrected.

## Changed files

- The endpoint and common validator live in `python_agent/{network,network_schema}.py`. Tests use `tests/test_network.py` and generated `tests/fixtures/network-{first,change}.json`.
- `services/django/network/` adds models, the initial migration, authenticated ingestion, workspace views, URLs, search, the flow bootstrap command and tests. Integration changes cover `config/{settings,urls}.py`, `detection/{queue,scoring}.py`, `knowledge/analysis.py`, `telemetry/{search,serializers}.py` and `telemetry/management/commands/index_events.py`. OpenSearch uses `infra/opensearch/flows-v1.json`.
- React changes cover `frontend/src/App.tsx`, `components/layouts/AppLayout.tsx`, `lib/api.ts`, `pages/{Network,Events,Review,Analyst}.tsx` and `frontend/tests/network.test.mjs`. The browser regression uses `scripts/{smoke_replay,network_replay}.py`.
- Documentation includes `README.md`, `docs/native.md`, `docs/network.md`, `docs/architecture/api.yaml` and this report.

## Remaining validation and next decision

The authorized physical lab gate remains open. The implementation accepts passive metadata from a site-approved exporter and bounded route measurements from a site adapter. This checkout includes a simulated adapter for tests. No physical exporter or dedicated lab destination was supplied. No real packets were captured, external IP provider contacted, active network probes sent, live data migrated or interface settings changed.

Before operational use, validate the approved adapter on an isolated lab host, review local permissions, test loss accounting and hardware replacement, and define retention and disk budgets for PostgreSQL and OpenSearch. The test stores keep accepted history until explicitly retired. After Phase 8 review and approval, the next planned task is Phase 9 controlled configuration tests, beginning with dry runs and simulated failure and restoration paths.
