# Managed incident triage

This module learns from **previously alerted incidents**. The question it can help answer is which alerts resemble cases that reviewers confirmed. It cannot measure missed attacks across the whole network. A high score never marks an incident confirmed, changes defenses or authorizes an action.

One Linux computer is sufficient. Start with logistic regression and one worker. The 16 GB laptop can run the synthetic exercise without another server, OpenSearch, an LLM, a router login or any paid provider. The regular telemetry path still uses OpenSearch to index events. On a small CPU, run indexing and LLM work separately from model experiments.

## Native setup

1. Use the expanded branch, Python 3.12, [Django and PostgreSQL](native.md) and the [CPU model environment](ml/README.md#native-linux-setup). Install the existing `services/ai/requirements.txt` dependencies there. The trainer uses the same interpreter. The Django environment stays lightweight.
2. From the repository root in the Django environment, set a private artifact directory and an absolute path to the model interpreter. Use the same paths across restarts. Keep the directory outside Git on a local filesystem. Run all three processes as the same non-root user with restrictive permissions.

```sh
umask 077
mkdir -p .local/managed
export SIEM_TRAINING_ROOT="$PWD/.local/managed"
export SIEM_TRAINING_PYTHON="$PWD/.local/ai-env/bin/python"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
python services/django/manage.py migrate --noinput
```

3. Configure the same private `SIEM_INFERENCE_TOKEN` in Django and FastAPI using the [existing secret setup](native.md). Never place its value in a browser, Git or command argument. Keep PostgreSQL credentials in the Django and worker environments only. Launch each process from the repository root with the appropriate environment. Each command runs in its own terminal. The worker can run once by omitting `--watch`.

```sh
"$SIEM_TRAINING_PYTHON" -m services.ai
python services/django/manage.py runserver 127.0.0.1:8000
python services/django/manage.py train_models --watch
```

4. Start Vite as in the native guide. Open **Models** and select a workspace and family. Training starts disabled. The family selection controls only that workspace's incident triage model. Existing flow and BGL benchmark pins, detection rules and model versions remain independent. FastAPI's legacy `/ready` response describes the static benchmark pins. Verify a managed deployment with **Test active model**.

## Try a simulation first

Use a disposable local database. Sign up through the normal UI. Run `python services/django/manage.py learning_demo` once. It creates a separate synthetic workspace with 100 generated examples and prints its ID, name and size. Grant the test account admin access to that new workspace with `python services/django/manage.py grant_access "$EMAIL" "$WORKSPACE_NAME" admin`. Sign in again.

1. Select the **Synthetic** workspace and **Logistic regression**. Enable training, choose zero hours for manual checks and save. Review the scope before confirming.
2. Select **Queue evaluation**. If no worker is watching, run `python services/django/manage.py train_models`. It handles one due or queued job. The dashboard refreshes every six seconds. A passing result is a candidate only.
3. Inspect the manifest, split sizes, drift, loss and metrics. Confirm the workspace, family and version before choosing **Approve candidate**. After a successful private reload check, Django records the promotion. Test the active model and reload the page.
4. Run `python services/django/manage.py learning_demo --extend "$WORKSPACE_ID"` to append 20 generated examples to this demo. Repeat the evaluation. Check the two models against the same held-out rows. Approve the second passing model, test it, then choose **Roll back**. Check that the original version and its score return. Rolling back the first deployment removes its active pin.
5. For a scripted replay, use an otherwise empty disposable database and store, Vite at port 5173, Django, private inference, Playwright and Chromium. Stop competing training workers. Run `SIEM_DISPOSABLE_TEST=yes python scripts/learning_replay.py` with a Playwright interpreter and the Django interpreter first on the child process PATH. The script creates a new synthetic workspace, automates confirmations there, and leaves its test records in the disposable database.

Synthetic data deliberately separates classes. The simple fixture tests workflow mechanics. Never report these scores as measured security accuracy. Demo workspaces cannot score actual incidents. Public CVEs, benchmark examples and Phase 9 identity fixtures never enter the local review pipeline.

## Local data and feedback

An admin must have permission to process the selected workspace's telemetry and feedback before enabling training. Keep it disabled if source provenance, licensing or retention requirements are uncertain.

- Review incidents using **Incidents → Assessment**. The existing feedback activity records the actor and links to alert evidence through the incident. The trainer requires a resolved case with a consistent confirmed or false-positive decision recorded after the latest alert. Expected changes and insufficient evidence are separate outcomes. Both stay out of training along with conflicting, stale, missing, unreviewed and fixture cases. Reopening or changing the reviews invalidates the previous training evidence.
- Only indexed Linux authentication failures from `linux-file-2` and network observations from `network-v1` for the same enrolled agent can qualify. Each snapshot covers at most 2,000 incidents. The worker excludes windows exceeding 32 alerts or 128 activity records, unsupported sources, malformed identities and later incidents sharing evidence. Exclusion counts are visible. Fix evidence quality in the source workflow. Never replace missing labels with model output.
- A false positive alone does not mean the underlying activity was normal. For autoencoder training an administrator must independently inspect the full window and choose **Mark window normal** under **Model triage**. Changed evidence or feedback invalidates that designation. **Withdraw normal review** removes eligibility for future training. A previously deployed version stays pinned until an explicit rollback.
- Use **Score incident** for a read-only assessment of the current window. Partial incidents can change as evidence arrives. The server supplies the features and pins the approved model. A fixed synthetic check is available independently from **Models**. A failure is recorded as unavailable. Recent monitoring distinguishes test probes from incident requests.
- The [review preparation page](advisories.md) counts preliminary reviews. The worker applies additional provenance, evidence, split and freshness checks. A single laptop may need substantial time to accumulate a defensible local dataset. Leave the model undeployed if appropriate.

## Data and model card

`incident-window-v1` uses the number of alerts, distinct evidence count and elapsed seconds in one UTC half-hour incident. Sequence models use fixed source, start, inter-alert delay and end tokens with right padding and causal prediction. No raw messages, addresses, packet bodies, notes, LLM outputs, detector scores, device IDs or reviewer identities appear in the learned features. Snapshot metadata includes pseudonymous host groups and evidence fingerprints for checks. Treat these files as sensitive.

| Family | Objective and eligible training subset |
|---|---|
| Logistic regression | Verified binary labels, log loss, standardized training features |
| MLP | Verified binary labels, cross entropy |
| Autoencoder | Reconstruction error on explicitly curated normal windows |
| LSTM and Transformer | Self-supervised next-token loss on quality-filtered incident sequences, evaluated separately against reviewed labels |

The last three families produce anomaly scores. Supervised scores reflect this selected review population. Neither is an attack probability for arbitrary network traffic.

The versioned defaults are in `ml/triage.py`. They are initial engineering thresholds, subject to review before operational deployment. A run needs 80 eligible cases, at least 16 fresh cases, both classes with at least three cases each in every partition, at least 24 training rows and ten rows per evaluation or tuning partition. The autoencoder additionally requires 16 curated normal training rows. Each partition supports up to 64 host groups. The following time-only partition applies to the synthetic demo.

`time-frozen-v1` holds together simultaneous buckets. It reserves a historical block from the 50th to the 65th percentile on first evaluation. The exact evidence keys are then frozen for that family. Changed or missing fixed evidence blocks the next run. The newest fifth, with a minimum of 16 rows, is limited to times later than the last completed evaluation. Of the remaining earlier rows, the first three quarters train the model and the rest tune its threshold for macro F1. Fitting uses only training rows. Earlier fresh windows may enter later training. The fixed holdout never does. Repeated comparisons against that holdout can still bias human model selection.

Local training uses `time-host-frozen-v2`. The first run reserves the first third of the pseudonymous host groups in the historical block in sorted order, with a minimum of one. Subsequent runs retain the frozen evidence and its hosts. Only earlier samples from other hosts can enter training and tuning. The held-out hosts supply historical and later validation examples. A one-host workspace, changed historical evidence or inadequate class support stops evaluation. This conservative design can leave very few usable rows. In particular, new evidence after the fixed holdout can update validation but cannot expand the fitting period. A new split requires a separately reviewed dataset. The training child rechecks time and host boundaries.

Both evaluations show the original rule alert volume and false positives among the reviewed cases, alongside candidate flags and false positives. The rule reference passes all these alerts through. The new gate also rejects lower macro F1 than that reference. These numbers cannot quantify unalerted incidents. Existing approved v1 targets remain eligible for verified rollback only. No model can enable training, approve a baseline or change its own pin.

The drift report compares means for recent and earlier counts and span, divided by the earlier population standard deviation with a floor of one. A maximum absolute shift of 0.5 triggers the shift indicator. Fewer than 32 eligible rows yield insufficient data. Drift prompts review and never authorizes promotion. Choose a check interval from 1 to 720 hours or zero for manual checks.

The candidate and current champion score the same historical and recent partitions. Both candidate evaluations must reach macro F1 of 0.65 and confirmed recall of 0.60 with a false-positive rate no higher than 0.25. Maximum permitted regression is three percentage points for macro F1, recall and false-positive rate. The p95 inference budget is 100 ms. The page also exposes the majority baseline, average precision, class support and host results. False positives per observed day count reviewed windows only. Model latency measures warm feature transformation and prediction. End-to-end checks include service transport and verified reload.

## Operations and recovery

- PostgreSQL owns schedules, snapshots, job attempts, evaluation and drift results, version metadata, approval history, recent predictions and audits. All member reads and admin controls use the [session API](architecture/api.yaml). Session changes require CSRF. Training runs in an isolated child process of the local CLI worker. It receives bounded JSON over stdin and a minimal CPU environment. No web request runs fitting.
- One database advisory lock and one inherited file lock serialize workers. Scheduling polls every 15 seconds while idle. A nonempty queue is checked after two seconds. The child uses one compute thread, a 180-second wall deadline, a CPU limit and a 1,536 MiB RSS budget, sampled twice a second with final peak validation. A short-lived allocation may exceed the limit between samples. Use OS-level resource isolation for deployment.
- Cancel queued or running jobs from **Models**. Disabling a family stops training and leaves existing scoring pins alone. A failure never changes the champion. Repair the underlying problem, then retry a failed run up to three total attempts. Restarting the worker recovers abandoned work under the locks. A changed recovery snapshot forces a fresh request. Identical completed data and configuration cannot train twice.
- An admin approval binds a candidate digest and current deployment generation. Before activation the API rechecks reviews, model and manifest hashes, evaluation gates, feature compatibility and the fixed probe via private FastAPI. It changes the active pin and appends deployment history in one database transaction. Rollback checks the previous approved version again. A failed reload leaves the current pin unchanged. Existing requests can finish against the version they selected. No fallback prediction is fabricated.
- The private authenticated endpoint `POST /v1/triage` at loopback port 8010 accepts the workspace, family, source, SHA-256 version, feature version and numeric sample. The fixed architecture accepts bounded JSON arrays only. The service rechecks the content hash and scope on each load. Preserve artifact permissions of 0600 and directory permissions of 0700. Neither credentials nor deployment files belong in Git.
- Each private object is limited to 4 MiB and the shared store to 128 MiB. Stored snapshots and artifacts are content-addressed. This release retains referenced snapshots and versions for reproducibility and rollback. It does not purge records on a timer. Back up the store and database together. Check capacity and retention policy before enabling schedules. Stop the worker if the quota is reached. Reconcile unreferenced temporary objects with the database, archive reviewed data privately, and preserve all live and rollback dependencies. Do not discard an active version to free space. PostgreSQL history requires a separate operator-managed retention policy.
- `ingest_knowledge --workspace-id` continues to use the reviewed catalog and pinned encoder. A refresh verifies existing scoped sections and only re-embeds missing or changed ones. It does not update LLM weights or feed generated text to the training worker.
