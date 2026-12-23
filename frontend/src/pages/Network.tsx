import { runs, get } from "@/lib/visibility";
import { Pages, Result } from "./NetworkParts";
import NetworkTabs from "./NetworkTabs";
import { Egress } from "./Identity";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { Network as NetworkIcon, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  message,
  networkApi,
  type Interface,
  type Observation,
  type Snapshot,
} from "@/lib/api";

const date = (value: string) => new Date(value).toLocaleString();
const link = "text-teal-300 hover:underline underline-offset-4";
const field = "rounded-md border border-zinc-700 bg-zinc-900 p-2";
const dim = "text-zinc-400";
const table =
  "w-full text-left text-sm [&_td]:p-3 [&_th]:p-3 [&_th]:font-medium [&_th]:text-zinc-400 [&_tr]:border-b [&_tr]:border-zinc-800";
const protocolColors = {
  tcp: "bg-teal-400",
  udp: "bg-sky-400",
  icmp: "bg-amber-300",
  icmpv6: "bg-violet-400",
  other: "bg-zinc-400",
};

function Pager({
  page,
  count,
  go,
}: {
  page: number;
  count: number;
  go: (page: number) => void;
}) {
  if (count <= 25 && page === 1) return null;
  return (
    <div className="flex items-center gap-4 justify-end text-sm">
      <Button
        variant="outline"
        size="sm"
        disabled={page === 1}
        onClick={() => go(page - 1)}
      >
        Previous
      </Button>
      Page {page} of {Math.max(1, Math.ceil(count / 25))}
      <Button
        variant="outline"
        size="sm"
        disabled={page * 25 >= count || page >= 10000}
        onClick={() => go(page + 1)}
      >
        Next
      </Button>
    </div>
  );
}

function Failure({ error }: { error: unknown }) {
  return (
    <p className="text-amber-300" role="alert">
      {message(error)}
    </p>
  );
}

function values(item: Snapshot) {
  function external(key: "ipv4" | "ipv6") {
    return <Egress row={item} family={key} />;
  }
  return {
    Observed: date(item.observed),
    Link: item.state,
    OpenVPN: item.vpn?.state ?? "No approved reading",
    "Tunnel addresses": item.vpn?.addresses.join(", ") || "Unknown",
    "IPv4 profile": {
      static: "Static",
      dhcp: "Automatic (DHCP)",
      disabled: "Disabled",
      unknown: "Unknown",
    }[item.ipv4_mode],
    "IPv6 profile": item.ipv6_mode,
    MAC: item.mac ?? "Unknown",
    "Hardware MAC": item.permanent_mac
      ? item.permanent_mac + " · Linux permaddr"
      : "Unknown",
    "Local addresses":
      item.addresses
        .map((a) => a.family + " · " + a.value + " · " + a.scope)
        .join(", ") || "None observed",
    "Default gateways": item.gateways.join(", ") || "None observed",
    "Public IPv4": external("ipv4"),
    "Public IPv6": external("ipv6"),
  };
}

function Comparison({ columns }: { columns: Record<string, Snapshot> }) {
  const rows = Object.values(columns).map(values);
  return (
    <div className="overflow-x-auto">
      <table className={table + " min-w-[38rem] table-fixed break-words"}>
        <thead>
          <tr>
            <th>Identity</th>
            {Object.keys(columns).map((label) => (
              <th key={label}>{label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {(Object.keys(rows[0]) as (keyof (typeof rows)[number])[]).map(
            (key) => (
              <tr key={key}>
                <th scope="row">{key}</th>
                {rows.map((r, i) => (
                  <td key={i} className="align-top">
                    {r[key]}
                  </td>
                ))}
              </tr>
            ),
          )}
        </tbody>
      </table>
    </div>
  );
}

function Baseline({ item, refresh }: { item: Interface; refresh: () => void }) {
  const [requestId, setRequest] = useState("");
  const [saving, setSaving] = useState(false);
  const [failure, setFailure] = useState<unknown>();
  if (!item.can_manage)
    return (
      <p className={dim}>Analyst access · Addresses and ports are masked.</p>
    );
  if (item.baseline.id === item.current.id)
    return <p className={dim}>Current snapshot is the active baseline.</p>;
  if (!requestId)
    return (
      <Button variant="outline" onClick={() => setRequest(crypto.randomUUID())}>
        Set current as baseline
      </Button>
    );
  async function save() {
    setSaving(true);
    try {
      await networkApi.baseline(item.id, item.current.id, requestId);
      refresh();
    } catch (e) {
      setFailure(e);
      setSaving(false);
    }
  }
  return (
    <div className="flex gap-3 flex-wrap items-center">
      <p>
        Use the observation from {date(item.current.observed)}? The original
        stays in history.
      </p>
      <Button onClick={save} disabled={saving}>
        Confirm baseline
      </Button>
      <Button
        variant="outline"
        disabled={saving}
        onClick={() => {
          setRequest("");
          setFailure(undefined);
        }}
      >
        Cancel
      </Button>
      {failure != null && <Failure error={failure} />}
    </div>
  );
}

function Route({ route }: { route: NonNullable<Observation["route"]> }) {
  return (
    <section className="space-y-3">
      <h3 className="font-medium">
        Route to {route.destination} · {route.status}
      </h3>
      <p className={dim}>
        {date(route.at)} · Each run shows observed responses. Individual packets
        can follow other paths.
      </p>
      <ol aria-label="Observed route" className="flex gap-2 flex-wrap">
        {route.hops.map((hop) => (
          <li key={hop.ttl} className="flex items-center min-w-0 gap-2">
            <div
              className={
                "p-3 border rounded-md break-all " +
                (hop.address
                  ? "border-zinc-700"
                  : "border-dashed border-amber-400/60")
              }
            >
              <span className={dim}>Hop {hop.ttl}</span>
              <p>{hop.address ?? "Unknown hop"}</p>
              <span className={dim}>
                {!hop.address
                  ? "No reply"
                  : hop.rtt_ms == null
                    ? "RTT unknown"
                    : hop.rtt_ms + " ms"}
              </span>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

function Flows({ capture }: { capture: NonNullable<Observation["capture"]> }) {
  const [page, go] = useState(1);
  const [protocol, setProtocol] = useState("");
  const { data, error } = useQuery({
    queryKey: ["flows", capture.id, page, protocol],
    queryFn: ({ signal }) =>
      networkApi.flows(capture.id, page, protocol, signal),
  });
  const peak = Math.max(1, ...(data?.trend.map((r) => r.bytes) ?? []));
  return (
    <section className="space-y-4">
      <div className="flex gap-4 items-center justify-between flex-wrap">
        <div>
          <h3 className="font-medium">Flow metadata</h3>
          <p className={dim}>
            {date(capture.started)} – {date(capture.ended)}
          </p>
          <p
            className={capture.status === "incomplete" ? "text-amber-300" : dim}
          >
            {capture.status === "complete" ? "Complete" : "Incomplete"} ·{" "}
            {capture.dropped} dropped packets
          </p>
        </div>
        <select
          aria-label="Protocol"
          className={field}
          value={protocol}
          onChange={(e) => {
            go(1);
            setProtocol(e.target.value);
          }}
        >
          <option value="">All protocols</option>
          {Object.keys(protocolColors).map((p) => (
            <option key={p} value={p}>
              {p.toUpperCase()}
            </option>
          ))}
        </select>
      </div>
      {error ? (
        <Failure error={error} />
      ) : !data ? (
        <p role="status">Loading flows…</p>
      ) : !data.trend.length ? (
        <p>
          {capture.status === "complete"
            ? "No traffic observed in this capture."
            : "No summaries received. Traffic volume is unknown."}
        </p>
      ) : (
        <>
          <figure className="space-y-2">
            <figcaption className="flex gap-3 flex-wrap items-center">
              Bytes per flow · All protocols · Peak {peak.toLocaleString()} B
              {[...new Set(data.trend.map((r) => r.protocol))].map((p) => (
                <span
                  key={p}
                  className="flex gap-1 items-center text-xs uppercase"
                >
                  <span
                    className={"w-2 h-2 rounded-full " + protocolColors[p]}
                  />
                  {p}
                </span>
              ))}
            </figcaption>
            <div className="h-20 flex items-end gap-0.5 border-b border-zinc-700">
              {data.trend.map((r, i) => {
                const label =
                  date(r.at) +
                  " · " +
                  r.protocol.toUpperCase() +
                  " · " +
                  r.bytes +
                  " B";
                return (
                  <span
                    key={i}
                    title={label}
                    className={
                      "flex-1 rounded-t-sm min-h-px " +
                      protocolColors[r.protocol]
                    }
                    style={{ height: (r.bytes / peak) * 100 + "%" }}
                  >
                    <span className="sr-only">{label}</span>
                  </span>
                );
              })}
            </div>
            <div className={"text-xs flex justify-between " + dim}>
              <span>{date(data.trend[0].at)}</span>
              <span>{date(data.trend.at(-1)!.at)}</span>
            </div>
          </figure>
          <div className="overflow-x-auto">
            <table className={table + " whitespace-nowrap tabular-nums"}>
              <thead>
                <tr>
                  {[
                    "Observed",
                    "Direction",
                    "Protocol",
                    "Source",
                    "Destination",
                    "First packet (B)",
                    "Packets",
                    "Bytes",
                    "Duration (ms)",
                  ].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.results.map((r, i) => (
                  <tr key={i}>
                    <td>{date(r.at)}</td>
                    <td>{r.direction}</td>
                    <td>{r.protocol.toUpperCase()}</td>
                    <td>
                      {r.src}
                      {r.src_port != null && " · " + r.src_port}
                    </td>
                    <td>
                      {r.dst}
                      {r.dst_port != null && " · " + r.dst_port}
                    </td>
                    <td>{r.length}</td>
                    <td>{r.packets}</td>
                    <td>{r.bytes}</td>
                    <td>{r.duration_ms}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>{data.count} matching flows</p>
          <Pager page={page} count={data.count} go={go} />
        </>
      )}
    </section>
  );
}

function History({ item, event }: { item: Interface; event: string }) {
  const [page, go] = useState(1);
  const [choice, setChoice] = useState("");
  const { data, error } = useQuery({
    queryKey: ["history", item.id, page, event],
    queryFn: ({ signal }) => networkApi.history(item.id, page, event, signal),
  });
  if (error) return <Failure error={error} />;
  if (!data) return <p role="status">Loading history…</p>;
  const row =
    data.results.find((x) => x.snapshot.id === choice) ?? data.results[0];
  if (!row) return <p>No matching observations.</p>;
  return (
    <div className="space-y-6 border-t border-zinc-800 pt-6">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-lg font-medium">Observation history</h2>
        <select
          aria-label="Observation"
          className={field + " max-w-full"}
          value={row.snapshot.id}
          onChange={(e) => setChoice(e.target.value)}
        >
          {data.results.map((x) => (
            <option key={x.snapshot.id} value={x.snapshot.id}>
              {date(x.snapshot.observed)} · {x.change ? "Change" : "Snapshot"}
              {x.capture ? " · Capture" : ""}
              {x.route ? " · Route" : ""}
            </option>
          ))}
        </select>
        <Pager page={page} go={go} count={data.count} />
        {event && (
          <Link className={link} to={"/network?interface_id=" + item.id}>
            All observations
          </Link>
        )}
      </div>
      <p className={"break-all " + dim}>
        Event {row.event_id} · {row.delivery}
      </p>
      {row.selection && (
        <p>
          Selected as baseline {date(row.selection.at)}
          {row.selection.actor && " by user " + row.selection.actor}
        </p>
      )}
      {row.change ? (
        <div className="space-y-2">
          <h3 className="text-amber-300">
            Identity change ·{" "}
            {row.change.windows.length
              ? "Matches a planned window"
              : row.change.status === "incomplete"
                ? "Incomplete evidence"
                : "Unexplained"}
          </h3>
          {row.change.windows.map((w) => (
            <p key={w.id}>
              {w.kind.toUpperCase()} · {date(w.start)} to {date(w.end)} ·{" "}
              {w.reason} {w.requested && " · Requested " + w.requested} · Actor
              unknown
            </p>
          ))}
          <p>
            Changed fields · {row.change.fields.join(", ")} · Cause{" "}
            {row.change.cause}
          </p>
          <Comparison
            columns={{ Before: row.change.previous, After: row.snapshot }}
          />
        </div>
      ) : (
        <Comparison columns={{ Snapshot: row.snapshot }} />
      )}
      {row.route ? (
        <Route route={row.route} />
      ) : (
        <p className={dim}>No route observation for this snapshot.</p>
      )}
      {row.capture ? (
        <Flows key={row.capture.id} capture={row.capture} />
      ) : (
        <p className={dim}>No capture for this snapshot.</p>
      )}
    </div>
  );
}

function Inventory({ refresh }: { refresh: () => void }) {
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page") || 1),
    agent = params.get("agent_id") || "",
    id = params.get("interface_id") || "",
    event = params.get("event_id") || "";
  const [selected, select] = useState("");
  const { data, error } = useQuery({
    queryKey: ["interfaces", page, agent, id],
    queryFn: ({ signal }) => networkApi.inventory(page, agent, id, signal),
  });
  if (error) return <Failure error={error} />;
  if (!data) return <p role="status">Loading interfaces…</p>;
  const item = data.results.find((x) => x.id === selected) ?? data.results[0];
  return (
    <>
      <div className="flex gap-3 items-center flex-wrap">
        <form
          className="flex gap-2 max-w-full"
          onSubmit={(e) => {
            e.preventDefault();
            const value = String(
              new FormData(e.currentTarget).get("agent"),
            ).trim();
            setParams(value ? { agent_id: value } : {});
          }}
        >
          <input
            key={agent}
            name="agent"
            aria-label="Agent ID"
            defaultValue={agent}
            placeholder="Filter by agent ID"
            className={field + " min-w-0 w-72"}
            pattern="[a-fA-F0-9]{8}(-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}"
          />
          <Button variant="outline">Filter</Button>
        </form>
        {(agent || id || event) && (
          <Link className={link} to="/network">
            Clear filters
          </Link>
        )}
        <span className={dim}>{data.count} interfaces</span>
        <Pager
          page={page}
          count={data.count}
          go={(n) => {
            const copy = new URLSearchParams(params);
            copy.set("page", String(n));
            setParams(copy);
          }}
        />
      </div>
      {!item ? (
        <p>No interfaces observed for this selection.</p>
      ) : (
        <>
          <div className="space-y-3">
            <div className="flex items-center gap-3 flex-wrap">
              <NetworkIcon className="text-teal-400" aria-hidden />
              <select
                aria-label="Interface"
                className={field + " max-w-full text-base"}
                value={item.id}
                onChange={(e) => select(e.target.value)}
              >
                {data.results.map((i) => (
                  <option key={i.id} value={i.id}>
                    {i.name} · {i.agent_name} ·{" "}
                    {i.source === "fixture" ? "Fixture" : "Linux"} ·{" "}
                    {i.agent_id.slice(0, 8)}
                  </option>
                ))}
              </select>
              <span className={dim}>Workspace {item.workspace_id}</span>
            </div>
            <Link className={link} to={"/agents/" + item.agent_id + "/lab"}>
              Lab tests
            </Link>
            <p className={"break-all " + dim}>Agent {item.agent_id}</p>
            <Comparison
              columns={{
                Original: item.original,
                "Active baseline": item.baseline,
                Current: item.current,
              }}
            />
            <p className={dim}>
              Public addresses reflect observed egress. NAT and shared gateways
              can affect these values.
            </p>
            <Baseline key={item.current.id} item={item} refresh={refresh} />
          </div>
          <History key={item.id + event} item={item} event={event} />
        </>
      )}
    </>
  );
}

function Runs({ kind, ws }: { kind: string; ws: number }) {
  const [page, go] = useState(1);
  const [params] = useSearchParams();
  const [selected, select] = useState(params.get("event_id") || "");
  const { data, error } = useQuery({
    queryKey: ["runs", kind, ws, page],
    queryFn: ({ signal }) =>
      get(ws, "runs/?kind=" + kind + "&page=" + page, runs, signal),
  });
  if (!data) return <Result error={error} />;
  const run =
    data.results.find((v) => v.reading.event_id === selected) ??
    data.results[0];
  if (!run) return <p>No {kind} observations available.</p>;
  const { reading: r } = run;
  return (
    <section className="panel">
      <h2>{kind === "route" ? "Route hops" : "Flow history"}</h2>
      <div className="row">
        <select
          aria-label="Historical run"
          value={r.event_id}
          onChange={(e) => select(e.target.value)}
        >
          {data.results.map((v) => (
            <option key={v.reading.event_id} value={v.reading.event_id}>
              {date(
                (kind === "route"
                  ? v.reading.route?.at
                  : v.reading.capture?.ended) ?? v.reading.snapshot.observed,
              )}{" "}
              · {v.agent} · {v.interface} ·{" "}
              {v.source === "fixture" ? "Fixture" : "Linux"} ·{" "}
              {v.reading.event_id.slice(0, 8)}
            </option>
          ))}
        </select>
        <Link
          to={
            "/network?workspace=" +
            ws +
            "&interface_id=" +
            run.id +
            "&event_id=" +
            r.event_id
          }
        >
          Source snapshot
        </Link>
      </div>
      <Pages n={page} total={data.count} go={go} />
      {kind === "route" && r.route && <Route route={r.route} />}
      {kind === "capture" && r.capture && (
        <Flows key={r.capture.id} capture={r.capture} />
      )}
    </section>
  );
}

export default function Network() {
  const [params] = useSearchParams();
  const focused =
    params.get("view") === "planning" && !!params.get("interface_id");
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { retry: false, gcTime: 0, refetchOnWindowFocus: false },
        },
      }),
  );
  const [revision, refresh] = useState(0);
  function reload() {
    client.clear();
    refresh((n) => n + 1);
  }
  return (
    <QueryClientProvider client={client}>
      <div className="space-y-6 text-sm">
        {!focused && (
          <div className="flex justify-between items-center">
            <h1 className="text-2xl font-semibold">Network</h1>
            <Button variant="outline" onClick={reload}>
              <RefreshCw />
              Refresh
            </Button>
          </div>
        )}
        <NetworkTabs
          key={revision}
          runs={(kind, ws) => <Runs key={kind + ws} kind={kind} ws={ws} />}
        >
          <Inventory refresh={reload} />
        </NetworkTabs>
      </div>
    </QueryClientProvider>
  );
}
