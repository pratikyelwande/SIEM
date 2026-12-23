# Local SIEM v3 setup and evaluation

The clean checkout started on `main` at `180926c`. The expanded branch already contained the Phase 0 audit, implementation and reports through Phase 11. `git diff --stat origin/ai-siem-v3-expanded..HEAD` showed README and logo changes only. After `git switch --track origin/ai-siem-v3-expanded`, setup used `d410b20a45d276d9e4851ddf95bdd24f62f9179b`. No application or schema edits, phase extension, live data migration or privileged network changes were needed.

## Scope and local controls

This is a single-user development environment on Linux Mint 22.3, with four logical CPUs and 15 GiB of RAM. PostgreSQL uses peer authentication through a private socket. The API, frontend, search and inference services bind to loopback. The minimal OpenSearch instance has no authentication. **Keep this installation limited to public research data and fixtures.** Other local processes can reach the search ports. No real endpoint logs, interface data or packet data were collected.

The following helpers are private to this checkout under ignored `.local/`. They assume the same filesystem paths and a running user systemd session. For another installation see the [native guide](../native.md), [benchmark runbook](../ml/README.md), [investigation setup](../analyst.md) and [managed training guide](../learning.md).

```sh
.local/siem status
.local/siem start
.local/siem stop
```

Open [the local console](http://127.0.0.1:5173/) in a browser on this machine. The owner-only login file is `.local/login.txt`. Keep it private and remove it after storing the credentials securely. The account has the workspace admin role. Open **Models & training** for the synthetic triage runs. The Overview active count reflects approved triage deployments only. Offline benchmark results live under `.local/{classical-v1,deep-v1,transformer-v1}/results.json`.

The launcher controls the SIEM processes for the current login session. It leaves the pre-existing Ollama service alone. No boot service, recurring feed sync or automatic model promotion was configured. Logs, the database, credentials, datasets and model artifacts are excluded from Git. Preserve the private storage before any cleanup or change of checkout.

## Setup and verification commands

From the repository root, with `umask 077`, the installation used CPython 3.12.3, the installed Node 26.13.0 and npm 11.20.0. The frontend runbook recommends Node 24. The existing lockfile was unchanged.

```sh
python3.12 -m venv .venv
python3.12 -m venv .local/ai-env
.venv/bin/python -m pip install -r services/django/requirements.txt -r python_agent/health-requirements.txt
.venv/bin/python -m pip install playwright ruff
.local/ai-env/bin/python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.9.1+cpu'
.local/ai-env/bin/python -m pip install -r services/ai/rag-requirements.txt
(cd frontend && npm ci --ignore-scripts --no-audit --no-fund)
(cd frontend && npm run test && npm run typecheck && npm run lint && npm run build)
```

All 16 frontend tests, typecheck and build passed. ESLint reported eight existing Fast Refresh warnings and no errors. Vite reported outdated Browserslist data.

The PostgreSQL binaries came from `apt-get download postgresql-16 postgresql-client-16 libpq5` in `.local/packages` and `dpkg-deb -x` into `.local/pg`. PostgreSQL 16.16 was initialized with `initdb -D "$PWD/.local/pgdata" -A peer --auth-host=reject --locale=C.UTF-8 -E UTF8 -L "$PWD/.local/pg/usr/share/postgresql/16"`. TCP is disabled. The application role owns only its new database. A separate test role has database creation permission. The management helper loads the private configuration and runs `.venv/bin/python services/django/manage.py`.

```sh
.local/manage check
.local/manage makemigrations --check --dry-run
.local/manage migrate --plan
.local/manage migrate --noinput
.local/manage migrate --check
.local/manage sync_advisories --source kev
.local/manage learning_demo
.local/manage grant_access "$EMAIL" "$WORKSPACE_NAME" admin
source .venv/bin/activate
source .local/db.env
source .local/django.env
unset SIEM_TRAINING_ROOT SIEM_TRAINING_PYTHON
(cd services/django && PGUSER=siem_test python manage.py test)
python -m unittest discover -s tests
```

Checks found no schema drift. All 27 planned migrations applied to the empty database. The test database was created and removed separately. All 64 Django tests and 28 agent tests passed. The public KEV mirror supplied 1,861 citations from the 18 December 2026 release. The user was registered through the CSRF-protected signup API before the membership grant. The demo command generates a new workspace each time, so omit it when restarting.

## Offline model training

The [data card](../ml/data-card.md) and `ml/datasets/sources.json` specify the sources, attribution, labels and limitations. KDD Cup 1999 uses the 10% sample and 56,962 distinct five-field signatures. The Loghub BGL 2k sample has 250 disjoint windows of eight events. Use BGL only for research or academic work and retain its license. All three source files matched the pinned SHA-256 digests. No other proposed research datasets are inputs to these trainers.

The following is the first-run sequence. Completed output directories are immutable. Use the alternate paths in the [ML runbook](../ml/README.md) to repeat it.

```sh
source .local/ai-env/bin/activate
source .local/ai.env
python -m pip check
python -m scripts.fetch_encoder
python -m ml.data --fetch
cmp .local/split-v1/split.json docs/ml/split-v1.json
python -m ml.baselines
python -m ml.deep
python -m ml.deep --transformer
python -m pytest -q ml/tests
```

The frozen split matched byte for byte. CPU training used seed 31415 and one numerical thread on an Intel Core i5-7200U. All ten artifacts reloaded. All 33 ML tests passed with two deprecation warnings from the Starlette test client. The following measurements come from the first run. HTTP p95 uses 20 timed loopback requests after four warmups per model.

| Benchmark | Model | Test macro F1 | Average precision | HTTP p95 ms |
|---|---|---:|---:|---:|
| KDD | Majority | 0.4973 | 0.0108 | 1.873 |
| KDD | Logistic regression | 0.7220 | 0.3376 | 1.934 |
| KDD | Random forest | 0.9303 | 0.9363 | 14.383 |
| KDD | MLP | 0.9084 | 0.8720 | 1.988 |
| BGL | Frequency | 0.4382 | 0.2008 | 3.856 |
| BGL | Bigram | 0.4477 | 0.2502 | 3.050 |
| BGL | Isolation forest | 0.6280 | 0.4573 | 16.357 |
| BGL | Autoencoder | 0.4382 | 0.1651 | 4.198 |
| BGL | LSTM | 0.5393 | 0.2949 | 2.555 |
| BGL | Transformer | 0.6894 | 0.4607 | 3.334 |

Three scikit-learn archives and four neural manifests had different hashes from the earlier machine. The local MLP had a small AP difference (0.871967 vs 0.871987). A separate repeat with unchanged configs verified all training, validation and test predictions exactly between local runs. All four neural loss files and manifests were byte-identical between these runs. All ten models reproduced the published validation and test confusion counts. Local service pins were recorded independently from the artifact directories. The local Transformer manifest is `9b792d9543fbcc60a60a5e603e81bd01adbcea0bc94b32d24b6e3163416f39ab`. This is a separate benchmark run. The Phase 5 historical pin and its regression script were left unchanged.

```sh
run=$(mktemp -d .local/repeat.XXXXXX)
python -m ml.data --out "$run/split-v1"
cmp "$run/split-v1/split.json" docs/ml/split-v1.json
python -m ml.baselines --dataset "$run/split-v1" --out "$run/classical-v1"
python -m ml.deep --dataset "$run/split-v1" --baselines "$run/classical-v1" --out "$run/deep-v1"
python -m ml.deep --transformer --dataset "$run/split-v1" --baselines "$run/classical-v1" --comparison "$run/deep-v1" --out "$run/transformer-v1"
PYTHONPATH=. python .local/compare.py
```

The local comparison helper reads the repeat directory recorded in `.local/repeat-path`. Peak training process memory was 377.2 MiB. The BGL Transformer identified six of 11 positive test windows and produced six false alerts. The sample contains only 50 test windows and 303 unknown tokens in 400 events. These results do not measure performance on the operator's network.

## Managed training results

The new database has no human-reviewed local incidents. The demo contains 100 generated examples. `.venv/bin/python .local/prepare-demo.py` used an authenticated session to enable manual evaluation only in the synthetic workspace and queue the five families. Each run used `.local/manage train_models` once. The worker reloaded each candidate and evaluated it on separate historical and recent partitions. Training used 48 rows, including 24 normal examples used for the autoencoder.

| Family | Holdout macro F1 | Recent macro F1 | Outcome |
|---|---:|---:|---|
| Logistic regression | 1.0000 | 1.0000 | Awaiting human approval |
| MLP | 1.0000 | 1.0000 | Awaiting human approval |
| Autoencoder | 1.0000 | 1.0000 | Awaiting human approval |
| LSTM | 0.3541 | 0.4792 | Rejected on F1, recall and false-positive rate |
| Transformer | 0.2500 | 0.2857 | Rejected on F1 and false-positive rate |

These easily separable examples test workflow mechanics. No candidate was promoted. Local operational training requires at least 80 eligible reviewed cases, sufficient support in each partition and separately curated normal windows for the autoencoder. See [managed training](../learning.md) for all eligibility and release requirements.

## Search, inference and browser checks

The official `opensearch-min-2.19.3-linux-x64.tar.gz` passed `sha512sum -c opensearch-min-2.19.3-linux-x64.tar.gz.sha512` in `.local/packages`. The local search installer configured the bundled runtime with a 384 MiB heap, single-node discovery, automatic index creation disabled and loopback ports 19200 and 19300. Both event and flow mapping checks passed. The empty flow index is intentional.

The existing loopback Ollama service received `ollama pull qwen2.5:0.5b`. Both the registry manifest and local tag matched the [reviewed digest](../analyst.md). A connection reset interrupted the first MiniLM download. Retrying the missing files and running `python -m scripts.fetch_encoder` verified all ten files, including the safetensors weights. Both models are pretrained. Inference uses the local models only.

The setup used these checks in addition to the standard suites. The private helpers expect the generated credentials and fixture workspace. Replay and training are one-time setup actions. Repeating an investigation adds a new review record.

```sh
.venv/bin/ruff check services ml python_agent scripts tests
.venv/bin/ruff format --check services ml python_agent scripts tests
.local/manage bootstrap_events
.local/manage bootstrap_flows
.venv/bin/python .local/replay-bgl.py
.local/manage index_events
.local/manage score_events
.local/manage ingest_knowledge --workspace-id 1
source .local/ai.env
source .local/token.env
source .local/pins.env
.local/ai-env/bin/python -m services.ai.smoke
.venv/bin/python .local/check-browser.py all
.venv/bin/python .local/verify.py
.venv/bin/python .local/guard-check.py
source .local/db.env
source .local/django.env
PYTHONPATH="$PWD/.venv/lib/python3.12/site-packages" SIEM_DISPOSABLE_TEST=yes .local/ai-env/bin/python -m scripts.evaluate_rag --workspace-id 1 --generation
```

- Ruff passed and 140 files met the formatting checks. Both virtual environments passed `python -m pip check`.
- The registered fixture agent sent seven authentication events, followed by 400 redacted held-out BGL records using the repository's benchmark helper. Indexing ran once for the rule fixture and four times for the 400-record batch. All 407 were indexed. All 52 scoring jobs completed. The 12 benchmark alerts and two authentication rule alerts linked to ordered evidence across 13 incidents. No continuous host collector is running.
- The authenticated inference smoke check verified ten local benchmark pins, response scores, rejection of wrong versions, unauthenticated requests and malformed input. The browser check used Playwright with the installed Brave Chromium executable. Login, Overview, keyboard controls, mobile layout, simulated outage recovery, audit, the five training results, event search, scoring, cited evidence and logout passed.
- Publication activated seven workspace-scoped knowledge sections. The small 14-question evaluation gave BM25 top-1 recall of 14/14 and hybrid top-1 recall of 13/14. Both reached 14/14 at rank three. Hybrid MRR was 0.9643 and retrieval p95 was 26.8 ms. **The generator alone claimed support in both no-context controls.** Keep the application checks enabled. The actual investigation service abstained with no candidate sources. Django abstained on an unsupported attribution question. The reviewed SSH and BGL fixture questions returned findings with event and document citations.
- After `.local/siem stop` and `.local/siem start`, all eight processes returned. Browser login and logout, database checks, event counts, incident evidence, training history, model smoke tests and knowledge publication passed again. The three search indices reported green health.

The next operational decision is whether to prepare an authenticated TLS search deployment with explicit retention, access and backup controls for authorized telemetry. The present fixture setup provides no live monitoring or field accuracy estimates. No network configuration changes, scheduled training, external AI provider, merge or push were involved.
