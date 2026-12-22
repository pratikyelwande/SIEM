# Phase 9 · Controlled configuration tests

Implementation and simulator verification are complete on `ai-siem-v3-expanded`. The starting commit was `62b358a0f61ee13f5c258f4eb033fda82fc485ad` with a clean worktree after [Phase 8.6](phase-8.6.md). **Real Linux namespace validation remains open.** Development stops here for review. Phase 10 was not started.

## Delivered

- The [lab guide](../lab.md) covers the admin proposal, explicit local preview and approval, cancellation, restoration, recovery and synthetic export. The browser cannot dispatch executable commands. Analyst history masks addresses, requester, approver and cancelling account.
- A fixed disposable static profile supports one to three cycles, a 5 to 30 second interval and a 15-minute deadline. A new local approval binds the request, profile, backend, count and interval. The agent refuses root execution. The Linux path additionally requires a terminal. The existing management link, router and public IP cannot be selected.
- The agent verifies the original, changed and restored readings. It attempts restoration locally before posting results. Journaled cycle IDs handle interrupted starts and lost acknowledgements. Both layers enforce exclusive access. Unverified restoration freezes further requests. The server derives results from readings and stores the request, cycle history and audit events.
- The Network page now shows the active NetworkManager IPv4 method where available. Legacy readings remain valid and display Unknown. The separate public egress observation remains opt-in.
- The offline export uses only verified, restored simulations, groups transitions by request and removes raw identifiers and addresses. These fixtures support pipeline checks. They cannot validate production model accuracy.

## Changed files

| Area | Paths |
|---|---|
| Django under `services/django/network/` | `models.py`, `migrations/0002_networkchangerequest_networkchangerun_and_more.py`, `changes.py`, `urls.py`, `views.py`, `management/commands/export_lab_examples.py`, `test_changes.py`, `tests.py` |
| Agent under `python_agent/` | `lab.py`, `lab_schema.py`, `lab_helper.py`, `network.py`, `network_schema.py` |
| React under `frontend/src/` | `App.tsx`, `lib/api.ts`, `pages/Agents.tsx`, `pages/HostHealth.tsx`, `pages/Network.tsx`, `pages/Lab.tsx` |
| Tests and replay | `tests/test_lab.py`, `tests/test_network.py`, `frontend/tests/lab.test.mjs`, `scripts/smoke_replay.py`, `scripts/lab_replay.py` |
| Documentation | `README.md`, `docs/native.md`, `docs/network.md`, `docs/lab.md`, `docs/architecture/api.yaml`, `docs/phase-reports/phase-9.md` |

## Verification

Native disposable PostgreSQL database `siem_phase9`, local OpenSearch 2.19.3 with separate event and flow indices, Django on loopback port 18009, Vite on port 5173 and headless Chromium. Temporary services were stopped after testing. Only synthetic events, masked router fixtures and read-only host measurements were used. No production database, physical interface configuration or external API was involved.

| Command or check | Result |
|---|---|
| In `services/django`, `python manage.py makemigrations network` and `python manage.py migrate --noinput` | Generated and applied network migration 0002 in the disposable database |
| `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py migrate --check` in the same directory | Passed with no migration drift or unapplied changes |
| `python manage.py test network.test_changes --noinput`, then `python manage.py test --noinput` in the same directory | 9 workflow tests passed, included in 53 Django tests passed |
| `python -m unittest discover -s tests` | 28 passed, including fake namespace guards, readback mismatch, cancellation, interruption, denial and receipt recovery |
| `python -m pytest -q ml/tests` in the CPU model environment | 25 passed with one existing Starlette test client deprecation warning |
| `ruff check services/django python_agent scripts tests ml services/ai` and `ruff format --check services/django python_agent scripts tests ml services/ai` | Passed, 119 files formatted |
| In `frontend`, `npm test`, `npm run typecheck`, `npm run lint` and `npm run build` | 12 tests passed, typecheck and production build passed, zero lint errors. Eight existing React Fast Refresh warnings and an outdated Browserslist data warning remain |
| `SIEM_DISPOSABLE_TEST=yes SIEM_NETWORK_TEST=yes python scripts/smoke_replay.py` | Passed scoped history, identity alert, flow filters, missing hops, baseline, analyst masking and mobile layout |
| `SIEM_DISPOSABLE_TEST=yes SIEM_HEALTH_TEST=yes SIEM_LAB_TEST=yes python scripts/smoke_replay.py` | Passed enrollment, replay, health, proposal, preview, simulation, verified restore, cancellation, analyst history, mobile layout and logout |
| OpenAPI local reference resolution and JSON Schema checks of disposable requests and responses | All references resolved and 19 payloads validated, including masked history, active and completed cycles, network inventory and health |
| Additional disposable three-cycle CLI simulation and `export_lab_examples` | Three verified rollbacks. Receipt-to-start gaps of 6.319 and 5.180 seconds exceeded the five-second minimum. Six synthetic transitions shared one group |
| `git diff --check` and `git diff --cached --check` | Passed |

The four automated suites total **118 passing tests**. Browser commands above use the Python interpreter with Playwright installed, with the backend interpreter on PATH for child processes. The first combined replay stopped because two Agents links matched. Scoping the selector to the navigation bar fixed the test. Both later combined runs passed. The extra contract and timing checks used temporary local scripts outside the repository.

## Open checks and review decision

- The repository forbids live network configuration in Codex and CI. The real helper was exercised through fakes only. An authorized operator still needs to validate namespace support, guard failures, independent readback, rollback and recovery in a disposable offline lab. Do not target the Linux laptop's Wi-Fi connection or AirFiber router.
- The agent token and local account form the trust boundary. The service cannot prove physical presence or attest that a compromised agent reported genuine readings. A final unverified receipt leaves the interface locked pending independent review.
- The physical laptop, AirFiber inventory export, AWS and physical server installations remain unverified. One enrolled laptop suffices for simulation. No paid provider or additional server is required.
- Review the Phase 8.6 and Phase 9 changes, the lab validation gate and data limitations before deciding whether to start continuous learning. No model was trained or promoted in this phase.
