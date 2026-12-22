# Phase 10 · Continuous learning

Work began on the clean `ai-siem-v3-expanded` branch at `d6956c916a5ede97736d0d93c8bd5bb2b55ee469`. The [operator guide](../learning.md) covers setup, the data and model card, a disposable replay, release gates and recovery.

## Outcome

**The controlled training and release workflow passed a synthetic end-to-end exercise.** In a disposable workspace, a human approval simulation selected a candidate, a second run compared both versions on identical evaluation samples, and a second simulated approval activated the challenger. Rollback restored the first version. An independent restart of FastAPI reproduced its earlier score. No operational model was deployed. No real incident dataset or private laptop was available for measuring effectiveness.

The initial task is reviewed incident triage. Existing benchmark detectors retain their original feature definitions and version pins. Administrator authorization and appropriate rights to use workspace data are prerequisites. Training is disabled by default. Only the operator can create an isolated synthetic workspace. Synthetic models cannot score real incidents. Public advisory records, model predictions, AI-generated answers, raw messages and Phase 9 fixtures do not become labels.

## Implementation

- Django reuses the existing incident feedback and alert evidence. A separate approval designates normal training windows for the autoencoder. The worker checks scope, provenance, resolution, consensus, timestamps and evidence overlap. It records exclusions and skip reasons.
- PostgreSQL stores policies, schedule, attempts, snapshots, drift reports, model cards, evaluations, approvals, prediction monitoring and deployment history. The single worker uses database and file locks, bounded retries, recovery, cancellation and process limits. Snapshots and fixed-architecture model weights are owner-only, checksum-verified JSON files outside Git.
- A user-selected schedule or manual request can prepare a candidate. Fixed historical evidence and a fresh time partition gate each release. Threshold selection uses separate tuning rows. Each comparison includes per-class metrics, host groups, false alerts per observed day, p95 inference time, and a shared set of evaluation samples. The training card reports measured loss, CPU time, wall time and peak resident memory.
- Admin promotion revalidates the current reviews, checksums, generation, compatible features and private scoring response before switching the active version. Rollback verifies the predecessor. A failed check keeps the current model in place. The frontend exposes training policies, run and release histories, comparisons, monitoring, incident scoring and curation. Analysts cannot deploy models.
- Knowledge ingestion verifies existing pinned sections and re-embeds only missing or changed content from the approved catalog. No LLM fine-tuning or external model provider is involved.

## Measured results

The CPU experiment below used 100 deliberately separable synthetic examples with seed 31415. The same process exercised the five adapters. RSS is the process high-water mark at each measurement. These numbers test reproducibility and release policy only. They cannot establish real-world detection accuracy.

| Family | Fixed macro F1 | Fresh macro F1 | Fit and evaluation seconds | CPU seconds | Peak MiB | Decision |
|---|---:|---:|---:|---:|---:|---|
| Logistic regression | 1.000 | 1.000 | 0.076 | 0.059 | 298.2 | Passed |
| MLP | 1.000 | 1.000 | 2.651 | 2.510 | 359.4 | Passed |
| Autoencoder | 1.000 | 1.000 | 0.050 | 0.049 | 360.3 | Passed |
| LSTM | 0.354 | 0.479 | 0.289 | 0.274 | 373.8 | Rejected |
| Transformer | 0.250 | 0.286 | 0.396 | 0.390 | 377.2 | Rejected |

The sequence models failed the F1 and false-positive gates. The LSTM also missed the recall floor. These results were retained without lowering the gates. The demo uses no external data, paid API, OpenSearch or LLM process.

A separate browser exercise used two fresh worker processes and a local private scoring service. The second dataset added 20 later examples to the first 100. The historical 15-row holdout stayed frozen. Worker wall time includes interpreter startup and library imports. The CPU column covers fitting and evaluation only.

| Logistic version prefix | Rows fit | Loss | Threshold | Worker wall seconds | CPU seconds | Peak MiB | Fresh p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| `677aea840087` | 48 | 0.04203 | 0.47047 | 16.43 | 0.044 | 299.8 | 0.602 |
| `8bedf4228bd7` | 63 | 0.03455 | 0.47747 | 11.59 | 0.039 | 299.9 | 0.109 |

The second approval changed the active pin. The next rollback restored `677aea840087` at deployment generation 3. The fixed check scored 0.0671606064 both before and after process restart. The first HTTP check after the scoring dependency fix took 125 ms including transport and artifact reload. The warm p95 gate measures only sample transformation and prediction.

## Verification

Run from the repository root unless otherwise specified. The native test stack used disposable database `siem_phase10`, PostgreSQL on a private Unix socket, Django on loopback port 18010, Vite on 5173, private FastAPI on 8010, and headless Chromium. No operational database was migrated.

| Check | Outcome |
|---|---|
| In `services/django`, `python manage.py makemigrations learning` and `python manage.py migrate --noinput` | Created and applied the initial learning migration |
| In `services/django`, `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py migrate --check` | Passed, no drift or pending migrations |
| In `services/django`, `python manage.py test --noinput` | 61 passed, including recovery, concurrency, missing labels, review conflicts, administrator checks, rejection, failure isolation, drift, cancellation, promotion, rollback and incremental retrieval refresh |
| `python -m unittest discover -s tests` | 28 passed |
| In the CPU model environment, `python -m pytest -q ml/tests` | 33 passed, one existing Starlette test client deprecation warning |
| In `frontend`, `npm test`, `npm run typecheck`, `npm run lint`, `npm run build` | 14 passed, typecheck and production build passed. Eight existing React Fast Refresh warnings and an old Browserslist data warning remain |
| `ruff check services/django python_agent scripts tests ml services/ai` and `ruff format --check services/django python_agent scripts tests ml services/ai` | Passed, 137 files checked for formatting |
| `SIEM_DISPOSABLE_TEST=yes python scripts/learning_replay.py` | Browser verified two versions, private scores after reload, rollback, 390-pixel layout and restricted analyst controls |
| `python services/django/manage.py learning_demo`, `python services/django/manage.py train_models`, and demo extension in the browser exercise | Real CPU child processes wrote immutable snapshots and model artifacts. The worker did not deploy them |
| Temporary local checks against the OpenAPI document and the persisted deployment | All local references resolved, eight payloads validated, and the previous score survived a private inference process restart |
| `git diff --check` and `git diff --cached --check` | Passed |

The four test suites total **136 passing tests**. The browser and restart checks are additional. The first browser selector matched explanatory text before the job appeared. The test now waits for the run heading. The first typecheck found an unsupported string method, replaced with a compatible expression. Ruff identified a route formatting issue, now fixed. The first restart check returned HTTP 504 while scoring imported training code. The scorer now loads only shared inference definitions before serving requests, with the original five-second deadline intact. A regression test explicitly makes the trainer module unavailable during inference.

## Files

| Area | Paths |
|---|---|
| Training and inference | `ml/continuous.py`, `ml/triage.py`, `ml/triage_model.py`, `ml/tests/test_continuous.py`, `services/ai/app.py`, `services/ai/managed.py` |
| New Django app | `services/django/learning/` including package markers, `models.py`, `migrations/0001_initial.py`, `data.py`, `worker.py`, `urls.py`, `views.py`, `tests.py`, and the `train_models` and `learning_demo` management commands |
| Existing Django code | `services/django/config/settings.py`, `config/urls.py`, `detection/scoring.py`, `knowledge/library.py`, `knowledge/test_refresh.py` under the Django project |
| Browser | `frontend/src/App.tsx`, `frontend/src/components/layouts/AppLayout.tsx`, `frontend/src/lib/api.ts`, `frontend/src/pages/Models.tsx`, `frontend/src/pages/Review.tsx`, `frontend/tests/learning.test.mjs`, `scripts/learning_replay.py` |
| Documentation | `README.md`, `docs/architecture/api.yaml`, `docs/native.md`, `docs/advisories.md`, `docs/learning.md`, this report |

## Limits and next decision

The initial local policy requires 80 reviewed incidents, 16 fresh examples per later evaluation, and verified class coverage. These defaults, release thresholds, retention, process budgets and the single-host temporal split need operator review before operational use. The worker will skip an insufficient or unsupported cohort. There is no evidence yet of accuracy on this laptop, unseen hosts or a production network. The incremental knowledge test used deterministic substitutes for OpenSearch and the embedding service. No paid provider, real customer workspace or physical router was used. The earlier physical network validation gate remains open.

Review this phase before starting Phase 11, unified UI and hardening. No Phase 11 or optional Phase 12 work was started.
