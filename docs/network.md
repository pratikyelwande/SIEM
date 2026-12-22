# Phase 8 network visibility

The Network page shows what an authenticated agent observed. The permanent agent UUID survives IP and MAC changes. Each interface history is keyed by agent, source and Linux interface name. A rename creates another history. Replacement hardware under the same name can continue a history, so review hardware provenance before choosing a new baseline.

## Replay in an isolated workspace

Use the [native setup](native.md) on `ai-siem-v3-expanded`. Start PostgreSQL and OpenSearch, configure Django and enroll a fresh agent in a test workspace. Use the same environment for Django and its workers. Give the bootstrap operator create and mapping privileges on the separate flow index, the index worker write access, and the application backend search access. Do not grant browsers direct index access.

Run from the repository root against disposable storage. With the workers stopped, process the two fixture reports once.

```sh
export OPENSEARCH_FLOW_INDEX=siem-flows-v1
python services/django/manage.py migrate --noinput
python services/django/manage.py bootstrap_events
python services/django/manage.py bootstrap_flows
python -m python_agent.network --fixture tests/fixtures/network-first.json
python -m python_agent.network --fixture tests/fixtures/network-change.json
python services/django/manage.py index_events
python services/django/manage.py score_events
```

Restart Django with the same settings and open **Network**. Use `--state DIRECTORY` on every agent invocation if enrollment used a custom private directory. The supplied reports are generated examples. They include documentation IP ranges and never cause lookups, captures or probes. Repeating an unchanged fixture returns its existing receipt.

- Choose **lab0 · Fixture** for the test agent. The original and current MAC, IPv4 address and public IPv4 differ. The IPv6 lookup failed. The earlier complete capture has zero observed traffic. The later capture contains five flow summaries and two dropped packets. Filtering for TCP leaves three rows. Hop 2 has no reply.
- Open **Alerts → View evidence → View identity change** to inspect the two event IDs and before/after values. An authorized admin can select the latest snapshot as the active baseline. Confirming this records the actor, time and previous selection. The original snapshot stays intact. No interface configuration changes.
- Analysts see address families, link state, timestamps, counts and RTT. MACs, gateway and endpoint addresses, route destinations and hop addresses are masked on the server. Ports and baseline actor IDs are withheld. Workspace membership is required even for masked reads.
- The fixture-only browser check uses `SIEM_DISPOSABLE_TEST=yes SIEM_NETWORK_TEST=yes python scripts/smoke_replay.py` with Vite on loopback port 5173, Django on the configured `SIEM_DJANGO_PORT`, Playwright and Chromium. It creates a new test user and workspace, changes that user's membership to analyst and signs out. Keep polling workers stopped during the test.

## Read-only Linux inventory

On an authorized endpoint, `python -m python_agent.network --interface NAME` reads just that interface with bounded calls to `/usr/sbin/ip` from iproute2. This one-shot command needs no root privileges. It records link state, sorted address/prefix pairs, gateway addresses for default routes and the observed MAC. Only Linux `permaddr` supplies the separate hardware MAC. Missing values stay unknown. Direct or policy-based routes can lack a gateway in this view. Complex routing tables and hardware replacement require local review.

Without `--public-egress` no public lookup takes place. Supplying that flag expressly authorizes the local agent to contact the third-party HTTPS services `api.ipify.org` and `api6.ipify.org` with the selected interface using `/usr/bin/curl`. The provider can observe network origin and request timing. Only use this option when external disclosure is approved. There is a three-second curl timeout, a four-second process bound, a 64-byte response limit, no redirect following and a five-minute cache per interface and IP family for both success and failure. The UI separates the first success, current result and last successful observation. NAT and shared egress can change these observations independently of local addresses. A failed or disabled lookup never clears the last known address.

## Local lab adapter contract

Use only on an owned, isolated lab interface. The site operator supplies the read-only measurement adapter and approves one local interface and at most one fixed private destination. The SIEM has no remote capture or probe action. An offline fixture needs no adapter.

The agent state directory must be user-owned and mode 0700. Store the operator's policy at `network-policy.json` inside that directory as an owner-only regular file, mode 0600. This example only describes the synthetic lab used in tests.

```json
{"interface":"lab0","allow_flows":true,"route_destination":"10.20.2.9"}
```

Use `false` to disable flow import and `null` to disable route observations. Never add credentials, shell commands, packet bodies or other fields. The agent shares a one-minute cooldown for lab measurements. A failed route request also consumes its slot.

### Passive flow summaries

With `--interface NAME --lab-export FILE`, the agent imports a private regular JSON file up to 128 KiB, owned by the current user. Its exact keys are `interface`, `capture`, `route`. At least one of the last two must contain a measurement. See the [OpenAPI schemas](architecture/api.yaml) and the `capture` and `route` objects in the two fixture files. Old fixture timestamps cannot be submitted as fresh exports.

Require a site producer with explicit approval, local-only traffic, no promiscuous mode, no packet payload storage, bounded resources and a verified drop counter. The agent reads metadata only. It cannot verify how a third-party file was produced. Export within 60 seconds of completion. A capture spans at most 60 seconds and 64 chronological summaries. Mark truncation or packet loss as incomplete. Never silently trim a report to fit.

Each row contains first UTC timestamp, direction relative to the interface, protocol, source and destination addresses, ports for TCP/UDP, first packet length in bytes, packet count, total bytes and duration in milliseconds. The local side must match an address on the interface. The chart orders summaries by start time and shows total bytes per flow. It does not estimate throughput or missing traffic. An empty incomplete capture and an unavailable index both differ from a complete capture with zero traffic.

### On-demand route observation

With `--interface NAME --lab-route`, the endpoint requests one measurement through the operator's owner-only Unix stream socket `lab-route.sock` in the private state directory. The destination is read only from the policy and must be an exact RFC 1918 or IPv6 ULA literal. There is no browser-supplied destination, command, proxy or privileged helper. The site adapter must independently enforce the approved destination, interface, permissions and timing limits.

The request is one newline-terminated JSON object containing `interface`, `destination`, `max_hops` (8) and `timeout_ms` (1000 per hop). The adapter returns one fresh `RouteReport` and closes the stream. The agent limits the reply to 8 KiB and the exchange to ten seconds. A missing or timed-out adapter yields `unavailable`. A malformed or mismatched reply is rejected. A fresh approved file export may also carry a route run. Each run keeps its own timestamp and ID. Include each hop number in order. For a missing response both address and RTT must be null. Only a final matching destination supports `reached`. Measurements describe one run and cannot establish the route taken by another packet.

## Evidence, limits and recovery

See [API paths and schemas](architecture/api.yaml). Ingestion accepts only an active, matching agent bearer credential, up to 12 reports per minute per agent within the normal request throttle. Body size is limited to 256 KiB. Inventory, history and flow detail use 25 rows per page. Admin baseline selection uses browser CSRF, a request UUID and the reviewed snapshot UUID. Refresh if another observation arrived first. Selection, denial and conflicts are audited. Capture and route outcomes link to workspace audit entries.

PostgreSQL retains append-only snapshots, selections, changes, capture sessions, ordered route hops, flow receipts and delivery state. A change in MAC, hardware MAC, local addresses, gateways, link state or known egress creates an immediate fact. Missing observations or failed lookups can mark evidence incomplete. Otherwise changes are unexplained. There are no managed configuration jobs in this phase. Cause, actor, job and restoration fields stay unknown when unsupported. A new baseline never suppresses or relabels past changes.

The event index contains only IDs, field names, status and generic network messages. The separate strict flow index receives one bounded document per capture. The application checks the workspace, agent and capture against authorized PostgreSQL receipts before returning data. The scoring worker waits for indexed evidence. Rule `network-rule-v1` counts changed fields with threshold one. It groups changes by agent and source within 30-minute UTC windows. This rule does not assign intent. The BGL Transformer and AI Analyst have no validated network model or runbook, so these alerts link directly to scoped evidence.

- If delivery fails, the agent retains one report in its private SQLite state. Resolve connectivity or enrollment, then use `python -m python_agent.network --flush`. The matching acknowledgement clears it. Future observations cannot overwrite a pending report. A conflict or stale timestamp requires reviewing the retained report and clock with the operator. Preserve the state directory and original identity.
- If indexing fails, review the worker and both index mappings. A delivery retries up to five times with stable document IDs. After repair use `python services/django/manage.py index_events --retry-failed` and then `python services/django/manage.py score_events --retry-failed`. For a lost index, stop workers, bootstrap an empty compatible replacement and use `index_events --replay-indexed` during maintenance. The command requeues all retained indexed events in the configured database. Investigate a missing or mismatched search result before assuming zero traffic.
- These are disposable development stores. The endpoint spool is bounded, and accepted history and index copies persist until the operator retires the test stores. No automatic purge runs. Set approved retention, encryption, disk quotas and backup handling for **both** stores before collecting operational data. Retiring only an index does not remove its PostgreSQL receipts.

## IPv4 profile and lab history

For Linux inventory the agent also reads the active NetworkManager profile UUID and its IPv4 method through two bounded, read-only local queries when nmcli is available. Only the method category reaches the server. The Network page shows manual as Static and auto as Automatic (DHCP). These report the configured profile. They do not prove a lease was granted. Disabled, unsupported or missing data and old observations remain distinguishable where possible. Missing information displays as Unknown. The agent never infers assignment from an address lifetime.

The **Lab tests** link opens the [isolated workflow](lab.md) for the enrolled agent. Selecting a network interface in this view never makes it a configuration target. Lab readings stay separate from network observations and identity alerts.

## Phase 12A · Verify identity on Jarvis

Use the [native Linux setup](native.md) with an empty development database and a separate private agent state directory. Enroll the laptop once, keeping that directory for subsequent measurements. In a local terminal choose the actual Wi-Fi interface from the operating system. Set `STATE` to the enrollment directory and `IFACE` to that interface. Run unprivileged.

```sh
ip -j address show dev "$IFACE"
ip -j -4 route show default dev "$IFACE"
ip -j -6 route show default dev "$IFACE"
nmcli -g GENERAL.CON-UUID device show "$IFACE"
python -m python_agent.network --state "$STATE" --interface "$IFACE"
```

With the returned profile UUID in `PROFILE`, compare `nmcli -g ipv4.method,ipv6.method connection show uuid "$PROFILE"`. No profile means unknown. IPv6 auto alone cannot establish DHCP. Linux address scope describes routing scope. Private address groups use RFC 1918 and IPv6 ULA only. Legacy missing scopes remain unknown. A missing permaddr stays unknown even when a current MAC exists.

Under Agents open Agent details and select the Linux interface. Compare the time, MAC fields, profile methods, link, address prefixes, scopes and gateways locally. Open Identity history and the Overview summary. Do not copy any real values into the repository. Leave both connectivity and public egress flags off. A successful egress reading becomes stale after five minutes. Failed and disabled checks retain any dated last success. The first snapshot initializes the baseline. Selecting a new one leaves the original and previous observations intact. A fixture cannot validate this live workflow.

## Phase 12B · Operator reports

Open Network → Asset approvals as a workspace administrator. Record one exact owned IP and optionally its independently verified enrolled agent UUID. Mark synthetic assets at approval. Retire an approval before reassigning an IP. A new approval starts a separate history.

Open Services and supply an existing local Nmap XML file. Only DTD-free reports are supported. Some native exports contain a DOCTYPE even without an external reference and will be rejected. The importer never strips security declarations or runs tools. Keep original CLI output outside SIEM. The file must include a run start time, a single IP per host, and explicit states for reported ports. Files may contain up to 64 hosts, 2,048 ports and 256 KiB. Script results are unsupported. Unapproved hosts invalidate the whole upload.

The report page links normalized evidence by report time. An administrator sees attribution and targets. Analysts receive normalized known service names or “other” and protocols without port numbers. The first report establishes observations. Only an explicit closed → open transition is newly open. Open → closed confirms closure. Omission, filtering and aggregate port counts cannot establish closure. Review the report dates and selected comparison before drawing conclusions.

## Phase 12C · Runs and map

Select the workspace in Route hops, Flow history or Network map. Select a dated run to inspect measurements and follow Source snapshot to its original event. Historical run selection never executes an adapter. The flow page requires the verified event and flow indexes. Missing runs, search downtime, dropped data and complete empty captures have separate states.

The map uses PostgreSQL evidence even when search is offline. It samples the 12 most recent enrollments, 12 active approvals, 12 latest interfaces with up to four gateways each, four route runs and four captures with up to six summaries each. Limits are flagged. Up to eight changes appear per asset with counts and a link to all observations. Agent associations require explicit approval. Replies represent evidence from a run, never inferred links across a gap. Addresses are display values only. List view and source links support keyboard use. There is no raw graph export.

## Phase 12E · Findings and retention

Run `python services/django/manage.py score_events` for newly ingested identity receipts. Existing pre-upgrade network jobs preserve the original indexing requirement. New `network-rule-v2` jobs compare the immutable PostgreSQL pair and count fields outside matched window scope. A planned MAC never explains an address change. The recorded before and after evidence remains available even with no alert. An observed change can be incomplete. Partial readings warrant review.

The import transaction creates `service-open-v1` findings on explicit transitions. An asset lock and a unique report, protocol and port key protect retries. A late report checks both adjacent comparisons. Already issued findings retain their original pair. No earlier accepted receipts are automatically rescored. Service alerts have their own count and links on Overview and Alerts. They do not create an enrolled agent, scored model job or incident. From Network map choose Open service alerts → Inspect evidence → Compare reports. Return to the alert to open [AI Analyst](analyst.md#phase-12e--network-review).

New records persist until an explicit operator action. Preview an approved workspace cutoff with `python services/django/manage.py prune_network --workspace-id "$WORKSPACE_ID" --days "$DAYS"`. Review the proposed counts and ensure a backup exists. Only an explicit `--apply` removes up to 100 records per category in a transaction and audits the totals. Eligible records are an old unreferenced report prefix excluding the newest two reports per asset, expired unmatched windows and cancelled never-approved schedules. Cutoffs use import time for reports. Findings, linked evidence, agent history, baselines, approvals, executed runs, unverified runs and audit history are protected. The command never deletes indexed receipts. Retire disposable storage separately and keep index and database backups consistent.
