# Phase 8.5 · Advisory evidence and reviewed training examples

The approved intermediate phase began on the clean `ai-siem-v3-expanded` branch at `0439949536f8992f92b2e02b57c4158e9bf4186d`. Phase 9 and continuous training were not started. The new [operator guide](../advisories.md) covers setup, data sources, limits, permissions, optional scheduling and recovery.

## Results

- Synced 1,861 CISA KEV citations from the public mirror into a disposable PostgreSQL database. Repeating the sync kept the count stable. An invalid update preserves the last successful catalog and records a visible error.
- Imported a published CVE Program record and the corresponding OSV record for CVE-2024-6387. The local catalog returned one entry with both citations and the published base score. Only public record IDs were used for retrieval. No paid key, device inventory or log submission was needed.
- Added the workspace-scoped **Advisories** page. It separates public information from reviewed device assessments, exposes unavailable scores and missing reviews, and shows source and sync timestamps. No host was scanned. A synthetic package and vendor status demonstrated the import and role checks.
- Added an incident review eligibility panel and private, versioned export. The test suite produced two synthetic reviewed examples, excluded unreviewed and conflicting rows, and refused empty, truncated or overwrite requests. Both disposable browser workspaces correctly reported zero eligible examples. No operational labels or training results are inferred from these checks.

## Verification

The native test stack used database `siem_phase85`, Django on port 18085, Vite on port 5173 and headless Chromium. No operational database or legacy service was used. The test services were stopped after verification.

| Check | Outcome |
|---|---|
| In `services/django`, `python manage.py makemigrations advisories` and `python manage.py migrate --noinput` | Initial migration generated and applied on an empty database |
| `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py migrate --check` | Passed |
| `python manage.py test advisories --noinput` and `python manage.py test --noinput` | Seven advisory tests included in 40 passing Django tests |
| `python -m unittest discover -s tests` | 13 passed |
| `python -m pytest -q ml/tests` | 25 passed, existing Starlette deprecation warning |
| `ruff check services/django python_agent scripts tests ml services/ai` and `ruff format --check services/django python_agent scripts tests ml services/ai` | Passed, 103 formatted files |
| In `frontend`, `npm run test`, `npm run typecheck`, `npm run lint`, `npm run build` | Nine tests passed. Final typecheck and build passed. Eight existing Fast Refresh warnings and stale Browserslist data remain. |
| `python services/django/manage.py sync_advisories --source kev` | Public sync and repeat check passed |
| `python services/django/manage.py sync_advisories --source cve --file ../work/p85/public-cve.json` and corresponding `--source osv --file ../work/p85/public-osv.json` | Two public records merged under one CVE. Source files stayed outside Git. |
| `SIEM_DISPOSABLE_TEST=yes SIEM_ADVISORY_TEST=only python scripts/smoke_replay.py` | Two successful runs with Playwright's interpreter and Django on PATH. Verified filtering, unknown exposure, reviewed version, administrator and analyst views and 390-pixel layout. |

The total is **87 passing automated tests** across Django, collector, ML and frontend suites. Browser replays are separate. A supplemental PyYAML and JSON Schema check resolved all local OpenAPI references and validated ten response bodies after converting OpenAPI nullable types. The first network fetch failed because a direct connection skipped the environment proxy. The revised downloader uses the system HTTPS proxy and refuses redirects. Initial frontend typechecking rejected `replaceAll` under the existing build target. A compatible replacement passed the rerun.

## Changed files

- The new `services/django/advisories/` app contains models, initial migration, feed handling, inventory review validation, training preparation, three operator commands, API views and tests. `services/django/config/{settings,urls}.py` registers the app and routes.
- `frontend/src/{App.tsx,components/layouts/AppLayout.tsx,lib/api.ts,pages/Advisories.tsx}` provides navigation, typed contracts and the workspace view. `frontend/tests/advisories.test.mjs` checks API behavior and allowed citation origins.
- `scripts/{advisory_replay,smoke_replay}.py` adds the isolated browser test. Documentation changes cover `README.md`, `docs/native.md`, `docs/advisories.md`, `docs/architecture/api.yaml` and this report.

## Limits and next steps

KEV synchronization is an explicit operator command. No background schedule was installed. CVE and OSV imports use curated local records. These sources are neither a complete installed-software inventory nor proof that an incident involved a CVE. The software relies on supplied assessments and cannot independently verify package provenance, patch backports or vendor decisions. New content remains outside automated LLM prompts. AI Analyst retains its previously reviewed knowledge.

The export supports incident triage research. It does not label normal traffic or estimate missed attacks. No models were trained or promoted. Obtain authorized representative telemetry and reviewed outcomes, then assess class balance and coverage across independent agents and periods. Physical lab acceptance for Phase 8 still requires the site adapter. Review this addition before proceeding to the next roadmap phase.
