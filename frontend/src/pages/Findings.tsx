import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { get, finding, findings, id } from "@/lib/visibility";
import { date } from "@/lib/visibility";
import { Result, Pages } from "./NetworkParts";

export default function Findings({ ws }: { ws: number }) {
  const [p, set] = useSearchParams();
  const pk = p.get("finding"),
    report = p.get("report"),
    page = Number(p.get("page") || 1);
  const { data, error } = useQuery({
    queryKey: ["findings", ws, pk, report, page],
    queryFn: async ({ signal }) => {
      if (pk) {
        const row = await get(
          ws,
          "findings/" + id.parse(pk) + "/",
          finding.refine((f) => f.id === pk),
          signal,
        );
        return { count: 1, results: [row] };
      }
      return get(
        ws,
        "findings/?page=" +
          page +
          (report ? "&report=" + id.parse(report) : ""),
        findings,
        signal,
      );
    },
  });
  if (!data) return <Result error={error} />;
  const path = "/network?workspace=" + ws;
  return (
    <div className="space-y-4">
      <div className="row">
        <h2>Service alerts</h2>
        {(pk || report) && (
          <Link className="text-teal-300" to={path + "&view=findings"}>
            All service alerts
          </Link>
        )}
      </div>
      {!data.count && <p>No confirmed openings in these reports.</p>}
      {data.results.map((r) => {
        const url = path + "&view=services&asset=" + r.asset + "&report=";
        return (
          <article key={r.id} className="panel">
            <h3>
              {r.fixture ? "Fixture · " : ""}Newly open ·{" "}
              {r.protocol.toUpperCase()} {r.port ?? "masked"} ·{" "}
              {r.service ?? "Service unknown"}
            </h3>
            <small>
              {r.target} · {r.rule} · Recorded {date(r.created)}
            </small>
            {!pk ? (
              <Link to={path + "&view=findings&finding=" + r.id}>
                Inspect evidence
              </Link>
            ) : (
              <>
                <strong>Closed → open</strong>
                <p>
                  Role {r.role} · New exposure {r.exposure} · Reachability{" "}
                  {r.reachability}
                </p>
                <p>
                  This observation alone cannot establish a compromise, software
                  version or vulnerability.
                </p>
                <div className="row">
                  <Link to={url + r.before.id}>
                    Closed · {date(r.before.reported)}
                  </Link>
                  <Link to={url + r.after.id}>
                    Open · {date(r.after.reported)}
                  </Link>
                </div>
                <Link to={url + r.after.id + "&before=" + r.before.id}>
                  Compare reports
                </Link>
                {r.incident ? (
                  <Link to={"/incidents/" + r.incident}>
                    Review service incident
                  </Link>
                ) : (
                  <p>
                    {
                      {
                        expected:
                          "Expected exposure · Scored without a new incident.",
                        pending:
                          "Awaiting local scoring. Refresh after the monitoring worker runs.",
                        unlinked:
                          "This asset has no enrolled agent. Report evidence remains available.",
                        alert: "Incident evidence unavailable.",
                      }[r.review]
                    }
                  </p>
                )}
                <Link to={"/analyst/network/" + ws + "/service/" + r.id}>
                  Review with AI Analyst
                </Link>
              </>
            )}
          </article>
        );
      })}
      {!pk && (
        <Pages
          n={page}
          total={data.count}
          go={(n) => {
            const q = new URLSearchParams(p);
            q.set("page", String(n));
            set(q);
          }}
        />
      )}
    </div>
  );
}
