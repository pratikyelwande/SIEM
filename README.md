# <img src="assets/siem-logo.svg" alt="SIEM shield logo" width="40" valign="middle"> SIEM

**A local-first security monitoring and incident investigation workspace.**

SIEM stands for *Security Information and Event Management*. This project brings security events, endpoint status, alerts, and investigation evidence into one dashboard. The current v3 workspace adds model-assisted triage while keeping review and decisions with the analyst.

> **Start with [`ai-siem-v3-expanded`](https://github.com/pratikyelwande/SIEM/tree/ai-siem-v3-expanded).** This README is on the default branch, `main`, which contains the legacy implementation. The setup below is for the current v3 workspace, not the older Express, Java, or Go components.

[Features](#features) · [Architecture](#architecture) · [Quick start](#quick-start) · [Documentation](#documentation)

## Features

| Area | What it does |
| --- | --- |
| Workspace overview | Shows event intake, active agents, recent alerts, open incidents, and scoring job status. |
| Endpoint monitoring | Receives scoped agent check-ins and telemetry. The local runbook supports labeled synthetic events for development. |
| Event search and alert review | Indexes supported events in OpenSearch and links alerts to the underlying evidence. |
| AI-assisted investigations | Reviews a selected incident using event evidence and cited knowledge. The analyst reviews the result; the assistant does not execute commands or make changes. |
| Model experiments and triage | Provides CPU-first offline benchmarks, scoring jobs, and a workflow for reviewing candidate triage models before promotion. |
| Access and audit | Supports workspace roles, agent credential management, and administrator-only workspace audit history. |

## Architecture

```text
Python endpoint agent -> Django API -> PostgreSQL
                            |
                     indexing worker -> OpenSearch

React / TypeScript console -> Django API
                             -> optional local scoring and investigation services
```

The overview and workspace setup use **Django REST Framework, PostgreSQL, and a React/TypeScript frontend built with Vite**. **OpenSearch** is needed for indexed event search, not for opening the overview. Local ML and AI investigation services have separate setup requirements.

## Quick start

Run this on a Linux development machine. You need **Git, CPython 3.12 with venv, Node.js 24 with npm 11, and PostgreSQL 16** (or another release supported by Django 5.2).

### 1. Check out v3 and prepare PostgreSQL

```bash
git clone --branch ai-siem-v3-expanded https://github.com/pratikyelwande/SIEM.git
cd SIEM
```

Have your local database administrator create an empty development database and a dedicated login. The commands below assume both are named `siem`. Follow the [database setup in the native runbook](https://github.com/pratikyelwande/SIEM/blob/ai-siem-v3-expanded/docs/native.md#accounts-and-registry) for authentication. Do not reuse a production database.

### 2. Start the API

From the repository root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r services/django/requirements.txt

export PGHOST=127.0.0.1 PGPORT=5432 PGUSER=siem PGDATABASE=siem
export SIEM_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
python services/django/manage.py check
python services/django/manage.py migrate --plan
python services/django/manage.py migrate
python services/django/manage.py runserver 127.0.0.1:8000
```

For subsequent runs, reuse the same `SIEM_SECRET_KEY` from a private environment file or secret manager. Do not commit it or database credentials.

### 3. Start the frontend

In a second terminal, from the repository root:

```bash
cd frontend
npm ci --ignore-scripts
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173) and create a local account. Signup does not grant workspace access. A trusted operator must grant the account a role using the [workspace access instructions](https://github.com/pratikyelwande/SIEM/blob/ai-siem-v3-expanded/docs/native.md#accounts-and-registry). Sign back in or reload, then open **Overview**. An empty workspace is expected before event ingestion.

To try indexed event search with synthetic events, continue with the [native event search setup](https://github.com/pratikyelwande/SIEM/blob/ai-siem-v3-expanded/docs/native.md#native-event-search) and [fixture replay](https://github.com/pratikyelwande/SIEM/blob/ai-siem-v3-expanded/docs/native.md#read-only-endpoint-and-replay). Set up those optional services separately; do not expose the development servers publicly.

## Documentation

| Guide | Where to start |
| --- | --- |
| Local setup, workspace UI, and verification | [Native Linux runbook](https://github.com/pratikyelwande/SIEM/blob/ai-siem-v3-expanded/docs/native.md) |
| HTTP API and data contracts | [API specification](https://github.com/pratikyelwande/SIEM/blob/ai-siem-v3-expanded/docs/architecture/api.yaml) |
| Model experiments and limitations | [ML runbook](https://github.com/pratikyelwande/SIEM/blob/ai-siem-v3-expanded/docs/ml/README.md) |
| Incident investigation and evidence | [AI Analyst guide](https://github.com/pratikyelwande/SIEM/blob/ai-siem-v3-expanded/docs/analyst.md) |
| Latest verified workspace milestone | [Phase 11 report](https://github.com/pratikyelwande/SIEM/blob/ai-siem-v3-expanded/docs/phase-reports/phase-11.md) |

## Project status

SIEM v3 is a development and evaluation project, not a production deployment guide. Start with synthetic telemetry and a disposable local workspace. Before collecting real telemetry, establish authorization, access controls, and retention rules.

## License

The project's original code is licensed under the [MIT License](LICENSE). Third-party dependencies and datasets remain subject to their own terms. See the [research data card](https://github.com/pratikyelwande/SIEM/blob/ai-siem-v3-expanded/docs/ml/data-card.md) for dataset attribution and use restrictions.
