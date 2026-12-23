# Phase 12 · Network visibility and change auditing

**Status** — Implemented on `feat/phase-12-network-visibility`. The disposable workflow passed on the cloud host. Live Linux Mint acceptance remains open. See the [Jarvis runbook](../native.md#phase-12-operator-workflow) and [architecture decision](../architecture/phase-12.md).

## Baseline and trace

The initial clean checkout was `ai-siem-v3-expanded` at `8394c50`. `git status -sb`, `git worktree list`, `git log -3 --oneline`, `git ls-remote origin refs/heads/ai-siem-v3-expanded refs/heads/feat/phase-12-network-visibility` and `git diff --stat HEAD origin/ai-siem-v3-expanded` identified the verified base `d410b20a45d276d9e4851ddf95bdd24f62f9179b`. Its changes were the MIT license and README. Created the feature branch using `git switch -c feat/phase-12-network-visibility d410b20`. No main checkout, merge, push, external scanning, system package changes, firewall changes or legacy services were used.

| Baseline status | Evidence traced and reuse |
|---|---|
| Exists and works | Python network validator, spool and UUID → authenticated Django observation → PostgreSQL interface, immutable snapshots and baseline selection → Network history. Reused masking, before/after, replay and opt-in egress cache. Tested on fixtures. |
| Exists but not wired | Agent health and Overview lacked identity. The operator needed distinct route and flow histories beyond the existing snapshot detail. The existing identity alert linked to the snapshot pair but had no network Analyst review. |
| Fixture only in this environment | Local lab export → capture, flow receipts and ordered hops → verified OpenSearch flows and Network. Existing in-memory lab simulator → validated rollback readings. No Jarvis adapter, external provider or physical rollback was exercised. |
| Missing | IPv6 profile, Linux scope, stale display, approved report ingestion and comparisons, topology, planned-window context, finite schedules, service alerts and scoped network explanations. The legacy scanner and scheduler were excluded. |

## Changes and acceptance

- **12A** — `fa7b4d6` and `33d9dd5`. The collector preserves address prefixes and Linux scope. Profile methods are explicit. A missing permanent MAC stays unknown. The first non-null observed MAC survives baseline changes. Server-side masking and the enrolled UUID survived fixture changes. Checked stale, disabled, missing and failed egress with no provider contact.
- **12B** — `fe80092`. An administrator approves an exact target in a separate audited step. Normalized, dated report receipts exclude CLI arguments, raw XML and banners. Two generated reports produced one newly open port, one confirmed closure, one omission and one changed service. Duplicate, late, conflicting, malformed, oversized, DTD, cross-workspace and restricted-role cases were tested. No actual report was committed.
- **12C** — `670d1d9`. Separate runs feed Route hops and Flow history. The map projects scoped PostgreSQL evidence, retains unconnected assets, links sources and excludes no-reply edges. The keyboard list, complete empty capture, incomplete capture with five summaries and dropped metadata, indexed filters and masking were checked. No new export or capture endpoint exists.
- **12D** — `b7c101b`. Windows are matched by interface, field and observation time. The end boundary stayed unexplained. Schedule approval is local, finite and bound to the plan. Verified duplicate claims, cancellation, missed slots, lost result acknowledgement, ambiguous starts, permission loss, simulation and restart without repeating work. Browser replay confirmed exactly one fixture receipt check and a separate in-memory rollback. Only the simulator can be invoked by a schedule.
- **12E** — `fe240a9` and `b8223d1`. New identity jobs evaluate scoped PostgreSQL receipts. Old rule jobs retain their original indexing contract. Confirmed openings link to two reports. Tested map → alert → comparison, cited review, missing evidence, unsupported attribution, invalid generated output, analyst masking and denied reads. Private generation used deterministic test doubles. Browser review showed the evidence-only fallback. No model training or promotion took place.

## Verification

The execution host was Debian 13 with two CPU cores of quota and 8 GiB memory limit. CPython 3.12.14, Django 5.2.20, PostgreSQL 16.2, Node 24.22.3 and npm 11.19.1 were available. PostgreSQL ran as an unprivileged user with an isolated cluster, private Unix socket and no TCP listener. The development login had no database creation rights. A separate test role owned the disposable test database. The old demo databases were never targeted.

Reviewed the baseline plan before applying its 27 migrations, then repeated plan review for each of the three additive network migrations. 0003 adds approved assets and report receipts, 0004 adds windows, schedules and occurrence records, and 0005 adds protected service findings. The final graph had no unapplied migrations. No existing receipts were rescored or migrated into inventory.

Commands below use the private development environment and a separate test role. Playwright used system Chromium with the backend interpreter on the child PATH. Server processes ran in separate shells.

```sh
python services/django/manage.py check
python services/django/manage.py migrate --plan
python services/django/manage.py migrate --noinput
python services/django/manage.py runserver 127.0.0.1:18012 --noreload
(cd frontend && SIEM_DJANGO_PORT=18012 npm run dev -- --host 127.0.0.1 --strictPort)
python services/django/manage.py makemigrations --check --dry-run
python services/django/manage.py migrate --check
python -m unittest discover -s tests
(cd services/django && PGUSER=tester12 python manage.py test --noinput --keepdb)
python -m pytest -q ml/tests/test_rag.py
ruff check services/django python_agent scripts tests ml services/ai
ruff format --check services/django python_agent scripts tests ml services/ai
(cd frontend && npm test && npm run typecheck && npm run lint && npm run build)
python services/django/manage.py bootstrap_events
python services/django/manage.py bootstrap_flows
python services/django/manage.py index_events
SIEM_DISPOSABLE_TEST=yes SIEM_OVERVIEW_TEST=yes SIEM_NETWORK_TEST=yes python scripts/smoke_replay.py
SIEM_DISPOSABLE_TEST=yes SIEM_PHASE12_TEST=yes python scripts/smoke_replay.py
git diff --check d410b20
```

| Result | Outcome |
|---|---|
| Agent | 30 passed |
| Django | 79 passed against disposable PostgreSQL |
| Frontend | 18 passed. Typecheck and build passed. ESLint reported eight baseline warnings and no errors. |
| Private AI | Seven tests passed. A Starlette test client deprecation warning remains. |
| Contracts | 207 internal references resolved across 52 paths. Authenticated interface and history responses validated against the schemas using an offline check. |
| Python quality | Ruff lint and formatting passed. |
| Chromium | Both replay scenarios passed. Checked fixture identity, service changes, map, citations, scheduling, keyboard, analyst downgrade, mobile and desktop. |
| Cleanup | Preview left three synthetic reports untouched. Explicit cleanup removed one expired unreferenced report and retained the linked pair and finding. |

The event and flow tests used a distinct loopback-only OpenSearch 2.19.3 instance on 19212 with transport on 19312 and a 384 MiB heap. Both disposable indexes were green. One cloud RSS sample during testing measured approximately 58 MiB for Django, 194 MiB for Vite and 604 MiB for OpenSearch. This excludes browser, PostgreSQL, other workers and build usage. It is not a Jarvis capacity measurement.

The initial proxy request arrived before Django startup and returned 500. The subsequent anonymous session check returned the expected 401. TypeScript caught missing loading and route parameter guards. The first report replay selected a hidden filter option, and the first schedule replay could not locate the Activity selector. The test now checks visible text and the fields have explicit labels. A stale synthetic IPv6 timestamp correctly failed validation in the window test. The corrected test disables egress for that case. Running Django discovery from the repository root found zero tests. The reported count comes from the Django directory. Browserslist data remains outdated. No system settings were changed.

## Outstanding live acceptance

No shell or enrolled agent on Jarvis was available here. Transfer the verified private branch bundle to the laptop and follow the native guide in a local Codex session. Compare the real Wi-Fi interface with the rendered values while egress remains off. Only compare real lab reports if separately produced and approved. Verify live adapters only when local evidence is available. Check the laptop's memory and responsiveness with search on and off. The identity of any physical change actor, the physical state of the router and live model accuracy remain unverified. No physical change is required.

## Changed files

Relative to the verified base, this phase changes 56 files including this report.

- `README.md`
- `docs/analyst.md`
- `docs/architecture/api.yaml`
- `docs/architecture/phase-12.md`
- `docs/lab.md`
- `docs/native.md`
- `docs/network.md`
- `docs/phase-reports/phase-12.md`
- `frontend/src/App.tsx`
- `frontend/src/lib/api.ts`
- `frontend/src/lib/visibility.ts`
- `frontend/src/pages/Agents.tsx`
- `frontend/src/pages/Findings.tsx`
- `frontend/src/pages/HostHealth.tsx`
- `frontend/src/pages/Identity.tsx`
- `frontend/src/pages/Network.tsx`
- `frontend/src/pages/NetworkAnalyst.tsx`
- `frontend/src/pages/NetworkParts.tsx`
- `frontend/src/pages/NetworkTabs.tsx`
- `frontend/src/pages/Overview.tsx`
- `frontend/src/pages/Planning.tsx`
- `frontend/src/pages/Review.tsx`
- `frontend/src/pages/Services.tsx`
- `frontend/src/pages/Settings.tsx`
- `frontend/src/pages/Topology.tsx`
- `frontend/src/pages/visibility.css`
- `frontend/tests/network.test.mjs`
- `ml/tests/test_rag.py`
- `python_agent/network.py`
- `python_agent/network_schema.py`
- `python_agent/schedule.py`
- `scripts/phase12_replay.py`
- `scripts/smoke_replay.py`
- `scripts/synthetic_inventory.py`
- `services/ai/app.py`
- `services/ai/investigation.py`
- `services/django/detection/scoring.py`
- `services/django/detection/worker.py`
- `services/django/network/analyst.py`
- `services/django/network/ingest.py`
- `services/django/network/management/commands/prune_network.py`
- `services/django/network/migrations/0003_service_inventory.py`
- `services/django/network/migrations/0004_change_planning.py`
- `services/django/network/migrations/0005_service_findings.py`
- `services/django/network/models.py`
- `services/django/network/planning.py`
- `services/django/network/reports.py`
- `services/django/network/test_planning.py`
- `services/django/network/test_reports.py`
- `services/django/network/test_topology.py`
- `services/django/network/tests.py`
- `services/django/network/topology.py`
- `services/django/network/urls.py`
- `services/django/network/views.py`
- `tests/test_network.py`
- `tests/test_schedule.py`
