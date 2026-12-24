# <img src="assets/siem-logo.svg" alt="" width="40" valign="middle"> SIEM 3.0

**A local-first security information and event management workspace for Linux.** Monitor endpoints, compare network observations, investigate alerts and review the evidence behind model-assisted findings.

[Quick start](#quick-start) · [Try the demo](#try-the-demo) · [Features](#features) · [Architecture](#architecture) · [Verification](#verification) · [Runbooks](#runbooks)

An operator can follow a service change from the two reports that established it, through a finding and an incident, to a cited explanation. An analyst can check the original evidence and record a review. The same workspace covers machine health, event search, network identity and model evaluation.

![Assessment Lab showing an approved synthetic host, its two open ports and changes from an earlier imported report](assets/assessment-lab.png)

*Assessment Lab with synthetic reports. The table shows the state an operator reported at a particular time. The browser sends no traffic to the target.*

## Features

| Screen | What you can do |
| --- | --- |
| **Overview** | Switch workspaces and time ranges. Follow event intake, active agents, open incidents, recent alerts and pending or failed scoring jobs. |
| **Agents** | Enroll a local Linux host, server or VM with a stable UUID. Issue, rotate or revoke scoped credentials. Inspect heartbeat, last ingestion, queued data and stale readings. |
| **Host & Network** | Compare OS-reported permanent, first observed, baseline and current MAC addresses. Inspect IPv4 and IPv6 prefixes, address scope, gateways, link state and network profile. See public egress and OpenVPN state separately when configured. |
| **Agent health** | Review CPU, memory, disk, process and connection counts, network counters and optional router summaries. Configure one- or five-minute sampling, sustained thresholds, cooldowns and maintenance periods. The endpoint collector must be running. |
| **Assessment Lab** | Select an approved host or enter its IP. Filter imported Nmap XML by profile, service and change. Inspect ports, protocols, versions, reported OS confidence, normalized output, topology and earlier reports. |
| **Network** | Review identity changes, baselines, approved assets, service findings, route hops, unanswered hops and flow history. Explore the map or its keyboard-accessible list. Replay synthetic packet outcomes without sending packets. |
| **Change planning and lab tests** | Record intended MAC or LAN IP maintenance and compare it with later readings. Request one in-memory simulation or a finite schedule, approve locally, cancel a request and inspect rollback receipts. |
| **Events and Scoring** | Search indexed, redacted events and inspect delivery and scoring failures. Review evidence from supported authentication, application, network, resource and model detectors. |
| **Findings, Alerts and Incidents** | Follow unexpected exposure, advisory matches, identity changes and log or resource anomalies. Inspect grouped timelines, source observations, severity and review outcomes. |
| **Advisories** | Search CVEs, inspect CISA KEV membership, NVD and OSV metadata, vendor assessments, package versions, affected ranges and citation freshness. Insufficient version evidence stays visible. |
| **AI Analyst** | Ask about a specific incident or network finding. Follow citations to authorized evidence and reviewed knowledge. Check uncertainty, model provenance, evidence-only results and abstentions. |
| **Models** | Queue CPU training and evaluation, inspect data splits, drift, loss and held-out metrics, compare a candidate with rules and the active model, approve a version or roll back. |
| **Settings and access** | Review workspace roles and administrator audit history. Switch themes, collapse the sidebar and use Ctrl+K or Command+K to find a page. |

### What runs where

- The dashboard and report comparison work with Django, PostgreSQL and the React client. A fresh database starts empty. The background worker processes monitoring and scoring jobs.
- Endpoint collection is read-only by default. Approved local authentication, system and application logs are optional. The agent keeps a bounded local queue through outages. Reuse its private state directory to preserve identity.
- Port review reads approved offline reports. A profile filters stored results. The application neither launches scans nor executes arbitrary commands. Route and flow views require observations from an authorized source. The packet simulator is synthetic.
- **Simulate MAC now** requests one cycle without a schedule. It requires confirmation on the enrolled machine and leaves physical interfaces unchanged. Real network changes and VPN connections stay with the authorized local administrator. Public egress checks and public advisory refresh are opt-in.
- Workspace roles control access. Administrators manage enrollment and approvals. Analyst views mask sensitive network details. The AI can explain evidence but cannot execute commands, change configuration or promote models.

## Quick start

Use a disposable Linux development environment with Git, CPython 3.12 and venv, Node.js 24, npm 11 and PostgreSQL 16. The default branch includes Host & Network and Assessment Lab. The dashboard runs natively with Django, PostgreSQL and Vite. You can leave search, inference, collectors and workers stopped for the first sign-in.

### 1. Prepare the database and API

```bash
git clone https://github.com/pratikyelwande/SIEM.git
cd SIEM
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r services/django/requirements.txt
```

Have a database administrator create a dedicated development login and empty database. The examples use `siem` for both. Follow [database setup and authentication](docs/native.md#accounts-and-registry) and configure a private PostgreSQL password file or authenticated local socket.

Run the following in Bash from the repository root. The first run generates a private Django key under the ignored `.local/` directory. Reuse it for subsequent runs.

```bash
umask 077
mkdir -p .local
if [ ! -e .local/django-secret ]; then
  python -c 'import secrets; print(secrets.token_urlsafe(64))' > .local/django-secret
fi
export SIEM_SECRET_KEY="$(cat .local/django-secret)"
export PGHOST=127.0.0.1 PGPORT=5432 PGUSER=siem PGDATABASE=siem
python services/django/manage.py check
python services/django/manage.py migrate --plan
```

Check that the plan targets the new development database before applying it.

```bash
python services/django/manage.py migrate
python services/django/manage.py runserver 127.0.0.1:18014
```

### 2. Start the console

In another terminal from the repository root, run the following commands.

```bash
cd frontend
npm ci --ignore-scripts
npm run dev
```

Open [the dashboard](http://127.0.0.1:5187/) and create an account. Vite proxies `/api` to Django on `127.0.0.1:18014`. If port 5187 is busy, Vite stops instead of picking a different URL. Check which checkout is running or [choose a separate pair of ports](docs/native.md#accounts-and-registry).

After signing in, open [Host & Network](http://127.0.0.1:5187/host) and [Assessment Lab](http://127.0.0.1:5187/assessment) from the sidebar. A fresh database has no enrolled host, imported reports or workspace memberships. These pages show their empty states until you configure access and supply data.

### 3. Grant workspace access and start monitoring

Signup creates an account without workspace privileges. A trusted local operator should verify the account and replace the example email below. In a third terminal from the repository root, use the same database and key as the API.

```bash
source .venv/bin/activate
export SIEM_SECRET_KEY="$(cat .local/django-secret)"
export PGHOST=127.0.0.1 PGPORT=5432 PGUSER=siem PGDATABASE=siem
python services/django/manage.py grant_access operator@example.org Lab admin
python services/django/manage.py monitor_ops --watch
```

Reload the console and select **Lab**. The Assessment Lab workspace selector and **Port review** are available to its administrator. Use the `analyst` role for a reviewer. These commands start the application and monitoring worker. Endpoint collectors, search indexing and private model services each have separate setup.

## Try the demo

### Compare two service reports without a scanner

From a new shell in the repository root, generate two small fixture files with the included test helper. The files contain a documentation address and synthetic services.

```bash
source .venv/bin/activate
python - <<'PY'
from pathlib import Path
from tempfile import mkdtemp
from scripts.synthetic_inventory import sample

folder = Path(mkdtemp(prefix="siem-reports-"))
(folder / "before.xml").write_bytes(sample())
(folder / "after.xml").write_bytes(sample(True))
print(folder)
PY
```

1. In **Assessment Lab → Asset approvals**, approve `192.0.2.20` in the disposable workspace and select **Synthetic fixture**.
2. Return to **Assessment Lab → Import Nmap XML**, select the approved fixture and import `before.xml` followed by `after.xml`.
3. Open **Port review**. Select the fixture and change **Profile**. Use **Reports** to inspect the earlier observation or **Compare reports** to choose a comparison.
4. Open **Findings** to review the exposure and follow the report evidence. To exercise incident creation, link a separately enrolled fixture agent when approving the asset, set the new exposure to **Unexpected** and run the monitoring worker. An unlinked asset can produce a finding without an incident. A port number alone cannot establish a vulnerability.

| Reported port | Before | After | Interpretation |
| --- | --- | --- | --- |
| TCP 80 | Closed | Open | Newly open |
| TCP 22 | Open | Closed | Confirmed closure |
| TCP 443 | Open, HTTP | Open, HTTPS | Reported service changed |
| TCP 8080 | Open | Omitted | Unobserved in the second report |

The importer deduplicates repeat submissions. It accepts bounded, DTD-free Nmap XML and rejects script results. See [report format and approval rules](docs/network.md#phase-12b--operator-reports).

### Connect a Linux endpoint

For a **new test endpoint** on the same machine, use a fresh private state directory in the activated Python environment. For a machine already enrolled, reuse its existing directory and credentials. Never issue a second identity just because an address changed.

```bash
export STATE="$PWD/.local/demo-agent"
python -m python_agent --state "$STATE" --identity
```

Register the displayed UUID under **Agents** and transfer the issued credential privately. Enter it only at the hidden prompt. The following loopback URL assumes the endpoint and API share the machine.

```bash
python -m python_agent --state "$STATE" --enroll http://127.0.0.1:18014
python -m python_agent --state "$STATE" --fixture tests/fixtures/auth.jsonl
```

Check **Agents** for the heartbeat. Indexed **Events** requires the [OpenSearch index and delivery worker](docs/native.md#native-event-search). To display the SIEM server under **Host & Network**, set `SIEM_HOST_AGENT_ID` to the existing server UUID in Django, restart the API and submit a [read-only inventory](docs/network.md#read-only-linux-inventory). For remote endpoints use authorized private connectivity and authenticated HTTPS.

## Architecture

```text
Linux agent ──────────────┐
                          ├── Django REST API ─── PostgreSQL
React + TypeScript UI ────┘          │                 │
                                     │          background workers
                                     │                 │
                            private FastAPI       OpenSearch
                           scoring and retrieval  events, flows, knowledge
```

PostgreSQL stores workspace access, agent state, observations, job records, reviews, audits and model metadata. The endpoint uses local SQLite for its identity, credentials, cursors and queued messages. Model artifacts stay in private storage. The frontend only talks to the application API.

| Optional capability | Setup |
| --- | --- |
| Search and flow history | Configure [OpenSearch and indexing](docs/native.md#native-event-search) and the [flow index](docs/network.md#replay-in-an-isolated-workspace). |
| Health and local logs | Install [agent health dependencies](docs/native.md#phase-86--local-linux-host-and-future-servers) and run an authorized collector on the endpoint. |
| Advisory enrichment | Load [offline advisory records and vendor assessments](docs/advisories.md). Public refresh requires an explicit operator choice. |
| Cited investigations | Configure the [private retrieval and inference services](docs/analyst.md) and publish reviewed knowledge for the workspace. |
| Model training | Use the [CPU environment](docs/ml/README.md), a private artifact directory and the [training worker](docs/learning.md). Training starts disabled. |

### Models and evaluation

The offline experiments cover completed connections from KDD Cup 1999 and eight-event windows from the Loghub BGL sample. The repository includes [split provenance](docs/ml/split-v1.json), [classical results](docs/ml/classical-v1.json), [neural results](docs/ml/deep-v1.json), [Transformer results](docs/ml/transformer-v1.json) and [dataset limitations](docs/ml/data-card.md).

Managed triage evaluates previously alerted incidents using logistic regression, an MLP, an autoencoder, an LSTM or a Transformer. Local evaluation separates hosts and time periods and compares candidates with rule alerts and the active model. Unreviewed predictions do not become labels. An administrator reviews a candidate before promotion and can revert an approved version. Benchmark scores do not measure missed attacks across an entire network.

## Verification

Run these checks with the Django environment active and a disposable PostgreSQL configuration. The Django test role needs permission to create a separate test database.

```bash
python services/django/manage.py check
python services/django/manage.py makemigrations --check --dry-run
python services/django/manage.py migrate --check
python -m unittest discover -s tests
(cd services/django && python manage.py test)
(cd frontend && npm test && npm run typecheck && npm run lint && npm run build)
```

Use the separate [ML test environment](docs/ml/README.md#native-linux-setup) for `python -m pytest -q ml/tests`. Browser replays require a disposable fixture workspace. The [verification report](docs/phase-reports/network-ops.md) distinguishes local Linux checks from simulated results and lists outstanding hardware and integration tests.

## Runbooks

- [Native Linux setup](docs/native.md) · [Network operations](docs/native.md#network-operations-operator-runbook) · [HTTP API](docs/architecture/api.yaml)
- [Port review](docs/native.md#review-ports-by-ip) · [Host identity and maintenance](docs/native.md#plan-and-verify-a-mac-change) · [One-time and scheduled simulations](docs/lab.md)
- [Event collection](docs/native.md#read-only-endpoint-and-replay) · [Detection and review](docs/native.md#scoring-and-review) · [Network retention](docs/network.md#phase-12e--findings-and-retention)
- [AI Analyst](docs/analyst.md) · [Advisory evidence](docs/advisories.md) · [Model evaluation and rollback](docs/learning.md)
- [Phase 12 report](docs/phase-reports/phase-12.md) · [Backup and restore checks](docs/native.md#verification-and-backuprestore)

This is a development and evaluation project. Use disposable data first. Define access, retention and recovery procedures before collecting real telemetry. Keep credentials, local agent state, captures, datasets and model weights outside Git.

## License

Original project code is covered by the [MIT License](LICENSE). Third-party dependencies and datasets retain their own terms. See the [research data card](docs/ml/data-card.md) for attribution and use restrictions.
