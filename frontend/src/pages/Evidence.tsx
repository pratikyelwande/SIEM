import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { z } from "zod";
import { message, request } from "@/lib/api";
const id = z.string().uuid();
const schema = z.object({
  alert: id,
  incident: id,
  agent: id,
  workspace: z.number().int(),
  mode: z.literal("evidence_only"),
  observed: z.string(),
  confidence: z.string(),
  observation: z.string(),
  reason: z.string(),
  uncertainty: z.string(),
  next_step: z.string(),
  runbook: z.string(),
  events: z.array(id).min(1).max(8),
  samples: z.array(id).max(91),
  enrichment: z.string(),
  reports: z.object({ asset: id, before: id, after: id }).nullable(),
  advisories: z
    .array(
      z.object({
        cve: z.string().regex(/^CVE-[0-9]{4}-[0-9]{4,19}$/),
        status: z.string(),
        kev: z.boolean(),
        reviewed: z.string(),
        providers: z.array(z.string()),
        checked: z.string().nullable(),
      }),
    )
    .max(25),
});
export default function Evidence({
  incident,
  alert,
}: {
  incident: string;
  alert: string | null;
}) {
  const [row, set] = useState<z.infer<typeof schema>>();
  const [error, fail] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const path =
          "incidents/" +
          id.parse(incident) +
          "/evidence/" +
          (alert ? "?alert=" + id.parse(alert) : "");
        const data = schema
          .refine(
            (r) => r.incident === incident && (!alert || r.alert === alert),
          )
          .parse(
            await request(
              path,
              undefined,
              AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]),
            ),
          );
        if (!controller.signal.aborted) set(data);
      } catch (e) {
        if (!controller.signal.aborted) fail(message(e));
      }
    }
    void load();
    return () => controller.abort();
  }, [alert, incident]);
  if (!row)
    return <p role="status">{error || "Checking authorized evidence…"}</p>;
  const link = "text-teal-300 underline break-all";
  const base =
    "/network?view=services&workspace=" +
    row.workspace +
    "&asset=" +
    row.reports?.asset +
    "&report=";
  return (
    <section className="space-y-4 text-sm border border-zinc-800 rounded-xl p-4">
      <h2 className="text-lg font-medium">Evidence only</h2>
      <p className="text-zinc-400">
        Rule confidence · {row.confidence} ·{" "}
        {new Date(row.observed).toLocaleString()}
      </p>
      <h3 className="font-semibold">What changed</h3>
      <p>
        {row.observation}{" "}
        <Link className={link} to={"/alerts/" + row.alert}>
          E1 · Event evidence
        </Link>
      </p>
      <h3 className="font-semibold">Why it matters</h3>
      <p>{row.reason}</p>
      <h3 className="font-semibold">What remains unknown</h3>
      <p>{row.uncertainty}</p>
      <h3 className="font-semibold">Verify next</h3>
      <p>{row.next_step}</p>
      <p className="text-zinc-400">Local guidance · {row.runbook}</p>
      {row.samples.length > 0 && (
        <details>
          <summary className="cursor-pointer">
            Supporting samples · {row.samples.length}
          </summary>
          <Link className={link} to={"/agents/" + row.agent + "/health"}>
            Host measurements
          </Link>
          <ol>
            {row.samples.map((s) => (
              <li className="break-all" key={s}>
                {s}
              </li>
            ))}
          </ol>
        </details>
      )}
      {row.reports && (
        <div className="flex flex-wrap gap-4">
          <Link className={link} to={base + row.reports.before}>
            R1 · Prior report
          </Link>
          <Link
            className={link}
            to={base + row.reports.after + "&before=" + row.reports.before}
          >
            R2 · Compare reports
          </Link>
        </div>
      )}
      <h3 className="font-semibold">Advisory review</h3>
      <p>
        {row.enrichment === "insufficient_evidence"
          ? "Insufficient evidence for a CVE match."
          : row.enrichment.replace(/_/g, " ")}
      </p>
      {row.advisories.map((a) => (
        <p key={a.cve}>
          <Link
            className={link}
            to={"/advisories?workspace=" + row.workspace + "&q=" + a.cve}
          >
            {a.cve}
          </Link>{" "}
          · {a.status.replace(/_/g, " ")} {a.kev && " · CISA KEV"} ·{" "}
          {a.providers.join(", ")} · Checked{" "}
          {a.checked ? new Date(a.checked).toLocaleString() : "unknown"}
        </p>
      ))}
      <Link className={link} to={"/incidents/" + row.incident}>
        Review incident
      </Link>
    </section>
  );
}
