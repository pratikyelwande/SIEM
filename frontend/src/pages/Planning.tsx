import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Shuffle } from "lucide-react";
import { networkApi, maintenance, request, message } from "@/lib/api";
import { randomMac, randomPrivateIp } from "@/lib/randomizer";
import { get, root, page, scheduled } from "@/lib/visibility";
import { date } from "@/lib/visibility";
import { Pages, Result, type Scope } from "./NetworkParts";

export default function Planning({ ws, admin }: Scope) {
  const [params] = useSearchParams();
  const pinned = params.get("interface_id") || "";
  const action = params.get("activity") || "";
  const [n, go] = useState(1),
    [w, windowsPage] = useState(1),
    [i, interfacesPage] = useState(1);
  const [kind, choose] = useState(
      ["simulation", "ip", "mac"].includes(action) ? action : "inventory",
    ),
    [requested, setRequested] = useState(""),
    [notice, say] = useState(""),
    [busy, wait] = useState(false);
  const interfaces = useQuery({
    queryKey: ["plan-interfaces", ws, i, pinned],
    queryFn: ({ signal }) => networkApi.inventory(i, "", pinned, signal, ws),
  });
  const windows = useQuery({
    queryKey: ["windows", ws, w],
    queryFn: ({ signal }) =>
      get(ws, "windows/?page=" + w, page(maintenance), signal),
  });
  const jobs = useQuery({
    queryKey: ["schedules", ws, n],
    queryFn: ({ signal }) =>
      get(ws, "schedules/?page=" + n, page(scheduled), signal),
    refetchInterval: 10000,
  });
  const planned = kind === "ip" || kind === "mac";
  const label = (id: string) => {
    const v = interfaces.data?.results.find((x) => x.id === id);
    return v ? v.agent_name + " · " + v.name + " · " + v.source : id;
  };
  async function save(action: string, body: object) {
    wait(true);
    say("");
    try {
      await request(root(ws) + action, body);
      say(
        action === "windows/"
          ? "Window recorded"
          : action === "schedules/"
            ? "Awaiting local approval"
            : "Cancelled",
      );
      go(1);
      windowsPage(1);
      await Promise.all([jobs.refetch(), windows.refetch()]);
      return true;
    } catch (e) {
      say(message(e));
      return false;
    } finally {
      wait(false);
    }
  }
  return (
    <div className="space-y-4">
      {admin && (
        <section className="panel">
          <h2>Plan a change or schedule a check</h2>
          <small>
            Times use your browser’s time zone. Only the local operator changes
            network settings. Simulations use a separate in-memory profile.
          </small>
          {interfaces.data ? (
            <>
              <form
                className="space-y-3"
                onSubmit={(e) => {
                  e.preventDefault();
                  const f = new FormData(e.currentTarget);
                  const instant = (k: string) =>
                    new Date(String(f.get(k))).toISOString();
                  const shared = {
                    kind,
                    interface: f.get("interface"),
                    start: instant("start"),
                  };
                  if (planned) {
                    void save("windows/", {
                      ...shared,
                      end: instant("end"),
                      reason: f.get("reason"),
                      requested,
                    }).then((ok) => {
                      if (ok) setRequested("");
                    });
                  } else
                    void save("schedules/", {
                      ...shared,
                      id: crypto.randomUUID(),
                      count: Number(f.get("count")),
                      interval: Number(f.get("interval")),
                    });
                }}
              >
                {kind === "simulation" && (
                  <p className="break-all">
                    Simulator preview (in-memory MAC and LAN IP test) · MAC
                    original 02:00:00:00:09:10 → proposed 02:00:00:00:09:11 →
                    restore original · LAN IP original 10.203.0.10/24 → proposed
                    10.203.0.11/24 → restore original. No physical interface
                    change.
                  </p>
                )}
                <div className="row">
                  <label>
                    Interface{" "}
                    <select required name="interface">
                      {interfaces.data.results.map((v) => (
                        <option key={v.id} value={v.id}>
                          {label(v.id)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Activity{" "}
                    <select
                      aria-label="Activity"
                      value={kind}
                      onChange={(e) => {
                        choose(e.target.value);
                        setRequested("");
                      }}
                    >
                      <option value="inventory">Read-only inventory</option>
                      <option value="simulation">In-memory simulation</option>
                      <option value="ip">Planned IP change</option>
                      <option value="mac">Planned MAC change</option>
                    </select>
                  </label>
                </div>
                <div className="row">
                  <label>
                    Start{" "}
                    <input
                      type="datetime-local"
                      aria-label="Start"
                      name="start"
                      required
                      step="1"
                    />
                  </label>
                  {planned ? (
                    <>
                      <label>
                        End{" "}
                        <input
                          type="datetime-local"
                          required
                          step="1"
                          name="end"
                        />
                      </label>
                      <div className="flex flex-wrap items-end gap-2">
                        <label>
                          Requested{" "}
                          {kind === "mac" ? "MAC" : "LAN address and prefix"}
                          <input
                            key={kind}
                            required
                            name="requested"
                            maxLength={64}
                            value={requested}
                            onChange={(e) => setRequested(e.target.value)}
                            placeholder={
                              kind === "mac"
                                ? "02:xx:xx:xx:xx:xx"
                                : "10.x.x.x/24"
                            }
                            className="block mt-1 font-mono"
                          />
                        </label>
                        <button
                          type="button"
                          className="act"
                          onClick={() =>
                            setRequested(
                              kind === "mac" ? randomMac() : randomPrivateIp(),
                            )
                          }
                        >
                          <Shuffle size={14} aria-hidden />
                          {kind === "mac"
                            ? "Randomize MAC"
                            : "Randomize private IP"}
                        </button>
                      </div>
                      <small className="w-full">
                        {kind === "mac"
                          ? "Generates a valid unicast locally-administered MAC (02:xx:…) for recording this planned window. Apply real changes locally as the OS admin."
                          : "Generates a valid RFC 1918 private /24 LAN address for recording this planned window. Apply real changes locally via OS/router admin."}
                      </small>
                      <input
                        required
                        name="reason"
                        aria-label="Reason"
                        maxLength={250}
                        placeholder="Maintenance reason"
                      />
                    </>
                  ) : (
                    <>
                      <label>
                        Runs{" "}
                        <input
                          type="number"
                          required
                          name="count"
                          min="1"
                          max="24"
                          defaultValue="1"
                        />
                      </label>
                      <label>
                        Interval (s){" "}
                        <input
                          type="number"
                          required
                          name="interval"
                          min="120"
                          max="86400"
                          defaultValue="3600"
                        />
                      </label>
                    </>
                  )}
                  <button
                    className="act"
                    disabled={!interfaces.data.count || busy}
                  >
                    {planned ? "Record window" : "Propose schedule"}
                  </button>
                </div>
              </form>
              {!interfaces.data.count && "Collect an interface reading first."}
              <Pages n={i} total={interfaces.data.count} go={interfacesPage} />
            </>
          ) : (
            <Result error={interfaces.error} />
          )}
          <p role="status">{notice}</p>
        </section>
      )}
      <section className="panel">
        <h2>Schedules</h2>
        {jobs.error || !jobs.data ? (
          <Result error={jobs.error} />
        ) : (
          <>
            {!jobs.data.count && "No schedules."}
            {jobs.data.results.map((s) => {
              const next = s.runs.find((r) => r.status === "pending"),
                last = s.runs
                  .filter(
                    (r) => r.status !== "pending" && r.status !== "cancelled",
                  )
                  .at(-1);
              return (
                <article className="space-y-2 line" key={s.id}>
                  <h3>
                    {s.kind === "simulation"
                      ? "In-memory simulation"
                      : "Read-only inventory"}{" "}
                    · {s.name} · {s.source}
                  </h3>
                  <p>
                    {s.cancelled
                      ? "Cancelled"
                      : s.approved
                        ? "Locally approved"
                        : next
                          ? "Local approval required"
                          : "Expired"}{" "}
                    {s.operator && " · " + s.operator}{" "}
                    {s.owner && " · Requested by user " + s.owner}
                  </p>
                  <p>
                    Next run · {next ? date(next.due) : "None"} / Last run ·{" "}
                    {last
                      ? date(last.started ?? last.due) + " · " + last.status
                      : "None"}
                  </p>
                  {admin && next && (
                    <div className="row">
                      <code className="break-all">
                        python -m python_agent.schedule --state "$STATE"
                        --schedule {s.id} {s.approved ? "" : "--approve"}{" "}
                        --watch
                      </code>
                      <button
                        className="act"
                        disabled={busy}
                        onClick={() =>
                          void save("schedules/" + s.id + "/cancel/", {})
                        }
                      >
                        Cancel schedule
                      </button>
                    </div>
                  )}
                  {s.runs
                    .filter((r) => r.status !== "pending")
                    .map((r) => (
                      <div key={r.id} className="line space-y-1">
                        <p>
                          {date(r.due)} · {r.status}{" "}
                          {r.finished && " · Finished " + date(r.finished)}
                        </p>
                        {r.event && (
                          <Link
                            to={
                              "/network?workspace=" +
                              ws +
                              "&interface_id=" +
                              s.interface +
                              "&event_id=" +
                              r.event
                            }
                          >
                            Inventory evidence
                          </Link>
                        )}
                        {r.rollback && (
                          <p>
                            Simulation only · rollback {r.rollback} · Physical
                            restoration unknown
                          </p>
                        )}
                        {r.result?.before && (
                          <details>
                            <summary>Simulation readings</summary>
                            {(["before", "observed", "after"] as const).map(
                              (k) => (
                                <p key={k}>
                                  {k} · {r.result?.[k]?.address ?? "Unknown"} ·{" "}
                                  {r.result?.[k]?.mac ?? "Unknown"}
                                </p>
                              ),
                            )}
                            {r.result.error}
                          </details>
                        )}
                      </div>
                    ))}
                </article>
              );
            })}
            <Pages total={jobs.data.count} n={n} go={go} />
          </>
        )}
      </section>
      <section className="panel">
        <h2>Maintenance windows</h2>
        {windows.data ? (
          <>
            {!windows.data.count && "No windows."}
            {windows.data.results.map((v) => (
              <p key={v.id}>
                {label(v.interface)} · {v.kind.toUpperCase()} · {date(v.start)}{" "}
                → {date(v.end)} {v.owner && " · Owner " + v.owner} {v.reason}{" "}
                {v.requested && (
                  <span className="break-all"> · Requested {v.requested}</span>
                )}{" "}
                · Actor unknown ·{" "}
                <Link to={"/network?interface_id=" + v.interface}>
                  Check observations
                </Link>
              </p>
            ))}
            <Pages n={w} total={windows.data.count} go={windowsPage} />
          </>
        ) : (
          <Result error={windows.error} />
        )}
      </section>
    </div>
  );
}
