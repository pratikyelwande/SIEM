import { useState, useEffect } from "react";
import "./host.css";
import { Link } from "react-router-dom";
import {
  networkApi,
  egressState,
  message,
  type Snapshot,
  type Interface,
} from "@/lib/api";
import {
  Network,
  CalendarClock,
  FlaskConical,
  RefreshCw,
  PencilLine,
} from "lucide-react";

const date = (s: string) => new Date(s).toLocaleString();
const link = "text-teal-300 hover:underline";
const mode = {
  unknown: "Unknown",
  dhcp: "DHCP",
  static: "Static",
  disabled: "Disabled",
};

export function Egress({
  row,
  family,
}: {
  row: Snapshot;
  family: "ipv4" | "ipv6";
}) {
  const item = row.public[family],
    last = row.last[family],
    first = row.first[family];
  const [, tick] = useState(0);
  useEffect(() => {
    if (item.checked && item.status === "observed") {
      const t = Date.parse(item.checked) - Date.now();
      const ms = t > 0 ? t : t + 300000;
      if (ms > 0) {
        const timer = setTimeout(
          () => tick((x) => x + 1),
          Math.min(ms + 10, 300010),
        );
        return () => clearTimeout(timer);
      }
    }
  });
  const status = egressState(item);
  return (
    <>
      <span>{status === "Current" ? item.address : status}</span>
      {item.checked && (
        <small className="block text-zinc-400">
          Checked {date(item.checked)}
        </small>
      )}
      {status !== "Current" && last?.checked && (
        <small className="block text-zinc-400">
          Last success · {last.address} · {date(last.checked)}
        </small>
      )}
      {first?.checked && first.checked !== last?.checked && (
        <small className="block text-zinc-400">
          First success · {first.address} · {date(first.checked)}
        </small>
      )}
    </>
  );
}

export default function Identity({
  agent = "",
  workspace,
}: {
  agent?: string;
  workspace?: number;
}) {
  const [page, setPage] = useState(1),
    [selected, select] = useState(""),
    [revision, reload] = useState(0),
    [error, fail] = useState("");
  const [data, set] = useState<{ count: number; results: Interface[] }>();
  useEffect(() => {
    const controller = new AbortController();
    const load = async () => {
      try {
        const d = await networkApi.inventory(
          page,
          agent,
          "",
          AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]),
          workspace,
        );
        if (!controller.signal.aborted) {
          set(d);
          fail("");
        }
      } catch (e) {
        if (!controller.signal.aborted) {
          set(undefined);
          fail(message(e));
        }
      }
    };
    set(undefined);
    void load();
    const timer = setInterval(load, 60000);
    return () => {
      controller.abort();
      clearInterval(timer);
    };
  }, [agent, page, workspace, revision]);
  const item =
    data?.results.find((x) => x.id === selected) ??
    data?.results.find(
      (x) => x.source === "linux.network" && x.current.state === "up",
    ) ??
    data?.results.find((x) => x.source === "linux.network") ??
    data?.results[0];
  const r = item?.current;
  const addresses = (family: string) =>
    r?.addresses
      .filter((a) => a.family === family)
      .map((a) => a.value + " · " + a.scope)
      .join(", ") || "None observed";
  const fields =
    item && r
      ? {
          "Permanent MAC · OS": r.permanent_mac,
          "First observed MAC": item.first_mac,
          "Active baseline MAC": item.baseline.mac,
          "Current MAC": r.mac,
          "Assigned IPv4": addresses("IPv4"),
          "Assigned IPv6": addresses("IPv6"),
          "Baseline addresses":
            item.baseline.addresses.map((a) => a.value).join(", ") ||
            "None observed",
          Interface: item.name,
          "Default gateways": r.gateways.join(", ") || "None observed",
          "IPv4 profile": mode[r.ipv4_mode],
          "IPv6 profile": mode[r.ipv6_mode],
          "Public egress IPv4": <Egress row={r} family="ipv4" />,
          "Public egress IPv6": <Egress row={r} family="ipv6" />,
        }
      : {};
  const primary = ["Current MAC", "Assigned IPv4", "Default gateways"];
  const renderFields = (main: boolean) => (
    <dl className={main ? "host-values" : "host-values host-extra"}>
      {Object.entries(fields)
        .filter(([key]) => primary.includes(key) === main)
        .map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd className="host-private">{v ?? "Unknown"}</dd>
          </div>
        ))}
    </dl>
  );
  const plan = (item: Interface, activity: string) =>
    "/network?view=planning&workspace=" +
    item.workspace_id +
    "&interface_id=" +
    item.id +
    "&activity=" +
    activity;
  return (
    <section
      className="ui-card host-identity text-sm min-w-0"
      aria-label="Network Identity"
    >
      <div className="flex flex-wrap gap-3 items-center">
        <h2 className="font-semibold flex gap-2 items-center mr-auto">
          <Network size={17} aria-hidden className="text-teal-400" />
          Network Identity
        </h2>
        {item && data && (
          <>
            <select
              aria-label="Identity interface"
              value={item.id}
              className="rounded-md bg-zinc-900 border border-zinc-700 px-2 py-1 max-w-full"
              onChange={(e) => select(e.target.value)}
            >
              {data.results.map((x) => (
                <option key={x.id} value={x.id}>
                  {x.agent_name} · {x.name} ·{" "}
                  {x.source === "fixture" ? "Fixture" : "Linux"}
                </option>
              ))}
            </select>
            {data.count > 25 && (
              <>
                <button disabled={page === 1} onClick={() => setPage(page - 1)}>
                  Previous
                </button>
                <button
                  disabled={page * 25 >= data.count}
                  onClick={() => setPage(page + 1)}
                >
                  Next
                </button>
              </>
            )}
            <button
              type="button"
              className="inline-flex items-center gap-1 text-zinc-400"
              title="Reload stored readings"
              onClick={() => reload((v) => v + 1)}
            >
              <RefreshCw size={14} aria-hidden /> Refresh
            </button>
            <Link
              className={link}
              to={
                "/network?workspace=" +
                item.workspace_id +
                "&interface_id=" +
                item.id
              }
            >
              Identity history
            </Link>
          </>
        )}
      </div>
      {error ? (
        <p role="alert">
          {error}{" "}
          <button className={link} onClick={() => reload((v) => v + 1)}>
            Retry
          </button>
        </p>
      ) : !data ? (
        <p>Loading identity…</p>
      ) : !r ? (
        <p className="text-zinc-400">No interface readings yet.</p>
      ) : (
        <>
          <p className="text-zinc-400 break-words">
            {item.source === "fixture" ? "Fixture · " : ""}Link {r.state} ·{" "}
            Observed {date(r.observed)}{" "}
            {Date.now() - Date.parse(r.observed) > 300000 && (
              <span className="ui-pill ui-pill-amber">Stale reading</span>
            )}{" "}
            {!item.can_manage && " · Addresses masked"}
          </p>
          {workspace ? (
            <p className="break-all">
              MAC {r.mac ?? "Unknown"} ·{" "}
              {r.addresses.map((a) => a.value).join(", ") || "No addresses"} ·{" "}
              <Link
                className={link}
                to={"/agents/" + item.agent_id + "/health"}
              >
                Agent details
              </Link>
            </p>
          ) : (
            renderFields(true)
          )}
          {!workspace && (
            <>
              {item.can_manage && (
                <div className="host-actions">
                  <div>
                    <h3>
                      <PencilLine size={15} aria-hidden /> Maintenance
                    </h3>
                    <p>
                      Record a change you’ll make locally. Check the next agent
                      reading for a match.
                    </p>
                    <div>
                      <Link className="ui-btn-accent" to={plan(item, "mac")}>
                        Plan MAC change
                      </Link>
                      <Link className={link} to={plan(item, "ip")}>
                        Plan LAN IP change
                      </Link>
                    </div>
                  </div>
                  <div>
                    <h3>
                      <FlaskConical size={16} aria-hidden /> Simulation
                    </h3>
                    <p>
                      Test a MAC and LAN IP change on a temporary profile with
                      verified rollback.
                    </p>
                    <div>
                      <Link
                        className="ui-btn-accent"
                        to={"/agents/" + item.agent_id + "/lab"}
                      >
                        Open simulator
                      </Link>
                      <Link
                        className={link + " inline-flex items-center gap-1"}
                        to={plan(item, "simulation")}
                      >
                        <CalendarClock size={14} aria-hidden />
                        Schedule MAC simulation
                      </Link>
                    </div>
                  </div>
                </div>
              )}
              <details className="host-more" key={item.id}>
                <summary>MAC history, IPv6 and public addresses</summary>
                {renderFields(false)}
                {item.can_manage && item.source === "linux.network" && (
                  <div className="pt-4 space-y-2 text-sm">
                    <h3>Get a new reading</h3>
                    <p className="text-zinc-400">
                      Refresh loads stored observations. For a new one, set
                      STATE to the enrolled directory and IFACE to {item.name}{" "}
                      in the agent terminal. Run this read-only check, then
                      refresh.
                    </p>
                    <code className="block break-all">
                      {
                        'python -m python_agent.network --state "${STATE:?Set agent directory}" --interface "${IFACE:?Set interface}"'
                      }
                    </code>
                  </div>
                )}
              </details>
              <section
                aria-label="VPN connection"
                className="host-more space-y-2"
              >
                <h3 className="font-medium text-teal-300">VPN connection</h3>
                <p>
                  OpenVPN · {r.vpn?.state ?? "No approved profile reading"} ·{" "}
                  {date(r.observed)}
                </p>
                <details>
                  <summary className="cursor-pointer text-zinc-400">
                    Tunnel and connection details
                  </summary>
                  <p className="break-all host-private mt-2">
                    Tunnel addresses ·{" "}
                    {r.vpn?.addresses.join(", ") || "Unknown"}
                  </p>
                  {item.vpn_transition && (
                    <div className="border-t border-zinc-800 pt-2 space-y-1 text-xs">
                      <p>
                        Transition · {item.vpn_transition.before_state} (
                        {date(item.vpn_transition.before_observed)}) →{" "}
                        {item.vpn_transition.after_state} (
                        {date(item.vpn_transition.after_observed)})
                      </p>
                      {(["ipv4", "ipv6"] as const).map((fam) => {
                        const before = item.vpn_transition!.before_public[fam];
                        const after = item.vpn_transition!.after_public[fam];
                        const fmt = (entry: typeof before) => {
                          const s = egressState(entry);
                          const val = s === "Current" ? entry.address : s;
                          return (
                            val +
                            (entry.checked ? " · " + date(entry.checked) : "")
                          );
                        };
                        return (
                          <p key={fam} className="break-all text-zinc-300">
                            Observed public egress {fam.toUpperCase()} · Before:{" "}
                            {fmt(before)} → After: {fmt(after)}
                          </p>
                        );
                      })}
                    </div>
                  )}
                  <p className="text-zinc-400">
                    A split tunnel can leave public egress unchanged. LAN and
                    tunnel addresses are shown separately.
                  </p>
                  {item.can_manage && (
                    <>
                      <button
                        type="button"
                        className="border border-zinc-800 text-zinc-500 rounded-md px-3 py-1"
                        disabled
                      >
                        Open native VPN controls
                      </button>
                      <p className="text-zinc-400">
                        Use NetworkManager on the enrolled machine. This browser
                        has no approved desktop integration.
                      </p>
                    </>
                  )}
                </details>
              </section>
            </>
          )}
        </>
      )}
    </section>
  );
}
