# Free advisory feeds and reviewed training data

Use [native setup](native.md) on `ai-siem-v3-expanded`. Run commands from the repository root with the Django environment activated and the intended PostgreSQL workspace configured. Use disposable storage for initial evaluation. The operator commands run locally and have database privileges. Do not expose them to the browser or to an LLM.

## Start the catalog

```sh
python services/django/manage.py migrate --noinput
python services/django/manage.py sync_advisories --source kev
```

Sign in as a workspace member and open **Advisories** at `/advisories`. Select the workspace, search a CVE ID, product or advisory reference, and expand a result to read cited evidence. Use **KEV only** for entries currently listed by CISA. Severity and package review filters can be combined. **Refresh** rereads local data without triggering downloads.

The KEV command reads the [CISA mirror](https://github.com/cisagov/kev-data) over HTTPS. No API key, login, inventory upload, external scoring request or hosted AI service is needed. The endpoint and path are fixed. Redirects are disabled. The request uses the system HTTPS proxy if configured, a ten-second socket timeout, a thirty-second read budget and an 8 MiB body cap. Standard network and computing costs still apply.

To keep the catalog current, configure the existing local scheduler to run the KEV command daily under the application operator account. For example, with a private environment file, the following optional crontab entry assumes the application is installed in `/srv/siem`. Adapt the paths to your installation. Keep secrets in the protected environment file.

```cron
17 4 * * * cd /srv/siem && . /etc/siem/worker.env && /srv/siem/.venv/bin/python services/django/manage.py sync_advisories --source kev
```

No schedule is installed by this change. Check sync age, source revision and any errors on the page. The UI reports sync overdue after 48 hours without a successful import. Rechecking an unchanged file updates the sync time. The source revision shows the age of the content. For partial imports this is the latest revision seen for that source.

## Offline sources

Only import approved public advisory metadata. The public catalog is shared across workspaces. Keep private reports separate. Review upstream attribution and redistribution terms before republishing data.

| Source | Input and intended use |
|---|---|
| [CISA KEV](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) | Full JSON catalog including count, release time and required actions. A newer valid release replaces the KEV membership list. |
| [CVE Program](https://github.com/CVEProject/cvelistV5) | CVE Record Format 5 JSON with timezone-aware update time. Published records need an English CNA description. Rejected records are flagged. The issuing authority's CVSS base score is used when supplied, preferring 4.0, then 3.1, then 3.0. |
| [OSV](https://google.github.io/osv.dev/data/) | Curated advisory JSON with a CVE identifier or CVE aliases and a summary or details. Withdrawn records show a withdrawal notice. |

```sh
python services/django/manage.py sync_advisories --source kev --file .local/advisories/kev.json
python services/django/manage.py sync_advisories --source cve --file .local/advisories/cve.json
python services/django/manage.py sync_advisories --source osv --file .local/advisories/osv.json
```

CVE and OSV imports are incremental. Supply one record or an array of up to 500 records per file. The 8 MiB limit applies to every input. Unpack and curate upstream archives separately. The UI shows the latest citation per source for each CVE. A missing CVSS score is unknown. The KEV catalog alone does not supply scores. A record can have a high base score without being listed by CISA.

An invalid import rolls back the batch and records a generic error. The previous successful data remains readable. Review the file version, timestamps, record count and network availability, then repeat the command. Identical imports are safe to repeat. The importer rejects conflicting revisions and older replacements. Content digests support change detection. They do not authenticate third-party metadata.

## Record existing vendor assessments

The catalog supplies public evidence. A workspace finding requires a separate package review. An authorized local operator reads the relevant distribution or vendor bulletin, checks the release, configuration and any backported patches, and prepares a full assessment snapshot for a registered agent. Useful free references include [Ubuntu Security](https://ubuntu.com/security/cves) and the [Debian Security Tracker](https://security-tracker.debian.org/tracker/).

The example below is a synthetic schema illustration. The CVE must already exist in the local catalog and the agent must belong to the requested workspace.

```json
{
  "agent_id": "00000000-0000-4000-8000-000000000001",
  "observed": "2025-01-02T12:00:00Z",
  "inventory": {"example-fixture": "1.0.7"},
  "assessments": [{
    "package": "example-fixture",
    "installed": "1.0.7",
    "cve": "CVE-2099-987654",
    "status": "affected",
    "fixed": "1.0.8",
    "reference": "TEST-123"
  }]
}
```

```sh
python services/django/manage.py import_vendor_review --workspace-id 1 --file .local/review.json
```

Package names and version strings must match exactly within the supplied snapshot. Allow up to 2,000 inventory entries and 500 assessments. The permitted statuses are `affected`, `fixed`, `not_affected` and `under_investigation`. Use an empty string for an unknown fixed version. Use the public bulletin identifier as the reference. Do not enter credentials, URLs or device identifiers there.

The importer validates consistency and records the operator's determination. It cannot independently attest to the inventory or verify the vendor judgment. It performs no host scan or version range inference. The most recent complete snapshot determines visible assessments for each agent. A newer snapshot with no assessments clears current findings while retaining previous reviews. An absent assessment means unknown exposure. Device identity and installed version are visible only to workspace admins. Review timestamps matter because package state may have changed since import.

## Prepare reviewed examples

The **Training data** panel counts the latest 2,000 incident records for the selected workspace. It shows exclusions and the number of distinct agent groups. The local operator can prepare a private export after resolving and reviewing incidents.

```sh
umask 077
mkdir -p .local/reviews
python services/django/manage.py prepare_reviews --workspace-id 1 --out .local/reviews/triage-v1.json
```

- Only supported Linux authentication and identity-change incidents with completed alert jobs, evidence IDs and consistent human feedback after the last alert qualify. Fixtures, unresolved cases, missing evidence, stale feedback, disagreement and uncertainty are excluded.
- The output contains a deterministic manifest, SHA-256 digest and chronologically ordered examples. Features are alert count, distinct evidence count and elapsed seconds between first and last observations. Group number, source and UTC bucket support splitting and analysis. Exclude them from learned inputs. Keep a group together within one export. Group numbers are local to each snapshot.
- The labels `confirmed` and `false_positive` are incident triage judgments. The sample contains previously alerted incidents only. It cannot establish population attack rates, false negatives or a baseline for normal traffic. Keep public benchmarks, human labels and synthetic examples separate. See the [training data card](ml/data-card.md).
- Empty, truncated and overwrite attempts fail. Exports use mode 0600 and omit raw messages, names, device UUIDs, addresses, notes, model predictions and credentials. Grouping and timing can still be sensitive. Keep exports private and out of source control.
- Review class balance, independent agent coverage and chronological holdouts before training. This preview does not queue work. The [Phase 10 worker](learning.md) rechecks the source evidence, rejects overlapping samples and requires explicit workspace authorization.

The database retains public citations, feed metadata, approved review history and audit events. Unassessed inventory entries are not persisted individually. Operators must configure appropriate retention and access controls before operational use. AI Analyst continues to use its reviewed knowledge catalog. Newly imported text is displayed with citations and is never sent directly to a generator.

## Browser regression

Run only on an isolated test database with Vite on loopback port 5173 and Django on the configured `SIEM_DJANGO_PORT`. Use a Python interpreter containing Playwright and Chromium with the Django environment on PATH.

```sh
SIEM_DISPOSABLE_TEST=yes SIEM_ADVISORY_TEST=only python scripts/smoke_replay.py
```

The test creates a disposable user, agent and workspace, inserts explicitly synthetic advisory records into the shared test catalog, verifies a review as admin, switches the account to analyst and checks masking. Do not run this fixture on a shared or operational catalog.
