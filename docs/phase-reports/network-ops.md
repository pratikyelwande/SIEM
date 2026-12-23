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
