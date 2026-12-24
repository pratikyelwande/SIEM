# Network operations checklist

Base `b209174738101750652ae0eed17ac932ddb407b2` (`feat/phase-12-network-visibility`). Verified the local branch and its origin tracking ref. Original checkout `~/Downloads/SIEM` on `ai-siem-v3-expanded` at `063846b` is clean. The old Phase 12 services had a moved working directory and were left untouched. The new worktree (`~/Downloads/SIEM-network-ops`, branch `feat/siem-network-ops-v1`) and private PostgreSQL cluster (`15445`, `ops_dev`, role `ops_app`) use neither old server. No existing identity, credential or database was changed.

See the [network operations operator runbook](../native.md#network-operations-operator-runbook) and [OpenAPI contract](../architecture/api.yaml).

## Slice status

| Slice | Commit(s) | Trace at the start | Initial evidence | Final status on Jarvis |
|---|---|---|---|---|
| 1 · Host | `aba9cea` | `python_agent.network` → `network.ingest` → `IdentitySnapshot` → `network.views` → `Identity`, `Overview`, `HostHealth`. No explicit SIEM host selector. | Fixture-only identity. Host binding missing. | **Live-verified** with the pre-existing Jarvis UUID in separate private state via `SIEM_HOST_AGENT_ID`. Active default link and disconnected Wi-Fi both matched `ip` and `nmcli` at 360 and 1360 px. Empty profile is unknown. Public egress disabled. |
| 2 · Assessment | `9aaddf0` | Offline XML → `network.reports` → `LabAsset`, `ServiceReport`, `ServiceFinding` → `Services`, `Findings`. `RouteObservation` and `CaptureSession` → `topology` → `Topology` and `Network`. | Fixture-only. Coverage, OS, version, role and timeline missing. | **Fixture-only**. Browser and Django tests verified selected asset approval, newly open vs confirmed closure vs omitted ports, report deduplication, route gaps, keyboard map navigation, synthetic packet simulator, analyst masking, scoped denial and evidence-only fallback. |
| 3 · Monitoring | `07f1943`, `39598c0` | `health` and `collector` → `agents.health`, `telemetry` → `HealthSample` and `Delivery` → `HostHealth`. `detection.queue` → `ScoreJob` → `incidents` → `Review`. | Implemented but unverified. Five-minute mode, sustained and deviation rules missing. | **Fixture-only** at 60 s and 300 s intervals. Endpoint queue reporting (`delivery.queued`, `delivery.previous`), persistent local buffering before connect, duplicate receipts, maintenance, gaps, cooldown, sub-threshold CPU spike and sustained memory verified. No real second endpoint or reviewed history yet. |
| 4 · Review | `70fa0ca`, `3dd0669` | `VendorReview`, `PackageStatus`, `Feed` and `Citation` → `Advisories`. `network.analyst` and `knowledge` → restricted evidence views. | Implemented but unverified. Unified timeline and contextual enrichment missing. | **Fixture-only**. Enriched evidence-only incident brief (`/incidents/{id}/evidence/`), per-record citation freshness, affected/fixed/missing-version/stale-provider decisions and suspicious log non-attribution tested offline. Browser opened service and resource incidents and verified evidence links at 360 and 1360 px. Live public metadata fetch remains unverified. |
| 5 · Local controls | `cec59d8`, `bcd1339` | `python_agent.lab` and `schedule` → `network.changes` and `planning` → `MaintenanceWindow`, `Schedule`, `Occurrence` → `Planning` and `Lab`. | Fixture-only. Requested values and VPN status missing. | **Fixture-only**. Browser verified planned MAC change form, explicit OpenVPN read-only prerequisites, local fixture approval, immediate dry run, scheduled VM simulation, verified rollback, cancellation and restart without duplicate execution. No VPN profile, public lookup or physical change approved. |
| 6 · Learning | `02027ed` | `advisories.training` → `learning.data` and `worker` → `TrainingRun`, `ModelVersion` → `Models`. | Implemented but unverified. New outcome labels and evaluation comparisons need review. | **Synthetic only**. `time-host-frozen-v2` reserves whole machines plus time blocks and compares candidates against rule alerts. Expected/insufficient review outcomes stay out of training. Candidate rejection, pinned scoring, rollback and reviewed normal baseline approval/withdrawal tested. No real training or promotion performed. |

Live-verified means compared with a local reading on Jarvis. Fixture-only includes synthetic browser, worker and API checks. An empty feature or missing adapter is never recorded as a live pass.

## Schema migrations

Eight additive migrations applied on top of the 30 Phase 12 baseline migrations (38 total):

- `advisories.0002_citation_freshness`
- `advisories.0003_citation_affected`
- `agents.0003_monitoring`
- `agents.0004_baseline_review`
- `detection.0002_monitoring`
- `incidents.0002_reviewed_outcomes`
- `network.0006_assessment_context`
- `network.0007_requested_profile`

## Plan-alignment additions (post-`626b86c`)

Closed every code-level deviation from the original specification without touching live interfaces, external APIs, or `~/Downloads/SIEM`:

1. **Host & VPN panel**: `VPN connection` is now directly visible on `/host` and agent identity panels (not collapsed), displays paired `vpn_transition` before/after public egress (server-masked for analysts, never inferred or promised across split tunnels), and separates MAC and LAN IP values in the simulator preview.
2. **CPE parsing & route mini-map**: `network.reports` validates and stores Nmap `<cpe>` tags (2.2/2.3, masked for analysts). `Topology` renders a source → gateway → hop → destination mini-map without inventing edges across unanswered hops alongside the keyboard-accessible list view. `NetworkTabs` adds `Route Hops & Packet Flow` companions beside `Assessment`.
3. **Offline health buffer, backoff & SQLi patterns**: `python_agent.health` keeps a bounded FIFO `health_pending` table (`HEALTH_CAPACITY = 200`, migrating any legacy `health.pending` row) with capped exponential backoff and jitter. `python_agent.collector` matches redacted SQL-injection-like patterns (`UNION SELECT`, boolean tautologies, DDL/DML stacks, time-delay functions, `information_schema.`) without storing payloads, and `detection.operations` links corroborating event IDs.
4. **Unified findings & NVD/OSV range matching**: added `GET /api/v1/findings/` and `/findings` merging `RuleEvidence` and unlinked `ServiceFinding` rows with deduplicated counts, separating `unexpected_exposure` from `vulnerability_match`. `advisories.feeds` caches NVD CPE affected ranges and OSV package ranges; `advisories.enrichment` prefers vendor/distro `VendorReview` backports and falls back only to cached ranges (never port number alone). `refresh_citation` adds opt-in `--cpe` and `--package`/`--pkg-version`/`--ecosystem`; `retry_due()` stays strictly offline unless `SIEM_ALLOW_PUBLIC_ENRICHMENT=yes`.
5. **Grouped incident timelines, local RAG & evaluation cost metrics**: `incidents.correlation` groups `ops-v1` alerts on the same agent and 30-min UTC bucket onto one incident timeline (legacy detectors unchanged). `incidents.brief` serves any grouped alert via `?alert=`, retrieves vetted local sections from `knowledge/ops_runbooks.json`, and attaches cached advisory citation metadata marked `untrusted=True` without echoing raw third-party prose. `ml/continuous.py` and `review_baseline.py` report detection delay, evaluation CPU ms, and peak RSS (kept outside the deterministic hashed `version` digest in `review_baseline.py`).

## Verification results

Latest verification results after the plan-alignment additions:

| Check | Source / command | Outcome |
|---|---|---|
| Agent tests | `python -m unittest discover -s tests` | **35 passed** (1.723 s) |
| Django tests + smoke | `cd services/django && PGUSER="$(id -un)" python manage.py test --noinput` | **95 passed** (27.439 s); system check clean; smoke commands passed |
| Frontend tests, types, lint, build | `cd frontend && npm test && npm run typecheck && npm run lint && npm run build` | **19 passed**, `tsc -b` clean, ESLint **0 errors / 8 baseline warnings**, Vite production build passed (14.54 s) |
| ML & RAG tests | `pytest -q ml/tests/test_rag.py ml/tests/test_continuous.py` | **16 passed**, 2 Starlette deprecation warnings (40.65 s) |
| Python lint & format | `ruff check` & `ruff format --check` (`services/django python_agent scripts tests ml services/ai`) | All checks passed |
| Migrations & diff hygiene | `makemigrations --check --dry-run`, `migrate --check` | No changes detected; 38 migrations applied |
| OpenAPI contract | `docs/architecture/api.yaml` (`yaml.safe_load` + `$ref` check via `ai-env`) | Valid YAML; **56 paths, 70 schemas, 221 `$ref`s resolved** |
| Jarvis live host check | `.local/verify` (`scripts/verify_ops_host.py`) | Wi-Fi interface **PASS** against `ip` and `nmcli` at 360 and 1360 px; egress disabled |
| Browser E2E (search off, full flags) | `SIEM_OPS_INCIDENTS=yes SIEM_OPS_SIMULATION=yes SIEM_OPS_IMMEDIATE=yes python scripts/ops_browser.py` | **6/6 PASS** (comparison, route/packet/finding/review, incidents & `/findings` & monitoring, scheduled VM sim/rollback/restart, immediate dry run/rollback/cancellation, VPN panel & planning) |
| Earlier indexed-flow browser check | `.local/logs/flows-browser` (prior to plan-alignment commit, with search on) | **7/7 PASS** (includes indexed flow history and empty capture) |
| Backup & restore | `SIEM_DISPOSABLE_TEST=yes bash scripts/check_ops_restore.sh` (`.local/ops-backup.WhLOsZJJ/dev.dump` → `ops_restore_20261223050204_358859`) | **Matched 57 public tables** byte-for-byte between `ops_dev` and restored DB |

## Jarvis performance measurements (search off vs on)

Measured on Jarvis with the bounded `monitor_ops` worker and fixture replays (`.local/logs/no-search` and `.local/logs/search-test`). OpenSearch ran only for the search-on measurement on loopback `127.0.0.1:19214` with `-Xms256m -Xmx256m -XX:ActiveProcessorCount=1`, then stopped.

| Mode | Interval | Readings | Alerts | Final receipt → alert ms (`cpu_spike` / `memory_sustained`) | Worker CPU / elapsed | Max RSS |
|---|---:|---:|---:|---|---|---|
| Search off | 60 s | 14 | 2 | 109.05 / 146.96 | 0.248 s / 1.638 s | 59.3 MiB |
| Search off | 300 s | 10 | 2 | 35.82 / 28.46 | 0.172 s / 0.232 s | 59.2 MiB |
| Search on | 60 s | 14 | 2 | 35.97 / 30.96 | 0.226 s / 0.317 s | 59.4 MiB |
| Search on | 300 s | 10 | 2 | 42.59 / 36.03 | 0.204 s / 0.286 s | 59.1 MiB |

With search on: `siem-events-ops` green (5 docs), `siem-flows-ops` green (7 docs), indexed 5 with 0 delivery errors; `siemops-search` `MemoryCurrent=545017856` (~519.8 MiB) and `CPUUsageNSec=49763066000` (~49.8 s cumulative CPU during bootstrap, indexing, and replay). Note that these are disposable fixture measurements, not production load benchmarks.

## Pending / unverified without further approval or hardware

- **Real second endpoint**: no physical Linux server or separate Linux VM enrolled yet; multi-host monitoring and `time-host-frozen-v2` training remain fixture/synthetic only.
- **Public egress lookups**: remain disabled on Jarvis pending explicit approval.
- **Live OpenVPN profile & desktop controls**: no approved OpenVPN profile is configured, and the browser has no desktop integration button handler (`Open native VPN controls` remains intentionally disabled with explanation).
- **Live advisory fetches (NVD/OSV/KEV)**: enrichment and staleness decisions were tested against sanitized offline responses; `--allow-public-refresh` remains opt-in and unrun against live providers.
- **Real authorized Nmap XML, route, and flow adapters**: assessment reports, route gaps, and packet timelines used synthetic fixtures; no browser-triggered scan or capture exists.
- **Live local model generation & ML promotion**: incident review used deterministic `evidence_only` mode on Jarvis; no local LLM generation server was started, and no model was trained on reviewed production history or promoted.
- **Physical change actor & router state**: recorded as unknown unless independently established; live MAC/IP changes stay strictly outside SIEM.
- **Legacy stack & Trash**: old Phase 12 worktree processes in Trash and `~/Downloads/SIEM` remain untouched; no branch merge, push, or live data migration was performed.

## Follow-up on the operator workflow

Reviewed the running worktree at `df49d16`, including Assessment Lab, the theme toggle, the MAC/IP planning helpers and the two uncommitted edits. Preserved those edits outside the commits. The original expanded checkout remains at `063846b`.

- `aed4dac` adds scoped evidence to MAC windows. The before and latest values come from the same enrolled interface. Only a matching recorded transition counts. A missing reading stays unknown. The interactive one-cycle simulator requires a local terminal, the correct enrollment, a fixed profile and explicit confirmation. Existing file policies remain binding. No migration is needed.
- `1dfd40a` moves host actions above secondary readings, separates maintenance from simulation, and reduces the sidebar and network view list. The assessment page keeps direct links to routes, flows and the map. The general Network page uses a view menu. The lab shows the enrollment directory argument and explains expired requests.
- On the development database one Jarvis MAC window had ended with no linked transition. Two immediate simulator requests were past their deadlines. Neither result proves a physical change. They were left untouched. New plan, cancellation and simulation receipts used only the enrolled fixture VM.
- Jarvis browser checks matched current readings on the default interface and disconnected Wi-Fi at 360 and 1360 pixels. Both public lookups stayed disabled. Fixture checks covered invalid MAC input, persisted planning and theme state, one scheduled occurrence, restart, immediate restoration, cancellation, indexed and empty captures, the route gap and cited incident review. The quick interactive confirmation used a mocked terminal in unit tests. The fixture browser replay used the existing private file approval.
- The first typecheck found an unguarded optional selection. Passing the selected interface to the link builder fixed it. The initial browser replay expected fallback mode while the active private inference service returned a cited assessment. The replay now verifies both distinct authorized reports and checks the rendered mode against the API response. No other services were stopped to force fallback.

### Reproduce on this development worktree

The browser exercise writes only to disposable fixture records and requires the pre-enrolled fixture and its private test login. Use the local [operator instructions](../native.md#plan-and-verify-a-mac-change) for real read-only observations.

```sh
cd ~/Downloads/SIEM-network-ops
.local/ops start pg web ui worker
.local/ops status
source .local/env
python -m unittest discover -s tests
(cd services/django && PGUSER=ops_test python manage.py test --noinput)
.local/manage check
.local/manage makemigrations --check --dry-run
.local/manage migrate --check
ruff check services/django python_agent scripts tests ml services/ai
ruff format --check services/django python_agent scripts tests ml services/ai
(cd frontend && npm test && npm run typecheck && npm run lint && npm run build)
.local/verify
.local/ops start search
SIEM_OPS_PLAN=yes SIEM_OPS_INCIDENTS=yes SIEM_OPS_FLOWS=yes SIEM_OPS_SIMULATION=yes SIEM_OPS_IMMEDIATE=yes SIEM_FIXTURE_STATE=.local/vm .local/browser
```

Results on Jarvis were 36 agent tests, 96 Django tests, 21 frontend tests and eight browser checks passed. TypeScript, production build, migration checks, Ruff and OpenAPI parsing with internal references passed. ESLint reported zero errors and eight pre-existing warnings in legacy components. Search and private inference were already running at the start of the follow-up. The host page reads stored observations. No persistent real endpoint collector, profile change, egress request or privileged helper was started.

A separate export with `git archive 1dfd40a frontend` reused the installed dependencies and passed all four frontend commands without the two uncommitted UI edits. Vite flagged old Browserslist data. The light theme also fit the Host, Assessment Lab and Change planning views at 360 and 1360 pixels.

## Port review and one-time simulation

- `bea85d2` adds **Port review** to [Assessment Lab](../native.md#review-ports-by-ip). The address lookup uses a CSRF-protected POST body, active workspace approval and administrator role. It selects the latest imported observation by report time, including when an older report arrived later. Analysts retain masked history. The review filters stored results. It never runs Nmap or contacts an asset.
- `74c9b9b` adds [Simulate MAC now](../lab.md#request-a-simulation) to the host and agent cards. It shares the existing test history and requests one in-memory cycle with local approval. A pending request remains visible after the dialog reopens. Physical interfaces and enrolled identity remain unchanged.
- Live checks on Jarvis verified the host's read-only identity and the loopback pages. The offline report comparison, dialog, approval, rollback and cancellation used the disposable VM fixture. The browser exercise explicitly disabled scheduled execution and checked that the dialog sent exactly one POST to the agent's test endpoint. It used the fixture's temporary local file policy. Interactive confirmation remains covered by agent tests. Light and dark views fit 360 and 1360 px.
- The commands under [Reproduce on this development worktree](#reproduce-on-this-development-worktree) passed with the browser command replaced by the one below. Restart the isolated Django service after backend edits because its launcher uses `--noreload`.

```sh
cd ~/Downloads/SIEM-network-ops
.local/ops stop web
.local/ops start web
SIEM_OPS_IMMEDIATE=yes SIEM_OPS_SIMULATION=no SIEM_FIXTURE_STATE=.local/vm .local/browser
```

Results were 99 Django, 36 agent and 22 frontend tests passed, plus five browser checks. Ruff, migrations, typecheck and production build passed. The isolated frontend export at `74c9b9b` passed test, typecheck, lint and build without the local CSS and planner edits. Eight existing lint warnings and old Browserslist data remain. The project environment lacked PyYAML, so the system Python verified all 57 OpenAPI paths and local references. No schema migration was required.

## Assessment Lab report browser

`fef4f5c` updates [Port review](../native.md#review-ports-by-ip) in the React client. The target and profile toolbar, Hosts and Services list, port table, normalized output, workspace topology, host details and report history reuse existing authorized APIs. No scan, network configuration, extra service or database change was introduced. The first active host on the current page opens automatically for an administrator. Service filtering applies to the displayed page. The output tab uses stored observations because the importer discards raw XML.

The following commands passed on the isolated development worktree with the existing fixture and installed dependencies.

```sh
cd ~/Downloads/SIEM-network-ops
source .local/env
.local/manage check
.local/manage makemigrations --check --dry-run
.local/manage migrate --check
ruff check scripts/ops_browser.py
ruff format --check scripts/ops_browser.py
(cd frontend && npm test && npm run typecheck && npm run lint && npm run build)
.local/browser
```

All 22 frontend tests and five browser checks passed. ESLint reported eight existing warnings and no errors. Vite warned about stale Browserslist data. An early browser pass timed out on the profile label. The selector now has an explicit accessible name and the test uses its combobox role. The first layout check reached the desktop sign-out control at mobile width, where it is hidden. The repeat opened mobile navigation first. Screens at 360, 520, 720, 865, 1090 and 1360 px fit in both themes after removing duplicate mobile controls. A separate check covered keyboard tab navigation, all five results views at 360 px and mobile switching between import and review. Browser evidence was from the isolated VM fixture only.

## Native dashboard and cleanup verification · 24 December 2026

The frontend and Django source trees on `main` at `e2b3c83` matched the expanded checkout at `f3ccf89`. Commit `6074807` removes the old launchers, Docker stack, Go agent, Spring backend and unused frontend files. The active Python agent, API, ML code and native OpenSearch templates are unchanged. The TypeScript import graph and a production Vite build both excluded the removed UI modules.

For a new installation use the [current quick start](../../README.md#quick-start). Earlier entries describe the worktrees and ports used at the time. The default dashboard is now [127.0.0.1:5187](http://127.0.0.1:5187/) and its API target is `127.0.0.1:18014`. A new clone does not contain the operator's private launcher, data or account.

Checks ran on Linux Mint with Python 3.12, PostgreSQL 16, Node 24 and npm 11. PostgreSQL used an isolated temporary Unix socket and an empty test database.

| Check | Result |
| --- | --- |
| `python services/django/manage.py check` and `python services/django/manage.py makemigrations --check --dry-run` | Passed with no schema drift |
| `python services/django/manage.py migrate --noinput` and `python services/django/manage.py migrate --check` | 38 migrations applied to the empty database, none pending |
| `python -m unittest discover -s tests` and `(cd services/django && python manage.py test --noinput)` | 36 agent tests and 99 Django tests passed |
| `ruff check scripts` | Passed |
| Clean clone in `frontend/` with `npm ci --ignore-scripts --no-audit --no-fund --offline` | Installed 315 packages from the local npm cache |
| `npm test && npm run typecheck && npm run lint && npm run build` | 23 tests passed, typecheck and lint passed, both route bundles built. Browserslist reported stale browser data. |
| Isolated Brave session using Playwright with Vite on 5197 and Django on 18024 | Verified proxy forwarding, occupied-port refusal, signup, workspace grant, sign-in redirect, Host & Network with no enrolled host and Assessment Lab with an empty workspace. Both pages rendered at desktop and mobile widths. |

This check used a disposable account and no collector, search cluster or model service. It did not exercise live network changes or the optional inference pipeline.
