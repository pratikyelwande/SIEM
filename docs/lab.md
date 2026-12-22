# Controlled configuration tests

Use the simulation on your Linux machine. It needs one enrolled agent and a local development workspace. The simulation creates its own readings in memory. No router, spare server, paid API or external connection is required. Leave Wi-Fi, AirFiber, VPNs and management interfaces alone.

## Request a simulation

1. Follow [native setup](native.md) for the expanded branch. Apply the migrations to the development database with `python services/django/manage.py migrate --noinput`. Enroll an unprivileged test agent. Keep the agent state private and use HTTPS for any connection outside loopback.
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
