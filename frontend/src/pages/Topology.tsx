import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { graph, get, runs } from "@/lib/visibility";
import { date } from "@/lib/visibility";
import { Result } from "./NetworkParts";

export default function Topology({ ws }: { ws: number }) {
  const routes = useQuery({
    queryKey: ["routeSummary", ws],
    queryFn: ({ signal }) => get(ws, "runs/?kind=route", runs, signal),
  });
  const [list, toggle] = useState(false);
  const { data, error } = useQuery({
    queryKey: ["graph", ws],
    queryFn: ({ signal }) => get(ws, "topology/", graph, signal),
  });
  if (!data) return <Result error={error} />;
  const path = "/network?workspace=" + ws;
  const report = (a: string, r: string) =>
    path + "&view=services&asset=" + a + "&report=" + r;
  return (
    <section className="space-y-4">
      <div className="row">
        <h2 className="text-lg mr-auto">Network map</h2>
        <button
          className="act"
          aria-pressed={list}
          onClick={() => toggle(!list)}
        >
          {list ? "Graph view" : "List view"}
        </button>
      </div>
      <p className="text-zinc-400">
        Recent evidence · Replies describe individual measurements. No path is
        inferred between responders.
      </p>
      {routes.error && <Result error={routes.error} />}
      {routes.data?.results.slice(0, 4).map(
        ({ agent, reading: r, source }) =>
          r.route && (
            <section key={r.event_id} className="panel">
              <h3>
                {source === "fixture" ? "Fixture · " : ""}
                {agent} · Destination {r.route.destination}
              </h3>
              <small>
                {date(r.route.at)} · {r.route.status} · Gateway{" "}
                {r.snapshot.gateways.join(", ") || "unknown"}
              </small>
              {list ? (
                <ol className="space-y-2" aria-label="Observed hops">
                  <li className="border border-zinc-700 p-2 rounded-md break-all">
                    Source · {agent} · Gateway{" "}
                    {r.snapshot.gateways.join(", ") || "unknown"}
                  </li>
                  {r.route.hops.map((h) => (
                    <li
                      key={h.ttl}
                      className={
                        "p-2 rounded-md break-all border " +
                        (h.address
                          ? "border-zinc-700"
                          : "border-dashed border-amber-400/70")
                      }
                    >
                      Hop {h.ttl} · {h.address ?? "No reply"}{" "}
                      {h.rtt_ms !== null && " · " + h.rtt_ms + " ms"}
                    </li>
                  ))}
                  <li className="border border-teal-700/70 p-2 rounded-md break-all">
                    Destination · {r.route.destination}
                  </li>
                </ol>
              ) : (
                <div
                  className="flex flex-wrap items-center gap-2"
                  role="region"
                  aria-label="Route mini-map"
                >
                  <div className="border border-teal-700/70 p-2 rounded-md break-all">
                    <small className="block text-zinc-400">Source</small>
                    <span>{agent}</span>
                    {r.snapshot.gateways.length > 0 && (
                      <small className="block text-zinc-400">
                        Gateway {r.snapshot.gateways.join(", ")}
                      </small>
                    )}
                  </div>
                  {r.route.hops.map((h, idx) => {
                    const prev = r.route!.hops[idx - 1];
                    const linked =
                      h.address !== null &&
                      (idx === 0 || (prev && prev.address !== null));
                    return (
                      <div key={h.ttl} className="flex items-center gap-2">
                        {linked ? (
                          <span aria-hidden className="text-teal-400">
                            →
                          </span>
                        ) : (
                          <span
                            aria-label="No inferred edge across gap"
                            className="text-amber-400 text-xs"
                          >
                            ⋮
                          </span>
                        )}
                        <div
                          className={
                            "p-2 rounded-md break-all border " +
                            (h.address
                              ? "border-zinc-700"
                              : "border-dashed border-amber-400/70")
                          }
                        >
                          <small className="block text-zinc-400">
                            Hop {h.ttl}
                          </small>
                          <span>{h.address ?? "No reply"}</span>
                          {h.rtt_ms !== null && (
                            <small className="block text-zinc-400">
                              {h.rtt_ms} ms
                            </small>
                          )}
                        </div>
                      </div>
                    );
                  })}
                  <span aria-hidden className="text-zinc-500 text-xs">
                    {r.route.status === "reached" ? "→" : "⋮"}
                  </span>
                  <div className="border border-teal-700/70 p-2 rounded-md break-all">
                    <small className="block text-zinc-400">Destination</small>
                    <span>{r.route.destination}</span>
                  </div>
                </div>
              )}
              <Link to={path + "&view=route&event_id=" + r.event_id}>
                Route history
              </Link>
            </section>
          ),
      )}
      {data.truncated && (
        <p role="status">
          Showing a bounded selection. Open histories for all observations.
        </p>
      )}
      {!data.assets.length && !data.agents.length && (
        <p>No enrolled agents or imported assets.</p>
      )}
      {data.assets.length > 0 && (
        <div className="grid gap-3 lg:grid-cols-2">
          {data.assets.map((a) => (
            <article className="panel" key={a.id}>
              <h3>
                {a.fixture ? "Fixture · " : ""}Asset {a.id.slice(0, 8)} ·{" "}
                {a.target}
              </h3>
              <Link to={report(a.id, a.report)}>
                Service report · {date(a.at)}
              </Link>
              <div className="row">
                {Object.entries(a.counts).map(([key, n]) => (
                  <strong key={key}>
                    {n} {key}
                  </strong>
                ))}
              </div>
              {a.counts["newly open"] > 0 && (
                <Link to={path + "&view=findings&report=" + a.report}>
                  Open service alerts
                </Link>
              )}
              {a.changes.map((r, i) => (
                <div key={i}>
                  {r.protocol.toUpperCase()} {r.port ?? "masked"} ·{" "}
                  {r.service ?? "Unknown service"} · {r.change}
                </div>
              ))}
            </article>
          ))}
        </div>
      )}
      {data.agents.map((a) => {
        const edges = data.edges.filter((e) => e.agent === a.id);
        return (
          <article className="panel" key={a.id}>
            <h3>
              <Link to={"/agents/" + a.id + "/health"}>
                {a.name} · {a.id.slice(0, 8)}
              </Link>
            </h3>
            {!edges.length && (
              <small>No observed links in this selection.</small>
            )}
            <ul className={list ? "" : "links"}>
              {edges.map((e, i) => (
                <li key={i} className={list ? "row line" : "branch"}>
                  <strong>{e.kind}</strong> <span>{e.endpoint}</span>
                  <Link
                    to={
                      e.asset
                        ? report(e.asset, e.report!)
                        : path +
                          "&interface_id=" +
                          e.interface +
                          "&event_id=" +
                          e.event
                    }
                  >
                    {e.fixture ? "Fixture · " : ""}
                    {e.asset
                      ? "Approved asset"
                      : e.kind.includes("flow")
                        ? "Flow summary"
                        : e.kind.includes("hop")
                          ? "Route run"
                          : "Identity"}{" "}
                    · {date(e.at)}
                  </Link>
                </li>
              ))}
            </ul>
          </article>
        );
      })}
    </section>
  );
}
