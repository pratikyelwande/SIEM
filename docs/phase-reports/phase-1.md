# Phase 1 · Django foundation

Base ai-siem-v3-expanded at 1a79c144b08b0bbcffd03d398c57b5a90b9ddac3. The user approved both phases together. Changes are local. The managed checkout was clean at 31a525e and switched to the verified expanded ref before copying work, including the existing Phase 0 report. No legacy service or user changes overwritten.

## Delivered

- services/django/config, accounts and agents, manage.py and requirements.txt. Initial PostgreSQL migrations create the custom email user before application tables, workspace memberships, registry, credential digests and scoped audit records. Local role assignment is trusted operator work. Signup has no default role.
- frontend/package.json removes the redundant direct caniuse-lite requirement. Existing lock unchanged. Vite proxies /api to loopback. Browser auth uses CSRF and an HttpOnly session, no saved tokens. Forms, store, app routes, layout and Agents page use runtime-validated responses. Removed third-party runtime script from index.html. Mock pages are preserved off-route. Small type-only fixes in legacy components and a Tailwind import repair clear lint errors.
- See docs/native.md, docs/architecture/api.yaml, README banner, .gitignore, ruff.toml and frontend/tests. No MongoDB migration or platform changes.

## Checks

Disposable native PostgreSQL 16.2 on a private Unix socket, Python 3.12.14, Node 24.22.3, npm 11.19.1. No live data. From services/django ran `python manage.py makemigrations accounts agents`, `python manage.py migrate --noinput`, `python manage.py check`, `python manage.py makemigrations --check --dry-run` and `python manage.py test`. All passed, no drift, three tests covering session lifecycle and CSRF, password validation, roles, object access and credential lifecycle. From root `ruff check services/django` passed after import sorting and project rules excluding generated migrations.

From frontend ran `npm ci --offline --ignore-scripts --no-audit --no-fund` (414 packages), `npm test` (two session contract tests passed), `npm run typecheck` (initial Zod optional-field mismatch resolved by enabling strictNullChecks and handling null users, recheck passed), `npm run lint` (zero errors, eight inherited hook and fast-refresh warnings) and `npm run build` (passed, stale browser-data warning). Browser endpoint testing is recorded with the combined verification in Phase 2.

Residual limits include local per-process throttles and manual membership administration. Confirm address ownership independently. No external identity service or production hardening claimed. Phase 2 is the next authorized step.
