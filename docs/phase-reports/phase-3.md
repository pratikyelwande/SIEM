# Phase 3 · Reproducible classical baselines

Branch ai-siem-v3-expanded, base 1a79c144b08b0bbcffd03d398c57b5a90b9ddac3. User authorized phases 3 and 4 in sequence. Existing uncommitted phases 0–2 remain in place. No migration, service, dashboard, agent or legacy edits required.

## Files and checks

Added ml/data.py, datasets/sources.json, common.py, baselines.py, configs/baselines.json, artifacts.py, evaluation.py, requirements.txt, tests/test_classical.py and research documentation under docs/ml. Source and model artifacts stay under the existing ignored .local directory. The first UCI legacy data URL returned HTTP 403. Used the scikit-learn mirror and verified the published SHA-256. The UCI catalog specifies CC BY 4.0. Loghub use is research/academic with its notice and citations. See the data card for split constraints and limitations.

From the repository root ran the following on Python 3.12.14, x86-64 Linux, one numerical thread, two CPU equivalents and 8 GiB memory quota.

- `python -m ml.data` produced fingerprint `3589cb150e82e45faf43377ec8496de7d433fd475a48a13fed0fab7b83e0f601`.
- `python -m ml.baselines` trained, persisted and reloaded all six references. Validation score parity passed before evaluating held-out samples. No pickle loading.
- `python -m pytest -q ml/tests` passed seven Phase 3 tests, including frozen sample isolation, chronological order, OOV handling, validation ties and tamper rejection. `ruff check ml` passed after formatting and making adjacent-pair iteration explicit.

## Classical model cards

The operating point maximizes validation macro F1 over all score cutoffs, breaking ties toward the highest. The majority reference always predicts the training majority. Positive scores are higher. Use average precision (AP) for ranking, especially with tied scores. Trapezoidal PR area is also recorded and can overstate constant baselines. All measurements, thresholds, per-class metrics, version digests and resource observations are in docs/ml/classical-v1.json. Latency is the p95 of 60 single-sample model calls after five warmups, excluding feature extraction and transport. Memory is cumulative peak RSS within the process. No deployment approval is implied.

| Model and use | Held-out macro F1 | AP | TP / FP / FN |
|---|---:|---:|---:|
| Majority, prevalence reference | 0.4973 | 0.0108 | 0 / 0 / 123 |
| Logistic regression, balanced linear classifier | 0.7220 | 0.3376 | 39 / 12 / 84 |
| Random Forest, 48 balanced trees | 0.9303 | 0.9363 | 100 / 9 / 23 |
| Smoothed unigram frequency, log reference | 0.4382 | 0.2008 | 0 / 0 / 11 |
| Smoothed first-order bigram, log sequence | 0.4477 | 0.2502 | 1 / 7 / 10 |
| Isolation Forest, 64 trees on window histograms | 0.6280 | 0.4573 | 3 / 2 / 8 |

Connection outputs are uncalibrated class scores. Log scores measure surprise or isolation. Mean next-event losses are 7.446 nats for frequency and 3.937 for bigram. Only 11 positive test windows are available. Keep the benchmark experimental. The approved next step is the Phase 4 comparison on this exact split.

A second independent acquisition with `python -m ml.data --source ../work/download-test --fetch --out ../work/reproduced` gave an identical split manifest. `python -m ml.baselines --dataset ../work/reproduced --out ../work/repeat-classic` matched all validation-selected thresholds and held-out metrics exactly. Archive bytes differed for the three scikit-learn models. Keep version pins specific to each run. See [the runbook](../ml/README.md) for portable commands.
