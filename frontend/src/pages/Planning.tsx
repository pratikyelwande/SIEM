import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import MacReadings from "./MacReadings";
import { macError } from "@/lib/macPlan";
import { Shuffle } from "lucide-react";
import { networkApi, maintenance, request, message } from "@/lib/api";
import { randomMac, randomPrivateIp } from "@/lib/randomizer";
import { get, root, page, scheduled } from "@/lib/visibility";
import { date } from "@/lib/visibility";
import { Pages, Result, type Scope } from "./NetworkParts";

function localInput(offsetMinutes: number) {
  const d = new Date(Date.now() + offsetMinutes * 60000);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 19);
}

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
    [selection, selectInterface] = useState(pinned),
    [requested, setRequested] = useState(""),
    [startAt, setStartAt] = useState(() => localInput(1)),
    [endAt, setEndAt] = useState(() => localInput(61)),
    [reason, setReason] = useState(""),
    [submitted, setSubmitted] = useState<{
      kind: string;
      iface: string;
      agentId: string;
      requested: string;
      start: string;
      end: string;
    } | null>(null),
    [notice, say] = useState(""),
    [busy, wait] = useState(false);
  const interfaces = useQuery({
    queryKey: ["plan-interfaces", ws, i, pinned],
    queryFn: ({ signal }) => networkApi.inventory(i, "", pinned, signal, ws),
  });
  const selected =
    interfaces.data?.results.find((v) => v.id === selection) ??
    interfaces.data?.results[0];
  const [problem, setProblem] = useState("");
  const windows = useQuery({
    queryKey: ["windows", ws, w, pinned],
    refetchInterval: kind === "mac" ? 30000 : false,
    queryFn: ({ signal }) =>
      get(
        ws,
        "windows/?page=" +
          w +
          (pinned ? "&interface=" + encodeURIComponent(pinned) : ""),
        page(maintenance),
        signal,
      ),
  });
  const jobs = useQuery({
    queryKey: ["schedules", ws, n],
    queryFn: ({ signal }) =>
      get(ws, "schedules/?page=" + n, page(scheduled), signal),
    refetchInterval:
      kind === "simulation" || kind === "inventory" ? 10000 : false,
  });
  const planned = kind === "ip" || kind === "mac";
  const label = (id: string) => {
    const v = interfaces.data?.results.find((x) => x.id === id);
    return v
      ? v.agent_name +
          " · " +
          v.name +
          (v.source === "fixture" ? " · fixture" : "")
      : id;
  };
  async function save(action: string, body: object) {
    wait(true);
    setProblem("");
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
      await (action === "windows/" ? windows.refetch() : jobs.refetch());
      return true;
    } catch (e) {
      setProblem(message(e));
      return false;
    } finally {
      wait(false);
    }
  }
  return (
    <div className="change-workflow space-y-4" data-planned={planned}>
      {admin && (
        <section className="panel">
          <h2>
            {kind === "mac"
              ? "Plan MAC change"
              : kind === "ip"
                ? "Plan LAN IP change"
                : kind === "simulation"
                  ? "Schedule MAC simulation"
                  : "Schedule a reading"}
          </h2>
          <small>
            {planned
              ? "Save a maintenance window, then make the change locally. SIEM checks later agent readings."
              : "Approve the schedule on the enrolled machine before it starts."}{" "}
            Times use {Intl.DateTimeFormat().resolvedOptions().timeZone}.
          </small>
          {interfaces.data ? (
            <>
              <form
                onChange={() => {
                  setProblem("");
                  say("");
                }}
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
                  if (!selected || selected.id !== shared.interface) {
                    setProblem("Select the interface again.");
                    return;
                  }
                  if (kind === "mac") {
                    const error = macError(requested, selected.current.mac);
                    if (error) {
                      setProblem(error);
                      return;
                    }
                  }
                  if (
                    planned &&
                    Date.parse(instant("end")) <=
                      Math.max(Date.now(), Date.parse(shared.start))
                  ) {
                    setProblem(
                      "End must be after the start and still in the future.",
                    );
                    return;
                  }
                  if (!planned && Date.parse(shared.start) <= Date.now()) {
                    setProblem(
                      "Choose a future start with time for local approval.",
                    );
                    return;
                  }
                  if (planned) {
                    const ifaceId = String(f.get("interface") || "");
                    const targetIface = interfaces.data?.results.find(
                      (x) => x.id === ifaceId,
                    );
                    const finalReason =
                      reason.trim() ||
                      (kind === "mac"
                        ? "Planned local MAC change"
                        : "Planned local LAN IP change");
                    const startIso = instant("start");
                    const endIso = instant("end");
                    void save("windows/", {
                      ...shared,
                      start: startIso,
                      end: endIso,
                      reason: finalReason,
                      requested,
                    }).then((ok) => {
                      if (ok) {
                        setSubmitted({
                          kind,
                          iface: ifaceId,
                          agentId: targetIface?.agent_id ?? "",
                          requested,
                          start: startIso,
                          end: endIso,
                        });
                        setRequested("");
                        setReason("");
                      }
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
                    <select
                      required
                      name="interface"
                      value={selected?.id ?? ""}
                      onChange={(e) => {
                        selectInterface(e.target.value);
                        setRequested("");
                        setProblem("");
                        say("");
                      }}
                    >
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
                        say("");
                        setProblem("");
                        setRequested("");
                        setSubmitted(null);
                      }}
                    >
                      <option value="inventory">Read-only inventory</option>
                      <option value="simulation">In-memory simulation</option>
                      <option value="ip">Planned IP change</option>
                      <option value="mac">Planned MAC change</option>
                    </select>
                  </label>
                </div>
                {planned && selected && (
                  <div className="plan-current">
                    <span>
                      Last observed {kind === "mac" ? "MAC" : "LAN addresses"}
                    </span>
                    <strong className="host-private">
                      {kind === "mac"
                        ? (selected.current.mac ?? "Unknown")
                        : selected.current.addresses
                            .map((v) => v.value)
                            .join(", ") || "Unknown"}
                    </strong>
                    <small>
                      {date(selected.current.observed)} ·{" "}
                      {Date.now() - Date.parse(selected.current.observed) >
                      300000
                        ? "Stale reading"
                        : "Agent reading"}
                    </small>
                  </div>
                )}
                <div className="row plan-fields">
                  <label>
                    Start{" "}
                    <input
                      type="datetime-local"
                      aria-label="Start"
                      name="start"
                      required
                      step="1"
                      value={startAt}
                      onChange={(e) => setStartAt(e.target.value)}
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
                          value={endAt}
                          onChange={(e) => setEndAt(e.target.value)}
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
                      <details className="w-full"><summary>About generated values</summary><small>
                        {kind === "mac"
                          ? "Generates a valid unicast locally-administered MAC (02:xx:…) to record in this planned window. Start, End, and Reason are pre-filled with defaults so you can submit right away. Real interface changes are applied locally by the OS admin (never executed by the browser)."
                          : "Generates a valid RFC 1918 private /24 LAN address to record in this planned window. Start, End, and Reason are pre-filled with defaults so you can submit right away. Real interface changes are applied locally via OS/router admin."}
                      </small></details>
                      <label className="w-full max-w-md">
                        Maintenance reason{" "}
                        <input
                          name="reason"
                          aria-label="Reason"
                          maxLength={250}
                          value={reason}
                          onChange={(e) => setReason(e.target.value)}
                          placeholder={
                            kind === "mac"
                              ? "Planned local MAC change"
                              : "Planned local LAN IP change"
                          }
                          className="block w-full mt-1"
                        />
                      </label>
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
                  <div className="w-full flex flex-wrap items-center gap-3 pt-1">
                    <button
                      type="submit"
                      className="act act-primary"
                      disabled={!interfaces.data.count || busy}
                    >
                      {planned
                        ? kind === "mac"
                          ? "Submit planned MAC"
                          : "Submit planned IP"
                        : "Propose schedule"}
                    </button>
                    {planned && (
                      <button
                        type="button"
                        className="act"
                        onClick={() => {
                          choose("simulation");
                          setSubmitted(null);
                        }}
                      >
                        Switch to simulator
                      </button>
                    )}
                  </div>
                </div>
              </form>
              {submitted && (
                <div
                  role="status"
                  className="rounded-xl border border-teal-500/40 bg-teal-500/10 p-4 space-y-2 text-sm"
                >
                  <p className="font-semibold">
                    Planned {submitted.kind === "mac" ? "MAC" : "LAN IP"}{" "}
                    submitted &amp; recorded in Maintenance windows
                  </p>
                  <p className="font-mono break-all">
                    Requested: {submitted.requested} ·{" "}
                    {date(submitted.start)} → {date(submitted.end)}
                  </p>
                  <small className="block">
                    SIEM never modifies a live network interface from the
                    browser. Apply the change locally as the authorized OS/router
                    administrator, then compare before/after observations in
                    Identity history.
                  </small>
                  <div className="flex flex-wrap gap-3 pt-1">
                    <Link
                      to={"/network?interface_id=" + submitted.iface}
                    >
                      Open Identity history
                    </Link>
                    {submitted.agentId && (
                      <Link to={"/agents/" + submitted.agentId + "/lab"}>
                        Test in simulator
                      </Link>
                    )}
                  </div>
                </div>
              )}
              {!interfaces.data.count && "Collect an interface reading first."}
              <Pages n={i} total={interfaces.data.count} go={interfacesPage} />
            </>
          ) : (
            <Result error={interfaces.error} />
          )}
          {problem && (
            <p role="alert" className="text-amber-300">
              {problem}
            </p>
          )}
          {notice && !problem && <p role="status">{notice}</p>}
        </section>
      )}
      <details className="panel schedule-log" open={!planned}>
        <summary>Schedules{jobs.data && " · " + jobs.data.count}</summary>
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
      </details>
      <details className="panel maintenance-log" open={planned}>
        <summary>
          Maintenance windows{windows.data && " · " + windows.data.count}
        </summary>
        {windows.data ? (
          <>
            {!windows.data.count && "No windows."}
            {windows.data.results.map((v) => (
              <article className="line space-y-2" key={v.id}>
                <MacReadings window={v} />
                <p>
                  {label(v.interface)} · {v.kind.toUpperCase()} ·{" "}
                  {date(v.start)} → {date(v.end)}{" "}
                  {v.owner && " · Owner " + v.owner} {v.reason}{" "}
                  {v.requested && !v.readings && (
                    <span className="break-all">
                      {" "}
                      · Requested {v.requested}
                    </span>
                  )}{" "}
                  · Actor unknown ·{" "}
                  <Link to={"/network?interface_id=" + v.interface}>
                    Check observations
                  </Link>
                </p>
              </article>
            ))}
            <Pages n={w} total={windows.data.count} go={windowsPage} />
          </>
        ) : (
          <Result error={windows.error} />
        )}
      </details>
    </div>
  );
}
