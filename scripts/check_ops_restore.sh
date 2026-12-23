#!/bin/bash
# Rehearse a backup of the disposable Jarvis instance on its local Unix socket.
set -euo pipefail
umask 077
[[ ${SIEM_DISPOSABLE_TEST:-} == yes && $PGHOST == "$PWD/.local/pg-socket" &&
   $PGPORT == 15445 && $PGDATABASE == ops_dev && $PGUSER == ops_app ]] ||
  { echo "Expected the isolated Jarvis ops_dev environment." >&2; exit 1; }
folder=$(mktemp -d .local/ops-backup.XXXXXXXX)
target=ops_restore_$(date -u +%Y%m%d%H%M%S)_$$
pg_dump --format=custom --no-owner --file="$folder/dev.dump"
createdb -U "$(id -un)" -O ops_app "$target"
psql -X -v ON_ERROR_STOP=1 -U "$(id -un)" -d "$target" -c "REVOKE ALL ON DATABASE $target FROM PUBLIC"
pg_restore -U "$(id -un)" --role=ops_app --no-owner --no-acl --exit-on-error --single-transaction -d "$target" "$folder/dev.dump"
python - "$target" <<'PY'
import hashlib
import os
import sys
import psycopg
from psycopg import sql

def verify(db,user):
    result={}
    with psycopg.connect(dbname=db,user=user) as conn, conn.cursor() as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cur.execute("SET TIME ZONE 'UTC'")
        cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1")
        for (table,) in cur.fetchall():
            h=hashlib.sha256()
            count=0
            query=sql.SQL("COPY (SELECT to_jsonb(t)::text AS row FROM public.{} AS t ORDER BY 1) TO STDOUT").format(sql.Identifier(table))
            with cur.copy(query) as copy:
                for chunk in copy:
                    count+=1
                    h.update(chunk)
            result[table]=(count,h.digest())
    return result

src=verify("ops_dev","ops_app")
dst=verify(sys.argv[1],os.environ["USER"])
if src!=dst or not src or not all(src[t][0] for t in ("network_servicereport","network_occurrence","detection_ruleevidence","agents_healthsample","incidents_incident")):
    sys.exit("Restored records differ or fixtures are missing. Pause writes and use a new restore.")
print(f"Matched {len(src)} tables including reports, schedules, samples, findings, incidents and audits.")
PY
printf 'Private dump %s/dev.dump, isolated restore %s\n' "$folder" "$target"
