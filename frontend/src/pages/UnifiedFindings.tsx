import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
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

const kindPill: Record<string, string> = {
  vulnerability_match: "ui-pill-rose",
  unexpected_exposure: "ui-pill-amber",
  resource_anomaly: "ui-pill-sky",
  log_anomaly: "ui-pill-amber",
  identity_change: "ui-pill-mint",
};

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
      <header className="flex flex-wrap items-end gap-4 justify-between">
        <div className="space-y-1">
          <span className="ui-pill ui-pill-sky">
            <ShieldAlert size={12} aria-hidden /> Unified Pipeline
          </span>
          <h1>Findings</h1>
          <p className="text-slate-400">
            Scan observations, resource anomalies, and log signals in one queue.
            Unexpected exposure stays separate from CVE matches.
          </p>
        </div>
        <select
          aria-label="Filter finding kind"
          className="rounded-lg border border-slate-700/80 bg-slate-900/90 px-3 py-2 text-slate-200"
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
      </header>
      {error && <p role="alert">{error}</p>}
      {!data && !error && (
        <p role="status" className="ui-card p-6 text-slate-400">
          Loading findings…
        </p>
      )}
      {data && !data.count && (
        <p className="ui-card p-6 text-slate-400">
          No matching findings in your workspaces.
        </p>
      )}
      {data && data.results.length > 0 && (
        <ul className="space-y-3">
          {data.results.map((r, i) => (
            <li
              key={r.id}
              className="ui-card p-4 space-y-2"
              style={{
                animation: "enter 0.3s cubic-bezier(0.22, 1, 0.36, 1) both",
                animationDelay: Math.min(i * 35, 240) + "ms",
              }}
            >
              <div className="flex flex-wrap gap-2 items-center">
                <span className={"ui-pill " + (kindPill[r.kind] ?? "")}>
                  {r.kind.replace(/_/g, " ")}
                </span>
                <span className="ui-pill">
                  {r.fixture ? "Fixture" : "Observed"}
                </span>
                <span className="ui-pill">Severity {r.severity}</span>
                <span className="ui-pill">Confidence {r.confidence}</span>
                <span className="ui-pill">
                  Enrichment {r.enrichment_status.replace(/_/g, " ")}
                  {r.advisory_count > 0 && ` (${r.advisory_count})`}
                </span>
                {r.exposure_status !== "n/a" && (
                  <span className="ui-pill">Exposure {r.exposure_status}</span>
                )}
                <span className="ui-pill ml-auto">Seen {r.occurrences}×</span>
              </div>
              <p className="break-words text-slate-100">{r.summary}</p>
              <p className="text-xs text-slate-400 break-all">
                Asset {r.asset} · Rule {r.why} · Evidence{" "}
                {r.evidence_ids.length} · Last{" "}
                {new Date(r.last_seen).toLocaleString()}
              </p>
              <div className="flex flex-wrap gap-3 pt-1">
                {r.incident_id && (
                  <Link
                    className="ui-btn-accent"
                    to={"/incidents/" + r.incident_id}
                  >
                    Review incident
                  </Link>
                )}
                {r.finding_id && (
                  <Link
                    className="ui-btn-accent"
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
