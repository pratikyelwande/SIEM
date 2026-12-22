# Phase 0 audit · 18 December 2026

**Ready for review.** Only this report was added. No runtime, dependency manifest, migration or deployment changes. No Phase 1 authorization assumed.

## Source and scope

Fresh single-branch checkout of pratikyelwande/SIEM, ai-siem-v3-expanded at `1a79c144b08b0bbcffd03d398c57b5a90b9ddac3`, initially clean and matching origin. No prior checkout in this workspace. Unpublished work on other machines is outside this audit. Read root AGENTS.md (only tracked instructions of that name), SIEM_DEVELOPMENT_PLAN.md and CODEX_FIRST_TASK.md in full.

Fetched history to depth 25 for comparison only. HEAD follows 0e75d9d and main 31a525e. Pratik 754fe80 is five commits ahead and one behind main, five ahead and three behind expanded. Despite divergence, **both tip trees differ from expanded only by the three added planning documents**. No source reconciliation indicated. Neither comparison branch was checked out or set up.

```sh
git status -sb
git rev-parse HEAD
git log -4 --oneline
git rev-parse origin/main origin/Pratik
git rev-list --left-right --count origin/main...origin/Pratik
git rev-list --left-right --count origin/Pratik...HEAD
git diff --name-status origin/main HEAD
git diff --stat origin/Pratik HEAD
```

## Reuse and current behavior

Static findings only. No authenticated session, service, live telemetry, packet capture, scan, configuration change or training was attempted.

| Area | Evidence and decision |
|---|---|
| React | Keep frontend/src/components/ui (49 tracked files), components/layouts, styling, Vite/Tailwind and form controls. Routes live in components/routes. Review keyboard navigation and contrast separately. |
| Auth | components/auth/LoginForm.tsx:59–60 stores token and dispatches response.user. Spring AuthController returns only token and type. App.tsx:33–35 dispatches the bare /api/me response (email and authorities as roles). store/slices/authSlice.ts expects {user, token} and reads auth_token. lib/api.ts sends token and clears only that key on 401. Login can fail after receiving a valid token and reload/logout can leave inconsistent state. Reuse forms after replacing this contract. VITE_API_BASE_URL is mandatory at module load. Auth.tsx also references VITE_BACKEND_URL absent from the example. |
| Operational screens | pages/Index.tsx has static overview content. pages/LogAnalyzer.tsx:21 supplies mock logs. PortScanner.tsx:36 and components/port-scanner/ScanResults.tsx simulate completion and results. scan-scheduler/ScheduleForm.tsx:172–184 persists browser schedules. network-config/NetworkConfigPanel.tsx:67 and dashboard/NetworkSettings.tsx simulate interfaces and changes. Reuse filters, tables and layouts only. Disable simulated actions or isolate as clearly marked fixtures before operational use. |
| backend/ | Spring Boot 4, MongoDB, BCrypt signup, JWT login and /api/me are behavioral references. GoAgentLauncher reads registration and heartbeat from child stdout. AgentService.java:57 uses findAll, so one pulse refreshes unrelated agents. No authenticated per-agent HTTP heartbeat here. Preserve Java and its context test inactive. |
| agent/ | Go identity.go persists a UUID with mode 0600. Keep the stable identity concept and IPv4/MAC inventory semantics. main.go emits JSON and an unscoped heartbeat. Addresses and UUID alone cannot authenticate a sender. |
| docker/ | Preserve Compose and Mongo setup as history. opensearch/logs_template.json offers keyword IDs and text search but lacks workspace, agent, version and separate observation/ingestion times. Zero replicas. ilm_policy.json expresses 90-day Elasticsearch ILM intent. Verify retention requirements and native OpenSearch ISM separately before use. python-worker/app/main.py only prints a placeholder. No implemented Python detection, training or RAG pipeline found. |
| Operations | README.md and Start_servers.cmd still assume Node backend tooling. Start_servers.sh includes absolute paths and Express assumptions. Avoid these launchers. backend/src/main/resources/application.properties contains literal Mongo password and JWT secret settings. Treat as potentially exposed, verify privately and rotate any real values. Use ignored local configuration, placeholders and redacted logs. No credential validation or history-wide secret scan performed. |

## Environment and checks

Debian 13, Linux 6.18.64 x86_64, Python 3.12.14, Node v24.22.3, npm 11.19.1. Three visible processors with two CPU equivalents of quota, 9.7 GiB visible RAM capped at 8 GiB, no swap, 7.5 GiB free initially. These are cloud limits. Recheck laptop resources before sizing services. No native binaries found on PATH, standard installation directories absent and no local TCP listeners on 5432 or 9200. No service readiness inferred beyond these checks.

```sh
uname -srmo
head -1 /etc/os-release
python3 -V
node -v
npm -v
nproc
free -h
df -h .
cat /sys/fs/cgroup/{cpu.max,memory.max}
which psql postgres pg_isready opensearch
ls /usr/{lib/postgresql,share/opensearch}
ss -ltn | grep -E ':5432 |:9200 '
python3 -c 'import json,glob; [json.load(open(p)) for p in glob.glob("docker/opensearch/*.json")]'
```

Both JSON files parsed. OpenSearch compatibility remains untested. No Django project for migration checks. No frontend test script or test suite found. Legacy service-dependent tests deliberately skipped.

### Frontend baseline from frontend/

```sh
npm ci --ignore-scripts --no-audit --no-fund --fetch-retries=1
npm ci --legacy-peer-deps --ignore-scripts --no-audit --no-fund --fetch-retries=1
npx --yes npm@10.9.2 ci --ignore-scripts --no-audit --no-fund --fetch-retries=1
```

Both npm 11 attempts failed with EUSAGE. Locked caniuse-lite@1.0.30001669 did not satisfy 1.0.30001835. Preserve the lockfile until a reviewed toolchain decision.

npm 10 failed identically. The underlying mismatch is independent of npm version. package.json:44 directly requests ^1.0.30001715, missing from the lock root and newer than the locked transitive copy. Diagnostic `npx --yes npm@8.3.0 ci --ignore-scripts --no-audit --no-fund --fetch-retries=1` attempted resolution but failed with E502 fetching caniuse-lite-1.0.30001835.tgz. After `npm cache add caniuse-lite@1.0.30001669 --fetch-retries=0`, `npm ci --offline --ignore-scripts --no-audit --no-fund` still reported EUSAGE. No partial dependency tree remained in the checkout.

### Isolated diagnostic, separate from the unmodified baseline

To test the source against the committed lock, omit the unmatched direct dependency only in a temporary export. No repository manifest or lock changes. Reproduce from repository root in Bash.

```sh
scratch=$(mktemp -d)
git archive HEAD frontend | tar -x -C "$scratch"
cd "$scratch/frontend"
node -e 'let p=require("./package.json"); delete p.dependencies["caniuse-lite"];require("fs").writeFileSync("package.json",JSON.stringify(p))'
npm ci --ignore-scripts --no-audit --no-fund --fetch-retries=2 --maxsockets=5
npm run build
./node_modules/.bin/tsc -b --pretty false
npm run lint
```

- Export install passed (414 packages). Vite 5.4.10 build passed in 58.74 s with stale browser data and a 1,237.41 kB minified JS chunk warning.
- TypeScript project build exited 0. This cannot validate the runtime API response shape.
- ESLint exited 1 with 10 errors (7 explicit any, 2 empty object types, 1 require import) and 8 warnings.
- Unmodified checkout build, typecheck and lint remain blocked at install. First review whether the direct browser-data dependency is needed (no matches in frontend/src), reconcile manifest and lock in a separate approved change, then rerun clean CI and resolve lint.

## Draft decision and next approval gate

Keep native Linux, CPU-first execution. Django/DRF is the sole public API and enforces workspace membership and object permissions. PostgreSQL owns users, memberships, registry and audit state. Prefer same-origin HttpOnly session cookies with CSRF over persistent browser bearer tokens to remove competing token stores. Use a Vite proxy in development. Keep agent credentials separate. Defer native OpenSearch (loopback, authenticated, resource-limited, verified mapping and ISM) to ingestion and private FastAPI to model serving. Run services on demand. No Mongo dual writes or automatic imports.

**Proposed Phase 1 only after approval**

1. Establish a pinned Python virtual environment and local PostgreSQL with a dedicated least-privilege application role and isolated test database. Define custom user before initial migrations, workspace membership, admin/analyst roles and workspace-scoped agent UUID registry. Check migrations against a fresh disposable database. Document native setup and rollback.
2. Draft OpenAPI and contract tests first. Under /api/v1/ use trailing slashes. GET auth/csrf/ supplies a CSRF token. POST auth/signup/ accepts email, password and name, returns 201 without granting privileged membership. POST auth/login/ returns 200 with {user: {id, email, name, memberships}} and sets session. GET auth/me/ returns the same envelope or 401. POST auth/logout/ invalidates session and returns 204. Require CSRF on unsafe browser calls. Use 400 for validation and 403 for denied roles or CSRF. Never return password or credential material.
3. GET agents/ lists only authorized records. Admin-only POST agents/register/ creates a scoped registry entry with a stable ID. GET agents/{id}/ returns 404 outside scope. Test anonymous, analyst, admin and cross-workspace access. Defer endpoint transport and heartbeat to Phase 2.
4. Integrate React forms and route guards against the tested schema. Verify reload, loading, expired session, denied access, error recovery and logout. Require repeatable frontend checks, Django checks, migration drift checks and auth/registry integration tests. Review outcomes before any further phase.
