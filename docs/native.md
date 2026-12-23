# Native Linux developer runbook

Start with the [v3 quick start on main](../README.md#quick-start). The old Express launchers, Java, MongoDB, Go and Docker directories are historical. Do not run them. This is a local development configuration. Bind only to loopback and use synthetic inputs until you have approved storage, retention and access controls.

## Accounts and registry

Use CPython 3.12, Node 24 with npm 11 and PostgreSQL 16 or another Django 5.2 supported release. Install PostgreSQL client and server through your distribution's package manager if absent. Have a local database administrator create a dedicated login and empty database, e.g. run the following as the database administrator. Never target an existing production database.

```sh
createuser --pwprompt siem
createdb --owner=siem siem
```

From the repository root in Bash, keep your secret key stable across restarts in a private environment file or a secret manager. Use a mode 0600 libpq password file or an authenticated local socket for PostgreSQL.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r services/django/requirements.txt
export PGHOST=127.0.0.1 PGPORT=5432 PGUSER=siem PGDATABASE=siem
export SIEM_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
python services/django/manage.py check
python services/django/manage.py migrate --plan
python services/django/manage.py migrate
python services/django/manage.py runserver 127.0.0.1:8000
```

In another terminal run `cd frontend && npm ci --ignore-scripts && npm run dev`. Use http://127.0.0.1:5173 and keep the same hostname. Vite proxies /api to Django with the original Host header. The browser uses same-origin session cookies. If port 8000 is busy, use another loopback port in runserver and export the matching SIEM_DJANGO_PORT in both the Vite and smoke-test shells. Set SIEM_HTTPS=1 for secure cookies under HTTPS. Do not expose either dev server to a public network.

Create an account on the sign-in page. A trusted local operator with the same database environment grants a role after independently verifying the account owner. Replace the illustrative address and workspace.

```sh
python services/django/manage.py grant_access analyst@example.org Lab analyst
python services/django/manage.py grant_access operator@example.org Lab admin
```

Reload after access changes. No users inherit access from signup. Admins can register, rotate and revoke agent credentials in their workspaces. Analysts can read. A token is shown only on issue and the server stores its digest. The local grant command records a null web actor. Restrict shell access and retain OS operator audit logs.

## Phase 11 workspace UI

Open http://127.0.0.1:5173/ on the same machine after starting Vite and Django. Sign in or create an account, then follow the membership grant instructions above. The signed-in home page is Overview. If you start at /agents or another protected page, sign-in returns you to the requested page. The dashboard uses PostgreSQL and requires neither an active model nor a search server. Event search needs OpenSearch and indexing. AI and training actions retain their separate prerequisites.

- Select a workspace and 24 hours or 7 days. The URL retains those choices. The chart includes the current partial UTC hour or day. Event counts use Django receipt time, including pending and failed indexing. Alert counts use alert creation time. A fixture notice covers synthetic workspaces, fixture receipts, incidents and scoring jobs. Select Events or Alerts and use Left, Right, Home or End on the bars. The five most recent alerts link to evidence.
- Active agents have an unrevoked key and a check-in within three minutes. Unseen agents have never checked in. Open incidents include investigations across all time. Scoring jobs include pending and running work, completed jobs and failures. Active triage models count approved versions per family. Neither quantity verifies inference service availability. The existing registry, search and review pages can include other authorized workspaces.
- The visible overview refreshes once a minute and on demand. A failed request hides the counters and provides Retry. A 401 returns to sign-in. If the event totals differ from search, check time semantics, indexing failures, filters and agent scope before replaying anything.
- Ctrl+K or Command+K opens page search. Choose a page with the arrow keys and Enter. Escape closes the dialog or mobile menu. Desktop navigation can collapse. Settings shows roles, local collection and retention guidance, and an administrator-only audit history with 25 entries per page. Collector consent, membership changes and retention operations remain local. Only the two display preferences are saved by the new UI in local storage. System reduced motion always overrides animations.
- Migration telemetry.0002 adds an expression index over agent and server receipt time. Schedule an appropriate maintenance window and reserve disk before applying on an existing development database. Building the index can block writes. No receipt data is rewritten. To undo in an isolated development copy, stop writers, back up and verify the plan with `python services/django/manage.py migrate telemetry 0001 --plan`. Only proceed if the sole change removes the new index. Restore the matching earlier frontend and API together.

With the disposable PostgreSQL and event index setup below, a working system Chromium and Playwright Python, run this from the repository root. Keep the same environment in the worker and web processes. The script creates an account, agent, fixture events and audit entries. Use an empty test instance with no competing workers.

```sh
SIEM_DISPOSABLE_TEST=yes SIEM_OVERVIEW_TEST=yes python scripts/smoke_replay.py
```

Add `SIEM_NETWORK_TEST=yes` with a bootstrapped flow index to run the network checks after the administrator audit check. The network scenario ends with analyst access, so run the administrator health and lab scenarios in a separate replay. Use the managed training replay in [learning.md](learning.md) for promotion and rollback. No change to a physical router or cloud account is required.

## Verification and rollback

In a disposable PostgreSQL environment with a separate test role allowed to create databases, run the following. Do not grant CREATEDB to the application role. Django creates and drops a test database.

```sh
(cd services/django && python manage.py makemigrations --check --dry-run && python manage.py test)
(cd frontend && npm test && npm run typecheck && npm run lint && npm run build)
```

Back up local state before upgrades. To roll back a new installation, stop workers and servers, preserve the database and agent state, switch back to the prior application version and restore its matching backup into a separate database. Never reverse initial migrations against live data. No legacy data import is included.

## Native event search

Use a dedicated native OpenSearch instance. Install a supported Linux release using the official signed package or verified archive with its bundled runtime. No separate Java application or Docker stack is needed. Configure a loopback address, single-node discovery, TLS certificate matching the hostname, an authenticated account scoped to the event index and private data/log directories. Have the administrator bootstrap the index with create and mapping privileges, then use only search/read for Django and index/write for the worker. Disable automatic index creation for this index. Start with modest heap settings and check available memory and disk. No dashboards or extensions are required.

Configure the same index and PostgreSQL environment for the worker and Django. Supply OPENSEARCH_PASSWORD privately when using OPENSEARCH_USER. Do not put credentials in the URL or browser.

```sh
export OPENSEARCH_URL=https://localhost:9200
export OPENSEARCH_CA=/path/to/ca.pem
export OPENSEARCH_USER=siem
export OPENSEARCH_INDEX=siem-events-v1
python services/django/manage.py bootstrap_events
python services/django/manage.py index_events --watch
```

Restart Django with these settings. The bootstrap command creates the index only if absent, then compares its mapping to infra/opensearch/events-v1.json. It refuses incompatible mappings. For an isolated disposable fixture host only, the tested alternative used the official opensearch-min-2.19.3-linux-x64.tar.gz archive with SHA-512 verification, bound both transports to 127.0.0.1, discovery.type single-node, HTTP port 19200, transport port 19300, action.auto_create_index false and a 384 MiB heap. For that exact setup set OPENSEARCH_URL=http://127.0.0.1:19200 and leave OPENSEARCH_USER unset. This minimal build has no authentication. Never ingest real logs on that instance or expose it to other users.

## Read-only endpoint and replay

From the root, use the standard Python 3.12 library. Keep a separate private state directory per endpoint. No elevated privileges. An existing directory must belong to the operator with mode 0700.

```sh
python -m python_agent --identity
```

Enter that UUID and name in **Agents** as a workspace admin. Transfer the issued token privately. Run the next command on the endpoint and paste the token into the hidden prompt. Never put it in shell arguments. For remote deployments use only trusted HTTPS with a verified certificate. The example assumes same-host development.

```sh
python -m python_agent --enroll http://127.0.0.1:8000
python -m python_agent --fixture tests/fixtures/auth.jsonl
```

Each invocation sends a scoped heartbeat. With a running worker, open **Events** and refresh after indexing. Expect two rows marked Fixture replay. Search for `failed` and expand the single matching row. Without a running worker execute `python services/django/manage.py index_events` first. The same file resumes from the last saved byte. A copy at a new path replays with identical IDs. On credential rotation use --enroll again with the same state. Revocation denies both ingestion and heartbeat.

The default state directory is ~/.local/state/siem-agent. Pass --state PATH consistently to use another. Its local SQLite file stores UUID, token, cursor and queued sanitized messages with mode 0600. It is not encrypted. Restrict access and back it up privately. PostgreSQL remains the application database. Avoid concurrent collectors sharing an identity.

On an explicitly approved Linux machine only, use `python -m python_agent --auth-log /path/to/permitted/auth.log --watch` against an ordinary UTF-8 file readable by the current user. Start at byte zero. The linux-file-2 parser timestamps each record at collection and recognizes common sshd and sshd-session Failed or Accepted messages for password, publickey and keyboard-interactive. It classifies before keyword redaction. Other lines remain generic auth.log observations. Historical files read rapidly can produce artificial bursts. Reads stop before partial lines. An inode change or observed truncation starts a new stream. Very fast rotation, copy-truncate and unread data in old files can cause loss. Review consent and source-specific sanitization first. Keyword redaction is conservative, can mask ordinary messages and cannot detect every secret.

## Recovery and limits

- The agent checkpoints at most 100 lines per cycle in the same local transaction as the queue insert. At 1,000 queued rows reads pause. It sends up to ten batches of eight per run with eight-second request timeouts, three attempts for transient failures, one and two second backoffs, and 30 seconds between watch cycles. Run without a source to drain the existing spool. Correct malformed input before retrying. The agent advances delivery only after counts match.
- The API accepts up to 100 events and 256 KiB per batch. It stamps ingestion time and scope, rejects conflicting reuse of an ID within an agent and responds 202 after PostgreSQL commit. Format and permission failures leave the batch uncommitted. A 202 confirms durable receipt only. Query and queue status are scoped by membership. Queue counts reflect the authorized agents, independent of message or time filters. Throttles are process-local development limits.
- The worker claims pending rows for 60 seconds, overwrites the same OpenSearch document ID on replay and retries at most five attempts before marking failed. Stop competing workers before manual recovery. After fixing search connectivity run `python services/django/manage.py index_events --retry-failed --watch`. An interrupted lease becomes eligible again. Search failure returns 503 rather than an empty dataset.
- Back up PostgreSQL and OpenSearch together. For lost search data, stop ingestion and workers, choose a fresh versioned index name beginning siem-events-, bootstrap it, then run `python services/django/manage.py index_events --replay-indexed --watch`. Compare counts and scoped samples before switching readers. Retain the previous index for rollback. A single invocation without --watch handles at most 100 due rows. The development mapping has one shard and no replica. Receipts and searchable copies persist until explicit cleanup. No automatic retention is configured. Define matching retention, disk monitoring and backup policies before handling live data.
- Keep service logs private. Search text travels in a URL. Never search for secrets or record query strings at the proxy.

## Repeatable smoke test

From the repository root run `python -m unittest discover -s tests` for isolated collector tests. For the optional full flow use a disposable local database and matching empty search index. Start Django and Vite as above, bootstrap the index, leave the worker stopped and ensure the active environment resolves python with the backend dependencies. Use a browser test environment with Playwright and Chromium installed. The script creates an account, workspace, registry entry and synthetic events and leaves them in the disposable stores. It uses temporary local agent state. Run it only against the same local services configured in the calling shell.

```sh
SIEM_DISPOSABLE_TEST=yes python scripts/smoke_replay.py
```

## Scoring and review

Apply the detection and incidents migrations with the standard migrate command. Run one indexing worker and one scoring worker in separate terminals with the same Django database settings. Only newly accepted receipts enter detection. Existing events are never silently reprocessed. The rule runs without ML dependencies.

For a disposable rule test, replay the following explicitly synthetic series on an enrolled test endpoint.

```sh
python -m python_agent --fixture tests/fixtures/auth-series.jsonl
python services/django/manage.py index_events
python services/django/manage.py score_events
```

The initial success clears any partial series. Each three consecutive failures within five minutes on the same agent and source produce one alert, giving two alerts in one incident. The rule resets on a success or clock regression, ignores unrelated log lines and drops expired failures. Collection timestamps, unrelated users on one host and bursty log imports limit interpretation. For continuous operation replace the one-shot invocations with `index_events --watch` and `score_events --watch`.

For **benchmark replay only**, first follow [offline setup and training](ml/README.md) through Phase 5. The full regression uses the reviewed manifest SHA-256 in [the Phase 5 measurements](ml/transformer-v1.json). Verify the local manifest against that digest before testing. A different build or CPU can produce a different digest. Never bypass a mismatch. Keep the model pin in the scoring worker and inference environments. Share the private bearer credential with the worker and FastAPI. Django also needs it when using [AI Analyst](analyst.md). Keep credentials away from Vite and endpoints.

From the project root in a shell with the Django environment active, set up the following temporary test configuration after reviewing the manifest. The AI process uses the separate CPU environment.

```sh
export SIEM_MODEL_ROOT="$PWD/.local"
export SIEM_TRANSFORMER_VERSION=6977b0afd7ec0cd8e7b9f946f5402eee5e0715ffa7fe2554e80cafd247177e53
echo "$SIEM_TRANSFORMER_VERSION  .local/transformer-v1/transformer/manifest.json" | sha256sum -c -
# Continue only on a verified match.
export SIEM_MODEL_PINS="$(printf '{"transformer":"%s"}' "$SIEM_TRANSFORMER_VERSION")"
export SIEM_INFERENCE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
.local/ai-env/bin/python -m services.ai &
inference_pid=$!
# Wait for startup before running the probe.
.local/ai-env/bin/python -m services.ai.smoke
```

Use the disposable setup from the previous section with both workers stopped. The smoke test controls the worker invocations, including a deliberate failure with a missing internal credential. Use a Python interpreter with Playwright available and Chromium on PATH. The subprocess command `python` must still resolve to the Django environment.

```sh
SIEM_DISPOSABLE_TEST=yes SIEM_INCIDENT_TEST=yes python scripts/smoke_replay.py
kill "$inference_pid"
unset SIEM_INFERENCE_TOKEN SIEM_TRANSFORMER_VERSION SIEM_MODEL_PINS SIEM_MODEL_ROOT
```

The test checks both the Loghub license and BGL digests, takes the final 400 records from the frozen sample and keeps only the timestamp, kind, component and first three alphabetic message terms. It replays each input twice. Do not mix this sparse research sample with real observations or represent the results as intrusion labels. See [data provenance and citation](ml/data-card.md).

### Operator workflow and recovery

- **Scoring** shows the state of complete windows, attempts and controlled errors. The agent, source and detector define each stream. Only fixture event types matching `bgl.KIND.COMPONENT` enter disjoint groups of eight. Receipt order determines grouping. Timestamps order events inside a group, preserving receipt order for ties. Up to seven benchmark or two authentication records may still await a window. There is no automatic backfill or partial prediction.
- **Alerts** links each positive decision to the exact ordered, redacted PostgreSQL receipts already acknowledged by the indexer. A missing receipt blocks scoring or returns 503 on evidence retrieval. Restore from a matching backup. Scores are specific to each detector. A rule count and a mean negative log likelihood have different units.
- **Incidents** groups alerts by the same stream and half-hour UTC bucket of window end. A new alert in a resolved bucket reopens it unassigned. Workspace analysts and admins can claim open work or submit feedback. The owner or an admin can release, resolve or reopen. Review history and audit timestamps persist. Feedback records user judgment. It never retrains or promotes a model.
- The worker leases for 60 seconds. A restarted worker can reclaim an expired job. Five failed attempts exhaust automatic retries. After a failure restore any missing evidence or index delivery first, check the private service and version pin, then run `python services/django/manage.py score_events --retry-failed`. This local operator command requeues up to 100 failed jobs across the database, audits each job as a system action and processes up to 100 due jobs. Stop other workers during recovery. Existing version pins remain fixed. Check the dashboard for remaining work and repeat if necessary.
- No automated expiry is enabled. Back up streams, jobs, evidence, incidents, activities and audit records together. Restrict access to the database, local command environment and job logs. Establish retention and operator attribution policies before using live data. On rollback stop workers and ingestion, keep the evidence stores intact and restore a matching application, database, index and trusted model version in isolation.

## AI Analyst

Follow the [Phase 7 guide](analyst.md) for the pinned sentence encoder, Ollama setup, scoped knowledge publication, investigation workflow and outage checks.

## Network visibility

Follow the [Phase 8 network guide](network.md) to bootstrap the separate flow index, replay synthetic observations and verify analyst masking. Use the same Django project, workers and enrolled agent. Lab adapters and external egress checks are opt-in. The default replay requires neither.

## Free advisory feeds and training data

Apply the Django migrations to the development database, then follow the [Phase 8.5 guide](advisories.md). The Advisories page runs on PostgreSQL. It requires no paid key, external AI provider, OpenSearch instance or new Python dependency. The public KEV download is an explicit operator command. Offline imports are supported.

## Phase 8.6 · Local Linux host and future servers

One Linux machine can run the SIEM and the first enrolled agent. A local database, API and Vite are sufficient for health readings. Start OpenSearch and its worker for event search. Defer model training and generation when memory is tight. Run only on equipment you own or have approval to monitor. Server registration works with the same agent protocol on physical, virtual, AWS EC2 and other cloud Linux hosts.

1. Follow the enrollment steps above. In **Agents**, select the machine type and optionally enter its IP address or DNS hostname. That label is visible to workspace admins. The server never connects to the label. A registered UUID and secret on the monitored host are required. Use trusted HTTPS for non-loopback endpoints. No AWS keys or public router ports are required.
2. Install the health dependency in the agent environment. Check the authorized interface name locally and run one sample. Replace `wlan0` with the actual interface. Use the same private `--state` directory as enrollment.
3. Choose **Agents → View health**. The page refreshes every 30 seconds. Compare sample time to last contact. A recent heartbeat within three minutes does not guarantee a fresh health sample.

```sh
python -m pip install -r python_agent/health-requirements.txt
python -m python_agent.health --interface wlan0
python -m python_agent.health --interface wlan0 --watch
```

Watch mode uses the agent’s one- or five-minute monitoring policy and backs off after connection failures. Ctrl+C stops the local process. The collector retains a bounded queue of unacknowledged samples. Interface counters measure OS totals. Rates need two samples from the same interface on one page within ten minutes, with nondecreasing counters. Visible TCP and process counts depend on OS permissions. The agent never sends process arguments. Missing Wi-Fi levels, default routes, TCP counts or router exports stay unknown.

Only add `--check-internet` with approval to contact Google's connectivitycheck.gstatic.com over HTTPS. The fixed request uses the chosen interface, a three-second curl timeout and no credentials. Latency includes DNS, TLS and server response. A failed check cannot establish a complete internet outage. No external service is contacted for connectivity by default.

For Jio AirFiber, default gateways, signal strength and traffic counters come from the Linux host. Router capabilities vary. If an authorized local operator can export an inventory, supply `--router-export PATH` with an owner-only, mode 0600 normalized JSON file. Use alias labels only. The file must be refreshed within 15 minutes of each sample. No router login, discovery or device probing is performed.

```json
{"interface":"wlan0","observed":"2025-01-02T12:00:00Z","devices":["Fixture laptop","Fixture phone"]}
```

The example is synthetic and deliberately stale. A missing export differs from a valid empty list. Analysts see only the count. Do not pass a raw router backup. For additional network identity observations use [the network collector](network.md).

Optional `--auth-log PATH` uses the existing redacted authentication collector. Only opt in after reviewing what that file contains. Optional `--system-log PATH` and `--app-log PATH` accept permitted local text files, infer a severity and send fixed messages without original text. The log spool is bounded, and collection timestamps are UTC. The daily table separates ingested events from fixtures. For eligible incident feedback see [training preparation](advisories.md).

Health samples persist until a local operator applies retention. Preview with `python services/django/manage.py prune_health --workspace-id 1 --days 30`. Use the actual workspace ID. The explicit `--apply` option removes up to 5,000 expired health records in one audited transaction. The allowed retention window is 7–365 days. It leaves event receipts, incidents and network histories intact.

## Phase 9 · Isolated lab tests

Apply the network migration with the usual development database settings. Follow the [lab guide](lab.md) for the simulation, local approval, evidence and recovery steps. Open **Agents → Lab tests** for the enrolled machine. A simulation needs only the existing Django and agent dependencies. No router, extra server, network privileges, cloud account or model is required.

The optional browser replay uses disposable local stores and an in-memory simulation. In the [smoke test](#repeatable-smoke-test) setup run `SIEM_DISPOSABLE_TEST=yes SIEM_HEALTH_TEST=yes SIEM_LAB_TEST=yes python scripts/smoke_replay.py`. Use a separate invocation for the Phase 8 network replay because each finishes with a restricted account.

## Phase 10 · Managed training

Follow the [managed training guide](learning.md) for PostgreSQL migration, the private artifact directory, the CPU worker, simulation and release recovery. Use **Models** to manage one workspace and family at a time. Training starts disabled. The worker runs outside the web server. A passing candidate still needs explicit admin approval.

## Phase 12 operator workflow

Phase 12 is included in `main`. The private transfer steps below apply only to the original incremental bundle based on `d410b20`. Skip to [local development](#local-development) for a normal clone. Never replace a dirty checkout. Keep the existing laptop state and production databases separate. The core needs CPython 3.12, PostgreSQL 16, Node 24 and npm 11. There are no new runtime packages for Phase 12. The old launch scripts do not start this architecture.

### Private transfer to Jarvis

If receiving the private incremental bundle from the cloud checkout, inspect `git status -sb`, `git log -3 --oneline` and `git worktree list` on Jarvis first. In a repository containing the verified base object, set `BUNDLE` to the securely transferred bundle. Check the base, bundle and branch tip without merging. If the destination branch or directory exists, inspect it before going further. These instructions use a fresh working directory.

```sh
git rev-parse --verify 'd410b20^{commit}'
git bundle verify "$BUNDLE"
git bundle list-heads "$BUNDLE"
git fetch "$BUNDLE" refs/heads/feat/phase-12-network-visibility:refs/heads/feat/phase-12-network-visibility
git worktree add ../siem-phase12 feat/phase-12-network-visibility
cd ../siem-phase12
git status -sb
git merge-base --is-ancestor d410b20 HEAD
```

### Local development

Follow Accounts and registry above with a fresh development login and a new database such as `siem12_dev`. Verify the actual database, role and version before reviewing the migration plan. Never reuse a production database, existing agent directory or index. Do not install missing system dependencies, expose ports or change firewall settings as part of this workflow. In both local application shells set the same backend port, for example `export SIEM_DJANGO_PORT=18012`. Keep secrets exclusively in the backend environment.

```sh
psql -Atc 'select current_database(), current_user, version()'
python services/django/manage.py check
python services/django/manage.py migrate --plan
```

For an existing v3 development copy the expected additions are network migrations 0003, 0004 and 0005. Verify the plan, backup and role before applying it. A new empty database also needs all earlier schema migrations.

```sh
python services/django/manage.py migrate --noinput
python services/django/manage.py migrate --check
python services/django/manage.py runserver 127.0.0.1:18012
```

In the frontend shell use `cd frontend && npm ci --ignore-scripts && npm run dev -- --host 127.0.0.1 --strictPort`. Use http://127.0.0.1:5173 and create an account. Grant the verified operator admin access locally. Set a new private directory in `STATE`. Run `python -m python_agent --state "$STATE" --identity`. Register the UUID under Agents. Then run `python -m python_agent --state "$STATE" --enroll http://127.0.0.1:18012` and enter the credential privately. Use that state for all subsequent commands.

### Acceptance sequence

1. Follow [Jarvis identity verification](network.md#phase-12a--verify-identity-on-jarvis) without touching link configuration. Compare with local readings and record a redacted pass or exact mismatch. Egress remains disabled.
2. In a lab workspace approve a single exact owned asset. Follow [operator reports](network.md#phase-12b--operator-reports) to import the first report. Open the agent card and then the Network page. Import the second authorized report. The alert demonstration needs an explicit closed → open transition on the same protocol and port. No transition means no such alert.
3. Open Network map → Open service alerts → Inspect evidence → Compare reports. Follow both dated sources. Return to the finding and open Review with AI Analyst. Try both supported questions. Leave private generation off for a lower-memory evidence-only run.
4. Run [local scheduling](lab.md#phase-12d--maintenance-and-scheduling) separately. Verify one read-only inventory receipt and one in-memory simulation. Confirm the simulation label and compare the three simulation readings. Test cancellation and loss of authorization only in a disposable workspace.
5. Start OpenSearch only for indexed search or flow verification. Follow the existing event and flow bootstrap guides using isolated storage. A fresh authorized export and the existing operator-supplied adapter are prerequisites for live route and flow validation. No browser action performs these measurements.

### Disposable regression and rollback

Use a separate development database, test role and empty disposable event and flow indexes. Bootstrap both mappings and keep competing workers stopped. Run Django test discovery from `services/django`. With unconfigured model credentials and a Playwright interpreter that can launch Chromium, run the command below from the repository root. The child `python` must resolve the backend dependencies. The script creates its own fixture accounts, generates two temporary reports in memory, invokes only the simulator and fixture checks, and downgrades its own test membership.

```sh
SIEM_DISPOSABLE_TEST=yes SIEM_PHASE12_TEST=yes python scripts/smoke_replay.py
```

Inspect [network retention](network.md#phase-12e--findings-and-retention) before collecting personal data. For rollback, stop the schedule worker and application writers, preserve the local journal and both stores, and restore a matching backup into an isolated database with the earlier application. Do not reverse migrations against evidence. No version of this runbook requires public access, model promotion or a network configuration change.

## Network operations operator runbook

The network operations workflow is included in `main`. For a fresh clone, follow [Accounts and registry](#accounts-and-registry). The Jarvis examples describe the existing `feat/siem-network-ops-v1` worktree and its private launchers. Keep previous agent state and existing services intact. On Jarvis, the isolated development stack uses its own PostgreSQL 16 Unix socket (`15445`, database `ops_dev`, role `ops_app`), Django on `127.0.0.1:18014`, Vite on `127.0.0.1:5187`, the bounded background worker (`monitor_ops --watch`), and optional OpenSearch on `127.0.0.1:19214`.

### Configuration and migrations

- Pin the SIEM server's existing enrolled UUID via `SIEM_HOST_AGENT_ID` in the backend environment only (empty by default; never inferred from IP or hostname). Do not issue a second identity for Jarvis.
- Public egress checks stay disabled unless explicitly enabled locally. OpenVPN status is read-only and requires a preconfigured, approved profile; browser controls never elevate privileges, connect/disconnect VPNs, run scans, or alter MAC/IP settings.
- Eight additive migrations apply after the 30 Phase 12 baseline migrations (38 total): `advisories.0002_citation_freshness`, `advisories.0003_citation_affected`, `agents.0003_monitoring`, `agents.0004_baseline_review`, `detection.0002_monitoring`, `incidents.0002_reviewed_outcomes`, `network.0006_assessment_context`, and `network.0007_requested_profile`.

### Startup and worker commands

On Jarvis the local launcher manages separate transient user services. Start the minimum set explicitly. The no-argument start also launches search and private inference in the current installation. These private launchers and credentials stay outside Git. Use the setup steps at the top of this guide on other machines.

```sh
cd ~/Downloads/SIEM-network-ops
.local/ops start pg web ui worker
.local/manage check
.local/manage migrate --check
.local/ops status
.local/ops start search   # optional: loopback OpenSearch (-Xms256m -Xmx256m)
.local/ops stop search    # stop search when indexed flows/events are not needed
```

Equivalently, run the background worker directly outside web requests:

```sh
python services/django/manage.py monitor_ops --watch
```

### Review ports by IP

Open [Assessment Lab](http://127.0.0.1:5187/assessment) as a workspace administrator. **Port review** opens the first active host on the current page. Select a host on the left or enter one approved IPv4 or IPv6 address in **Target IP** and click **Review ports**. Change **Profile** to filter the selected report in place. **Clear** removes the target and results from the screen.

- **Ports / Hosts** shows port, protocol, observed state, service, reported product and version, and the change from the preceding report. The state counts above the table cover the whole report. Select **Services** to narrow the displayed page to one service.
- **Report output** shows the same filtered page as normalized text with earlier and selected observations. The importer discards raw XML and command lines.
- **Host details** shows context, source, coverage, observation time and any reported OS estimate. **Reports** opens earlier imports by observation time. Choose **Compare reports** for a custom comparison.
- **Topology** shows recent workspace evidence across hosts. The network map can include other destinations.

Use the arrow keys to move between tabs. On narrow screens, use **Browse hosts and services** to expand the list and the **Assessment view** menu for imports, simulation and related network views.

The lookup uses the most recent observation time in the current approval’s imported Nmap XML reports. It sends no traffic to the asset. For an empty history, use **Import Nmap XML** and select the matching approved asset. For an unknown or retired address, check the workspace and **Asset approvals**. Analysts have masked report history without the address lookup.

On the isolated demonstration workspace, the fixture at `192.0.2.20` has two reports. **Newly open ports** shows TCP 80, **Confirmed closures** shows TCP 22 and **Unobserved ports** shows TCP 8080. The last result means the second report omitted the port.

### Plan and verify a MAC change

Open [Host & Network](http://127.0.0.1:5187/host) in a separate browser profile for the isolated server. Select the interface by name. **Refresh** reloads the last stored agent report. The timestamp indicates its age. Expand **MAC history, IPv6 and public addresses** for the permanent, first and baseline readings. The existing enrollment remains stable.

- **Plan MAC change** records the requested value, interface and time range. Check the time zone before saving. The generator supplies a candidate for the form only. The OS or router administrator remains responsible for real changes and recovery. Never treat a generated value as proof that it is available on the LAN.
- **Maintenance windows** shows the last reading before the window, requested value and latest reading inside it. A match needs a real transition on the selected interface between the later of submission or start and the exclusive end. An expired window with no reading has no evidence of the result. A match is historical evidence, and the actor remains unknown. **Interface history** shows later changes.
- **Simulate MAC now** opens a single in-memory test. Select **Request one simulation** and follow [local approval](lab.md#request-a-simulation). The test runs after confirmation and creates no schedule. Reopen the dialog for pending requests or choose **All tests and history** to inspect older receipts.
- **Schedule MAC simulation** creates a finite schedule. Approve it on the enrolled machine before the first due time using the command in **Schedules**. A missed occurrence stays missed. Never use a simulator result to verify a physical link.

To submit a new read-only observation on this workstation, use the existing Jarvis state. Set `IFACE` to the exact link shown in the UI. Run once before and again during the window after any independently authorized local work. Health samples alone do not update identity history.

```sh
cd ~/Downloads/SIEM-network-ops
.venv/bin/python -m python_agent.network --state .local/jarvis --interface "${IFACE:?Select the local interface}"
```

Wait for acknowledgement and choose **Refresh** on the host. A pinned planner filters the maintenance list to this interface. **All interfaces** opens the general scheduler. The sidebar keeps secondary queues under **More tools**. In **Network**, open **More views** for approvals, route hops, flow history, packet simulation and service alerts. On phones, use the single view selector.

### Operational commands

Run the following commands from the repository root with the private Django environment active. On Jarvis use `source .local/env` in the operator shell. Keep this environment out of the frontend.

```sh
# Fixture monitoring replay (rolls back without --fixture-agent)
SIEM_DISPOSABLE_TEST=yes python services/django/manage.py ops_fixture --workspace-id 1 --interval 60
SIEM_DISPOSABLE_TEST=yes python services/django/manage.py ops_fixture --workspace-id 1 --fixture-agent "$VM_UUID" --interval 300

# Offline advisory enrichment and explicit public citation refresh (offline by default)
python services/django/manage.py enrich_ops --workspace-id 1
python services/django/manage.py refresh_citation --source osv --workspace-id 1 --cve CVE-XXXX-YYYY
# Add --allow-public-refresh only when approved for minimal identifiers:
#   NVD CPE query:  --source nvd --cpe cpe:2.3:a:vendor:product:version:*:*:*:*:*:*:* --allow-public-refresh
#   OSV query:      --source osv --package NAME --pkg-version VERSION --ecosystem ECOSYSTEM --allow-public-refresh
# Background worker retry_due() also stays off unless SIEM_ALLOW_PUBLIC_ENRICHMENT=yes.

# Reviewed host baseline inspection, approval, or withdrawal back to rules
python services/django/manage.py review_baseline --workspace-id 1 --agent-id "$AGENT_UUID" --start "$START_ISO" --end "$END_ISO"
python services/django/manage.py review_baseline --workspace-id 1 --agent-id "$AGENT_UUID" --start "$START_ISO" --end "$END_ISO" --approve "$VERSION"
python services/django/manage.py review_baseline --workspace-id 1 --agent-id "$AGENT_UUID" --withdraw "$VERSION"
```

Local scheduling (`python -m python_agent.schedule`) and immediate simulator approval (`python -m python_agent.lab`) keep their existing local confirmation prompts and fixed simulator bounds described in [lab.md](lab.md#phase-12d--maintenance-and-scheduling). Model training stays off by default, uses `time-host-frozen-v2` (whole-machine holdout plus rule comparison), and requires human review plus pinned reload for any promotion or rollback; see [learning.md](learning.md#data-and-model-card).

### Verification and backup/restore

```sh
# Read-only Jarvis interface comparison against ip/nmcli (egress disabled)
SIEM_VERIFY_HOST=yes SIEM_TEST_LOGIN=.local/login.txt IFACE="$IFACE" python scripts/verify_ops_host.py

# Disposable end-to-end Playwright suite (enable optional flags as needed)
SIEM_DISPOSABLE_TEST=yes SIEM_TEST_LOGIN=.local/login.txt SIEM_UI_PORT=5187 python scripts/ops_browser.py
# Optional flags: SIEM_OPS_PLAN=yes SIEM_OPS_INCIDENTS=yes SIEM_OPS_FLOWS=yes SIEM_OPS_SIMULATION=yes SIEM_OPS_IMMEDIATE=yes SIEM_FIXTURE_STATE=.local/vm

# Backup and full-table hash verification into a fresh isolated restore database
SIEM_DISPOSABLE_TEST=yes bash scripts/check_ops_restore.sh

# Search-on latency/memory rehearsal (starts and stops siemops-search automatically)
.local/search-test
```

### Final demo walkthrough

1. Open `/host` (**Host & Network**) to inspect Jarvis's live read-only identity card with the pre-existing UUID and public egress disabled.
2. Open `/agents` and select **Fixture · Linux VM** (labeled fixture) to inspect monitoring interval, endpoint log queue, index/scoring stages, and thresholds.
3. Open **Network → Asset approvals → Services**, import the second authorized synthetic report, and confirm the newly open port, confirmed closure, unobserved port, and duplicate rejection.
4. Open **Network map** (and **Packet simulator** / **Flow history** when search is on), follow **Open service alerts → Inspect evidence → Review service incident → Ask AI Analyst** to inspect cited evidence-only guidance and missing-version CVE abstention.
5. Trigger or inspect a fixture resource anomaly (`cpu_spike` / `memory_sustained`), open the incident timeline, and review its cited evidence-only explanation.
6. Separately open **VPN connection** on `/host` (showing read-only prerequisites) and **Change planning** / **Lab** to preview **Plan MAC change** and **Schedule MAC simulation** on the fixture VM. No live interface change or external probe is needed.

### Safety and rollback

Keep all dev servers on loopback. Never commit secrets, dumps, agent state, or raw captures. To roll back, stop `siemops-worker`, `siemops-ui`, `siemops-web`, and optional `siemops-search`, keep `.local/pgdata` and `.local/ops-backup.*`, and restore the verified dump into an isolated database alongside the previous commit (`b209174`). Do not reverse migrations over evidence.
