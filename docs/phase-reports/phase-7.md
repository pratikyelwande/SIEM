# Phase 7 · Cited incident investigation

Completed locally on `ai-siem-v3-expanded` from clean commit `e6d0cf445436850021c00080aadd93849af91821`. GitHub matched that base at the start. Work stopped at the Phase 7 gate. No live data migration, paid provider, network configuration, automatic remediation, training, promotion or legacy startup was performed.

## Result

A local analyst can select one incident or alert, ask about the observed pattern, inspect the exact scored events and a cited reference, and return to incident review. Questions and outcomes are persisted. The model selects approved statements through structured JSON. It cannot invent a new diagnosis, look up arbitrary cases, call a tool or execute the suggested review step. See the [setup and recovery guide](../analyst.md) and [public API contract](../architecture/api.yaml).

The CPU demo replayed the held-out Blue Gene/L window data through the Python agent, Django, PostgreSQL, OpenSearch, the Phase 5 Transformer, correlation, private retrieval, local Ollama generation and the existing analyst review UI. Authentication observations still use the separate rule. The benchmark does not validate an intrusion classifier for Linux hosts.

| Demo check | Observation |
|---|---|
| Repeated receipt and scoring | 818 submissions, 409 distinct events, 52 completed jobs, 14 alerts and 13 incidents per replay |
| BGL report | Eight scoped events, mean surprise 4.1290 above 3.7499, RUNBOOK-BGL §1, saved history and exact evidence link verified |
| Synthetic SSH report | Three scoped failures, RUNBOOK-SSH §1, possible client retry and a check for later successes |
| Unsupported attribution | The analyst abstained when asked who caused the login incident |
| Ollama stopped | Evidence-only status, no generated hypothesis, source and eight event links available after reload |
| Access and display | A second user received 404 for each workspace before a grant. After each grant, the corresponding history and 390-pixel layout passed browser checks |

Both generated reports resolved E1 and K1 to their expected alert windows and approved sections. All four references were valid. Reviewing the two summaries against the underlying jobs found no unsupported factual claims. Possible explanations are explicitly uncertain and limited to reviewed options. These two cases do not estimate field accuracy.

## Evaluation

The [measured results](../ml/rag-v1.json) use a hand-curated development set of 14 questions and seven approved sections. Each question has one expected section. The evaluation searches the full authorized snapshot. Deployed investigations additionally restrict the candidate set by detector. The minimum OpenSearch build has no vector plugin. OpenSearch stores normalized 384-dimensional MiniLM vectors and ranks lexical matches. FastAPI computes exact cosine similarity over the bounded authorized set and combines ranks with reciprocal rank fusion at k=60. It abstains if the selected section has cosine similarity below 0.20. This is an initial engineering threshold.

| Retriever | Recall@1 | Recall@3 | MRR |
|---|---:|---:|---:|
| BM25 | 1.000 | 1.000 | 1.000 |
| BM25 plus dense | 0.929 | 1.000 | 0.964 |

The hybrid method placed the OpenSSH CVE question second. This small set favors lexical overlap. There is no evidence here that the hybrid method improves accuracy. Evaluate on independent paraphrases, unrelated queries and more approved material before changing weights or thresholds.

In a separate paired test the same quantized model judged whether context supported each of two questions. It indicated support twice with evidence, and once incorrectly without evidence. This controlled output test measures the support decision alone. The application always requires complete authorized evidence before requesting a finding. Missing context, injected instructions, altered indexed content, incorrect references and invented text were tested separately. Never rely on an LLM to police its own scope.

The test used two CPUs and an 8 GiB cgroup limit. Warm retrieval p95 was 128.6 ms over 14 requests including OpenSearch, embedding and ranking. The two local report generations took 7.85 s and 5.45 s according to Ollama. There are too few full reports for a meaningful generation p95. Observed peak resident memory was about 652 MiB for the runner, 486 MiB for FastAPI and 617 MiB for OpenSearch. These are separate process high-water marks. Evaluator peak was 59.2 MiB.

## Failures and recovery

- An initial API test called the HTTP client header update method incorrectly. Switching to header assignment fixed the test. The private API still requires authentication.
- The first local model process was started before its optimized libraries were available. Requests timed out, including a subsequent longer-deadline probe. A simultaneous publication attempt failed while the analyst slot was busy. The worker preserved existing pins. Restarting Ollama with the verified CPU libraries loaded AVX2. Publication and the browser demo passed when run sequentially. The final model contract uses short, request-specific statement IDs and bounded deadlines. The smoke test also deliberately withholds the scoring credential before restoring it to verify the existing recovery path.
- The runtime used Ollama v0.6.8 with Qwen2.5 0.5B Q4_K_M on loopback. The model manifest and all blobs were checked. Pinned MiniLM files were verified before loading. Neither model is committed. A clean machine needs the local artifacts and private service configuration for the full demo.

## Commands and checks

From the root using the environments in the [guide](../analyst.md), with Django on loopback port 18000 because the default port was occupied, the following ran against disposable stores.

- `python services/django/manage.py migrate --noinput` on an empty database and `python services/django/manage.py bootstrap_events` succeeded. In `services/django`, `python manage.py check`, `python manage.py migrate --check` and `python manage.py makemigrations --check --dry-run` passed. `python manage.py test` passed 23 tests.
- `python -m pytest -q ml/tests` passed 25 tests with the existing Starlette test-client warning. `python -m unittest discover -s tests` passed six collector tests. `ruff check services/ai services/django ml tests scripts python_agent` and the corresponding `ruff format --check` passed.
- In `frontend`, `npm test` passed five contracts. `npm run typecheck`, `npm run lint` and `npm run build` passed with eight existing lint warnings and a stale browser data warning. The OpenAPI document parsed and local references resolved.
- `python -m scripts.fetch_encoder` verified the existing ten files. `python services/django/manage.py ingest_knowledge --workspace-id 1` published the seven reviewed sections. Additional snapshots were created for the browser test workspaces.
- `SIEM_DISPOSABLE_TEST=yes SIEM_INCIDENT_TEST=yes SIEM_ANALYST_TEST=yes python scripts/smoke_replay.py` passed using the Playwright interpreter with Django's Python on PATH. The same command with `SIEM_ANALYST_TEST=offline` passed with Ollama stopped. A supplemental headless Chromium run checked saved findings, reviewed choices and outage history after the final display changes.
- `SIEM_DISPOSABLE_TEST=yes python -m scripts.evaluate_rag --workspace-id 3 --generation` ran on the disposable browser workspace. The report JSON contains no raw events, questions, account details or model weights.

## Files and next decision

- New Django package `services/django/knowledge/` contains the initial collection and investigation migration, catalog, publication command, scoped retrieval, validation, views and tests. Existing files changed in `config/{settings,urls}.py`, `detection/scoring.py` and `telemetry/search.py`. The knowledge index uses `infra/opensearch/knowledge-v1.json`.
- FastAPI changes live in `services/ai/{app,retrieval,investigation}.py`, `minilm.json` and `rag-requirements.txt`. Tests and integration helpers are `ml/tests/test_rag.py`, `scripts/{fetch_encoder,evaluate_rag,incident_replay}.py`.
- React changes cover `frontend/src/App.tsx`, `components/layouts/AppLayout.tsx`, `lib/api.ts`, `pages/{Analyst,Review}.tsx` and `frontend/tests/auth.test.mjs`. Documentation includes the branch README, native and analyst guides, OpenAPI, metrics and this report.

Review the small catalog, threshold, data retention and resource budgets before any wider deployment. No load, disaster recovery or production security review is claimed. After approval the next planned phase is network visibility using authorized fixtures. The unified dashboard remains in Phase 11.
