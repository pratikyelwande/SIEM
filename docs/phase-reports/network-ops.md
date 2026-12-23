# Network operations checklist

Base b209174738101750652ae0eed17ac932ddb407b2. Verified the local branch and its origin tracking ref. Original checkout at 063846b was clean. The old Phase 12 services had a moved working directory. The new worktree and private database use neither old server. No existing identity, credential or database was changed.

| Slice | Trace at the start | Initial evidence | Acceptance on Jarvis |
|---|---|---|---|
| 1 · Host | python_agent.network → network.ingest → IdentitySnapshot → network.views → Identity, Overview, HostHealth. No explicit SIEM host selector. | Fixture-only identity. Host binding missing. | Live-verified with the pre-existing Jarvis UUID in separate private state. Active default link and disconnected Wi-Fi both matched ip and nmcli at 360 and 1360 px. Empty profile is unknown. Egress disabled. 17 backend and 19 frontend tests passed. |
| 2 · Assessment | Offline XML → network.reports → LabAsset, ServiceReport, ServiceFinding → Services, Findings. RouteObservation and CaptureSession → topology → Topology and Network. | Fixture-only. Coverage, OS, version, role and timeline missing. | Fixture-only. Eight Django tests and browser comparison passed. Verified selected asset, partial states, report deduplication, route gaps, keyboard navigation, analyst masking, scoped denial and evidence-only fallback. |
| 3 · Monitoring | health and collector → agents.health, telemetry → HealthSample and Delivery → HostHealth. detection.queue → ScoreJob → incidents → Review. | Implemented but unverified. Five-minute mode, sustained and deviation rules missing. | Fixture-only at both intervals. 31 agent and 19 Django monitoring and incident tests passed. Duplicate receipts, maintenance, gaps, cooldown, sub-threshold spike and sustained memory covered. No real second endpoint or reviewed history. |
| 4 · Review | VendorReview, PackageStatus, Feed and Citation → Advisories. network.analyst and knowledge → restricted evidence views. | Implemented but unverified. Unified timeline and contextual enrichment missing. | Pending |
| 5 · Local controls | python_agent.lab and schedule → network.changes and planning → MaintenanceWindow, Schedule, Occurrence → Planning and Lab. | Fixture-only. Requested values and VPN status missing. | Pending |
| 6 · Learning | advisories.training → learning.data and worker → TrainingRun, ModelVersion → Models. | Implemented but unverified. New outcome labels and evaluation comparisons need review. | Pending |

Live-verified means compared with a local reading on Jarvis. Fixture-only includes synthetic browser, worker and API checks. An empty feature or missing adapter is never recorded as a live pass.
