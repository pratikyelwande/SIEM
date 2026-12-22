# Phase 4 · Neural detectors and private scoring

Local branch ai-siem-v3-expanded at 1a79c144b08b0bbcffd03d398c57b5a90b9ddac3, following Phase 3 on the same uncommitted checkout. No data migration, external provider, trained-model promotion, commit, push or merge. Phase 5 has not started.

## Deliverables

- ml/networks.py, ml/deep.py, configs/deep.json and deep-requirements.txt implement seeded CPU PyTorch training. Shared feature, artifact and evaluation modules enforce the schema, verify exact bytes and compare reloaded validation scores. Checkpoints use safetensors.
- services/ai/ contains typed contracts, a loopback FastAPI service, dependency pins and a live HTTP smoke client. It serves only explicitly pinned artifacts and exposes no training or model mutation routes. No dashboard or Django integration is implied.
- ml/tests/test_deep.py covers causal prediction, matching splits, normal-only fitting, deterministic checkpoints, score parity, bad schemas, artifact integrity and unavailable service paths.
- [Runbook and curves](../ml/README.md), [data card](../ml/data-card.md), [metrics and configuration](../ml/deep-v1.json), [HTTP sample](../ml/http-v1.json). Checkpoints, secret keys and raw datasets remain outside version control.

## Neural model cards

Each experiment used the fixed Phase 3 test population. Seed 31415, AdamW, gradient norm cap 1, one CPU thread and minimum validation loss checkpoint selection. Score cutoffs maximize validation macro F1 before final test scoring. Macro F1 averages both classes. AP is positive-class average precision. The timing column excludes HTTP and feature extraction.

| Model | Selected epoch | Macro F1 | AP | TP / FP / FN | Fit s | p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| MLP | 14 / 24 | 0.9084 | 0.8720 | 104 / 27 / 19 | 8.528 | 0.347 |
| Autoencoder | 19 / 45 | 0.4382 | 0.1651 | 0 / 0 / 11 | 0.638 | 1.126 |
| LSTM | 3 / 30 | 0.5393 | 0.2949 | 2 / 4 / 9 | 0.943 | 0.998 |

**MLP.** A 17→48→24→2 ReLU network with 2,090 parameters uses training-class-weighted cross entropy. Its positive-class softmax is uncalibrated. On 11,435 distinct connection signatures it found four more attacks than Random Forest but made 18 extra false positives. Random Forest still leads this split (0.9303 macro F1) and logistic regression reached 0.7220. This gives no evidence of transfer to modern endpoint logs.

**Autoencoder.** A 4,744-parameter dense encoder and decoder with width 32 and bottleneck 8 minimizes MSE on normalized template histograms from untagged windows only. Mean squared reconstruction error is an anomaly score. The selected cutoff missed all 11 positives. Isolation Forest found three at two false positives and achieved 0.6280 macro F1. Do not enable this autoencoder for analyst alerts.

**LSTM.** A 16-dimensional embedding and 32 hidden units with a vocabulary projection total 9,536 parameters. The unidirectional model predicts the next token using only its prefix. Train and validation loss use untagged windows. Scoring averages seven next-token negative log likelihoods per completed window. Mean held-out loss was 4.081 nats versus 3.937 for the bigram and 7.446 for unigram frequency. Its thresholded macro F1 exceeded the bigram's 0.4477, but its predictive loss was higher. Training loss kept falling while validation loss rose after epoch three. The median sampled delay for just two detected windows was 148,172.5 seconds. Gaps in the sparse sample prevent a field latency interpretation.

Peak process RSS reached 411.9 MiB for the neural run and 350.8 MiB for the classical run. Latency measurements are short development samples. The two log models face 303 previously unseen tokens out of 400 test observations. Reported alert scores should remain experimental. No automated response or model promotion occurred.

## Reproduction and checks

Commands run from the repo root in an isolated Python 3.12 environment with existing scientific packages, CPU PyTorch 2.9.1 and pinned requirements. See the [runbook](../ml/README.md) for installation and portable commands.

- `python -m ml.deep` trained all three models, emitted CSV loss histories, persisted the best state and checked reload parity. `python -m ml.deep --dataset ../work/reproduced --baselines ../work/repeat-classic --out ../work/repeat-deep` reproduced all three loss histories and neural checkpoint digests byte for byte. Both complete runs had identical test metrics and thresholds for all nine models.
- `python -m services.ai` with the nine local experiment digests and an ephemeral internal token, then `python -m services.ai.smoke` tested real HTTP scoring on 127.0.0.1:8010. Each selected model was scored 24 times including four warmups. Wrong tokens, versions and schemas were rejected. The process was stopped after verification. This is an isolated test, not a deployment.
- `python -m pytest -q ml/tests` passed 17 tests including actual split isolation, same-width feature-order mismatch, invalid or missing credentials, failure responses, tampering and causal prediction. Starlette emitted one warning about the current httpx test adapter. `ruff check ml services/ai`, `ruff format --check ml services/ai` and `git diff --check` passed.
- Earlier module checks passed. From services/django ran `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py migrate --check` and `python manage.py test` (8 passed) on the disposable PostgreSQL cluster, stopped afterward. Root `python -m unittest discover -s tests` passed 5 agent tests. From frontend, `npm test` passed 3 tests and `npm run typecheck`, `npm run lint`, `npm run build` passed. Eight earlier lint warnings and the browser data age warning remain.
- Phase 3 and Phase 4 change only ml/, services/ai/, docs/ml/ and their phase reports. The pre-existing working files were checked by SHA-256. Readiness for live deployment, continuous-host false alarm rates, sustained service load, real endpoint performance and retraining were not tested.

## Next review

Keep the current artifacts for comparison. No model meets a defined production acceptance standard. After approval, Phase 5 would compare the small Transformer on causal windows against the frozen sequence references. A representative, authorized and independently held-out sequence corpus would make the evaluation more informative.
