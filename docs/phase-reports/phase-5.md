# Phase 5 · Causal Transformer

Branch ai-siem-v3-expanded. Base 394fc6c38aa9dc16d4cb47e6d4f593f89f11c358 preserves the earlier phases. Both Phase 5 and Phase 6 were requested, followed by a GitHub push to this branch.

## Model card

Two independently initialized pre-normalized attention blocks, four heads, width 128, feed-forward width 256, learned positions up to 64, GELU, dropout 0.1 and AdamW. The encoder uses eight-event windows to keep the Phase 4 population and LSTM comparison identical. Inputs at positions 1–7 predict positions 2–8. Strict future masking and right-padding masks prevent looking ahead. Padding targets are excluded from the mean negative log likelihood. Empty targets fail. Unseen templates map to UNK. No event tags, future windows or detection labels are features.

The [frozen split](../ml/data-card.md) gives 129 untagged training windows, 39 untagged validation windows for checkpoint selection, all 50 validation windows for threshold selection and 50 held-out windows. The best validation loss was 3.598 nats at epoch 2 of 20. Flag when mean surprise reaches 3.74990344 nats. This score is not a probability.

| Model | Mean test NLL | Macro F1 | AP | TP / FP / FN | Median sampled delay |
|---|---:|---:|---:|---|---:|
| Bigram | 3.937 | 0.448 | 0.250 | 1 / 7 / 10 | 26,089 s |
| LSTM | 4.081 | 0.539 | 0.295 | 2 / 4 / 9 | 148,172.5 s |
| Transformer | 3.546 | 0.689 | 0.461 | 6 / 6 / 5 | 138,528.5 s |

The decision occurs when the eighth event arrives. Delay measures the time between the first tagged event and window close for true positives. Sparse sampling across nodes dominates this delay. This is a Blue Gene/L system-alert benchmark with 303 unknown tokens in 400 held-out events and only 11 positive windows. It cannot establish intrusion performance on Linux authentication events. The four additional positives over the LSTM cost two more false positives. No automatic promotion.

## Implementation and verification

Changed ml/networks.py, ml/deep.py, ml/artifacts.py, ml/configs/transformer.json, ml/tests/test_deep.py, services/ai/app.py and docs/ml. No schema migration. Full class metrics and resource measurements are in [transformer-v1.json](../ml/transformer-v1.json). CPU fit 6.51 s, peak process 393.3 MiB and model-only p95 6.19 ms in this run.

- `python -m ml.deep --transformer` verified the classical and LSTM split fingerprint, trained the network and reloaded safetensors. Repeating with `--out ../work/phase5-repeat` yielded byte-identical weights and loss CSV via cmp.
- `python -m pytest -q ml/tests` tested prefix invariance, right padding through capacity, invalid lengths, unknowns, normal-only fitting, artifact reload and private HTTP contracts. The initial run rejected two padding-only test inputs. The fit-isolation test now perturbs held-out positives with valid tokens. Empty sequences remain rejected. All 19 tests passed on rerun, with one Starlette test-client deprecation warning.
- `ruff check ml services/ai` and `git diff --check` check source integrity. Next authorized step is the durable detection and incident workflow.
