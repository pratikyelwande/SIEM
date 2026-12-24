# Controlled configuration tests

Use the simulation on your Linux machine. It needs one enrolled agent and a local development workspace. The simulation creates its own readings in memory. No router, spare server, paid API or external connection is required. Leave Wi-Fi, AirFiber, VPNs and management interfaces alone.

## Request a simulation

For **one in-memory cycle**, select **Simulate MAC now** on the chosen host or agent. Check the original and proposed values, acknowledge permission and click **Request one simulation**. This creates a pending request without a schedule. Select **Copy simulation command**. Before the 15-minute deadline, use a local terminal on that enrolled machine with the project environment active. Set `STATE` to its existing private state directory. The copied command includes the request UUID.

Closing the dialog leaves the request pending. Reopen it to confirm or cancel. After the test, check **Restoration verified** and the three simulated readings. **All tests and history** opens the full list, including expired or failed attempts.

```sh
# Run from the root of the enrolled fixture checkout.
export STATE="$PWD/.local/vm"  # Only for the enrolled disposable VM fixture
.venv/bin/python -m python_agent.lab --state "$STATE" --request "${REQUEST:?Set the matching request UUID}" --simulate-once
```

The command previews the immutable request. Check its agent, scope and expiry before typing the exact confirmation. It accepts only one fixed simulator cycle at an interactive terminal. Existing private policies are still checked. A missing state directory, other backend, changed profile, conflicting policy or expired deadline stops the test. The command copied from the dashboard uses `python` with the project environment active. For Jarvis, its separate state in this development worktree is `.local/jarvis`. Never copy credentials between agent directories. The static profile has its own MAC and IPv4 values, independent of all maintenance requests.

### Explicit file policy and multi-cycle approval

1. Follow [native setup](native.md) on `main`. Apply the migrations to the development database with `python services/django/manage.py migrate --noinput`. Enroll an unprivileged test agent. Keep the agent state private and use HTTPS for any connection outside loopback.
2. In **Agents → Lab tests**, select **In-memory simulation**. Check the UUID, original and proposed settings, acknowledge the risk and select **Request test**. One cycle is the default. The maximum is three, with 5 to 30 seconds between the previous receipt and the next start. A request expires 15 minutes after creation.
3. An independent local step is required for each request. On the enrolled machine, set `STATE` to the enrollment directory and `REQUEST` to the request UUID. Run the preview from the repository root. This records a dry run only.

```sh
python -m python_agent.lab --state "$STATE" --request "$REQUEST"
```

4. Check the request, agent ID, simulator, bounds, deadline and both fixed settings against the preview. Under **Local approval instructions**, copy only the six-field JSON policy into `lab-approval.json` in that directory. Use a regular file owned by the operator with permissions 0600 in the owner-only 0700 directory. Do not include credentials. If anything differs or the request is unexpected, decline by leaving it unapproved and have an admin cancel it.
5. For the reviewed simulator request, rerun the preview with `--approve`. Enter the exact confirmation locally. The agent identifies the approving account by its local numeric UID. It checks the policy and acquires an exclusive file lock. There is no unattended polling worker for these requests.

```sh
python -m python_agent.lab --state "$STATE" --request "$REQUEST" --approve
```

6. Verify that the simulation history shows the original setting before the cycle, the proposed reading during it and the original setting after restoration. The page refreshes every five seconds. Check the cycle count, elapsed time, per-cycle duration, errors and rollback state. Admins see the values and identities. Analysts see masked history with timing and results.

The web session can propose and cancel. Only the enrolled agent credential can submit local decisions. Keep that credential and the agent code protected. The service trusts the enrolled software to enforce local confirmation and report genuine measurements. A UID is local audit evidence, without hardware attestation or proof of a different human approver.

## Cancellation, failure and recovery

- **Cancel test** prevents subsequent cycles. A running cycle still attempts local restoration before it reports. A cancellation or expiry can coexist with a verified rollback.
- An exclusive database constraint and the local agent lock prevent overlapping requests for this interface. The service checks the original requester's admin access again before each start. Browser retries reuse a request only if its identifier and parameters match.
- Local SQLite records the cycle receipt before attempting a start. After acknowledgement the agent records that the operation may have begun. It saves the result before sending it. There is no HTTP call between applying a test setting and the local restoration attempt.
- After an interruption, reconnect to the same service with the original private state directory. Run `python -m python_agent.lab --state "$STATE" --recover`. Recovery retries the saved receipt only. It never repeats a test. An unacknowledged start is abandoned. Lost readback after an acknowledged start is reported as unverified. If recovery leaves a multi-cycle request approved, cancel its unused cycles or wait for expiry.
- **Restoration unverified** locks the interface. A late, valid result for an unfinished cycle can resolve a missed deadline. A completed unverified result stays locked. Preserve the journal and audit rows, keep the test environment isolated and request operator review. There is no administrative force-success action. After a credential revocation, receipt submission needs authorized re-enrollment of that same identity.
- If the test failed before any change, expect a failed cycle with rollback marked `not_started`. If the change did not match the proposal but restoration was verified, the test still fails. A successful process exit alone cannot satisfy verification.

## Fixed test boundary

The only test profile is `isolated-static-v1` on a disposable `siemlab0`. It has two predefined static IPv4 and locally administered MAC pairs. No target interface, shell input, free-form address, DHCP change, public IP assignment or permanent configuration is accepted. To refresh an authorized public IP observation independently, see the [read-only inventory guide](network.md#read-only-linux-inventory). That opt-in lookup contacts a third party and caches results for five minutes.

**The Linux namespace path awaits operator validation.** Keep using the simulator for routine development and CI. A future authorized test requires a disposable, offline Linux lab with unprivileged user and network namespaces, iproute2, dummy interface support and a local terminal. The helper refuses root callers, redirected approvals, a shared network namespace, default routes, extra links, changed device indices and a non-dummy target. It creates a fresh link inside that namespace and discards the namespace on exit. It has no host privilege fallback. A rejected operation, ambiguous child result or timeout must be investigated. Do not grant network capabilities to Python or weaken system policy to run the helper.

The validation gate requires independent before, test and restored readings, cancellation, interrupted delivery and failure recovery in an authorized disposable environment. A successful simulator run supplies no evidence about kernel support or a physical router.

## Synthetic examples

An authorized local operator can export a private fixture from a disposable workspace. Set `WORKSPACE_ID` to its numeric ID and `OUT` to a new file outside the repository.

```sh
python services/django/manage.py export_lab_examples --workspace-id "$WORKSPACE_ID" --out "$OUT"
```

The audited export accepts 1 to 5,000 verified simulator cycles belonging to fully restored requests. It writes a new mode-0600 JSON file with schema `lab-v1`, a synthetic marker, local request grouping, change flags and two transition labels per cycle. It omits addresses, credentials, raw identifiers and timing. Keep the two transitions and all cycles for one request in the same split. The fixed profile supports data pipeline checks only. It cannot establish production detection accuracy or supply independently reviewed incident labels. No training, promotion or scheduling runs here.

## Phase 12D · Maintenance and scheduling

Use Network → Change planning. Choose the enrolled agent interface, activity, local time and reason. The creating admin owns the window. The service compares a change only with previously recorded windows of the matching type and interface using the observation time, inclusive start and exclusive end. A match provides context. The observer cannot verify who changed a network setting. Real changes remain entirely outside SIEM.

Select read-only inventory or in-memory simulation and a future start. Allow time to preview and approve on the enrolled computer. Each proposal has 1–24 slots separated by 120–86,400 seconds. The simulation uses the existing fixed in-memory lab profile. The selected enrolled interface identifies the approving agent. Simulation cannot select a physical interface. An inventory check on a fixture verifies the latest fixture receipt without reading hardware. A Linux inventory check reads the selected interface with egress and lab adapters disabled.

Set `STATE` to the private enrollment directory and `SCHEDULE` to the displayed schedule UUID. Run the first command to preview a new proposal. Verify the fixed source, kind, interface, dates and bounds. The second command asks for the exact UUID locally. This opt-in worker operates in the foreground. Stop it with Ctrl+C. Use the last command to resume a previously approved schedule with the same local user and enrollment.

```sh
python -m python_agent.schedule --state "$STATE" --schedule "$SCHEDULE"
python -m python_agent.schedule --state "$STATE" --schedule "$SCHEDULE" --approve --watch
python -m python_agent.schedule --state "$STATE" --schedule "$SCHEDULE" --watch
```

Approval is saved only for that schedule and server. Update by cancelling and proposing a new schedule. The original Phase 9 request flow continues to require per-request approval. This worker accepts no helper, capture, scan or real configuration operation.

Polling occurs every ten seconds. The server claims a single due occurrence under a database lock and skips slots 30 seconds late. No catch-up execution occurs. Missed status is visible even before the next worker poll. A start without evidence becomes unverified after 90 seconds. Recovery retries a saved receipt without repeating the activity. Review missing receipts and pending agent observations before restarting. Cancellation prevents future starts and permits reporting an already started result. A verified simulated rollback describes the in-memory readings only.
