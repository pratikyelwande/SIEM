import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { z } from "zod";
import { message, request } from "@/lib/api";

const rowSchema = z.object({
  id: z.string(),
  kind: z.string(),
  exposure_status: z.string(),
  summary: z.string(),
  workspace_id: z.number().int(),
  asset: z.string(),
  agent_id: z.string().nullable(),
  evidence_ids: z.array(z.string()),
  why: z.string(),
  severity: z.string(),
  confidence: z.string(),
  enrichment_status: z.string(),
  advisory_count: z.number().int(),
  occurrences: z.number().int(),
  incident_id: z.string().nullable(),
  finding_id: z.string().nullable(),
  first_seen: z.string(),
  last_seen: z.string(),
  fixture: z.boolean(),
});
const pageSchema = z.object({
  count: z.number().int(),
  results: z.array(rowSchema),
});

export default function UnifiedFindings() {
  const [kind, setKind] = useState("");
  const [data, setData] = useState<z.infer<typeof pageSchema>>();
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    const q = kind ? "?kind=" + encodeURIComponent(kind) : "";
    setData(undefined);
    request(
      "findings/" + q,
      undefined,
      AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]),
    )
      .then((res) => {
        if (!controller.signal.aborted) {
          setData(pageSchema.parse(res));
          setError("");
        }
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(message(e));
      });
    return () => controller.abort();
  }, [kind]);

  return (
    <section className="space-y-5 text-sm">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold mr-auto">Findings</h1>
        <select
          aria-label="Filter finding kind"
          className="rounded-md border border-zinc-700 bg-zinc-900 px-2 py-1"
          value={kind}
          onChange={(e) => setKind(e.target.value)}
        >
          <option value="">All findings</option>
          <option value="unexpected_exposure">Unexpected exposure</option>
          <option value="vulnerability_match">Vulnerability match</option>
          <option value="resource_anomaly">Resource anomaly</option>
          <option value="log_anomaly">Log anomaly</option>
          <option value="identity_change">Identity change</option>
        </select>
      </div>
      <p className="text-zinc-400">
        Unified pipeline across scan observations, resource anomalies, and log
        signals. Unexpected exposure is separated from CVE matches.
      </p>
      {error && <p role="alert">{error}</p>}
      {!data && !error && <p role="status">Loading findings…</p>}
      {data && !data.count && <p>No matching findings in your workspaces.</p>}
      {data && data.results.length > 0 && (
        <ul className="divide-y divide-zinc-800 border-y border-zinc-800">
          {data.results.map((r) => (
            <li key={r.id} className="py-4 space-y-1">
              <div className="flex flex-wrap gap-2 items-center">
                <strong className="text-teal-300">
                  {r.kind.replace(/_/g, " ")}
                </strong>
                <span>{r.fixture ? "Fixture" : "Observed"}</span>
                <span>Severity {r.severity}</span>
                <span>Confidence {r.confidence}</span>
                <span>
                  Enrichment {r.enrichment_status.replace(/_/g, " ")}
                  {r.advisory_count > 0 && ` (${r.advisory_count})`}
                </span>
                {r.exposure_status !== "n/a" && (
                  <span>Exposure {r.exposure_status}</span>
                )}
                <span>Seen {r.occurrences}×</span>
              </div>
              <p className="break-words">{r.summary}</p>
              <p className="text-xs text-zinc-400 break-all">
                Asset {r.asset} · Rule {r.why} · Evidence{" "}
                {r.evidence_ids.length} · Last{" "}
                {new Date(r.last_seen).toLocaleString()}
              </p>
              <div className="flex flex-wrap gap-4">
                {r.incident_id && (
                  <Link
                    className="text-teal-300 underline"
                    to={"/incidents/" + r.incident_id}
                  >
                    Review incident
                  </Link>
                )}
                {r.finding_id && (
                  <Link
                    className="text-teal-300 underline"
                    to={
                      "/network?workspace=" +
                      r.workspace_id +
                      "&view=findings&finding=" +
                      r.finding_id
                    }
                  >
                    Inspect scan evidence
                  </Link>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
