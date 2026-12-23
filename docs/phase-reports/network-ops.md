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

Seven additive migrations applied on top of the 30 Phase 12 baseline migrations (37 total):

- `advisories.0002_citation_freshness`
- `agents.0003_monitoring`
- `agents.0004_baseline_review`
- `detection.0002_monitoring`
- `incidents.0002_reviewed_outcomes`
- `network.0006_assessment_context`
- `network.0007_requested_profile`

## Verification results

Recorded logs live under `.local/logs/` (untracked). Results from the final code (`bcd1339` plus contract/doc updates):

| Check | Source / command | Outcome |
|---|---|---|
| Agent tests | `.local/logs/queue-agent` (`python -m unittest discover -s tests`) | **33 passed** (0.625 s) |
| Django tests + smoke | `.local/logs/queue-web` (`manage.py test`) | **90 passed** (22.373 s); system check clean; smoke commands passed |
| Frontend tests, types, lint, build | `.local/logs/queue-ui` (`npm test && npm run typecheck && npm run lint && npm run build`) | **19 passed**, `tsc -b` clean, ESLint **0 errors / 8 baseline warnings**, Vite production build passed (7.52 s) |
| ML & RAG tests | `.local/logs/ml` | **16 passed**, 2 Starlette deprecation warnings (15.29 s) |
| Python lint & format | `ruff check` & `ruff format --check` (`services/django python_agent scripts tests ml services/ai`) | All checks passed; 164 files already formatted |
| Migrations & diff hygiene | `makemigrations --check --dry-run`, `migrate --check`, `git diff --check b209174` | No changes detected; 37 migrations applied; no whitespace issues |
| OpenAPI contract | `docs/architecture/api.yaml` (`yaml.safe_load` + `$ref` check via `ai-env`) | Valid YAML; **55 paths, 70 schemas, 216 `$ref`s resolved** |
| Jarvis live host checks | `.local/logs/primary`, `.local/logs/wifi` (`scripts/verify_ops_host.py`) | Both active default link and disconnected Wi-Fi **PASS** against `ip` and `nmcli` at 360 and 1360 px; egress disabled |
| Browser E2E (with flows & simulators) | `.local/logs/flows-browser` (`scripts/ops_browser.py`) | **7/7 PASS** (fixture comparison, indexed flows & empty capture, packet sim/route map/review, incidents & monitoring, scheduled VM sim/rollback/restart, immediate dry run/rollback/cancellation, VPN prerequisites & planning) |
| Browser E2E (after queue reporting, search off) | `.local/logs/queue-browser` (`scripts/ops_browser.py`) | **4/4 PASS** (comparison, route/packet/finding/review, incidents & monitoring, VPN/planning/pinned simulator preview) |
| Backup & restore | `scripts/check_ops_restore.sh` (`.local/ops-backup.WFY6tJAp/dev.dump` → `ops_restore_20261223041856_343326`) | Verified **57 public tables** match between `ops_dev` and restored DB |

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
