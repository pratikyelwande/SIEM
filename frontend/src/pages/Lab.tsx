import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { labApi, message, type LabChange } from "@/lib/api";

type Page = Awaited<ReturnType<typeof labApi.list>>;
const link = "text-teal-300 hover:underline";
const dim = "text-zinc-400";
const panel = "rounded-lg border border-zinc-800 p-4 space-y-3 min-w-0";
const control = "p-2 rounded border border-zinc-700 bg-zinc-900 block mt-1";
const stamp = (s: string) => new Date(s).toLocaleString();
const labels: Record<LabChange["status"], string> = {
  requested: "Awaiting local approval",
  approved: "Approved",
  running: "Running",
  cancel_requested: "Stopping after restore",
  cancelled: "Cancelled",
  expired: "Expired",
  failed: "Failed",
  restore_required: "Restoration unverified",
  restored: "Restoration verified",
};
function Reading({
  title,
  value,
}: {
  title: string;
  value: LabChange["original"];
}) {
  return (
    <div className="min-w-0">
      <p className={dim}>{title}</p>
      {value ? (
        <div className="font-mono break-all">
          {value.address}
          <br />
          {value.mac}
        </div>
      ) : (
        "Unavailable"
      )}
    </div>
  );
}

function LocalApproval({ row }: { row: LabChange }) {
  const [status, say] = useState("");
  const command =
    'python -m python_agent.lab --state "${STATE:?Set STATE to your enrolled directory}" --request ' +
    row.request_id +
    " --simulate-once";
  return (
    <section className="rounded-xl border border-teal-500/40 p-4 space-y-3">
      <h4 className="font-semibold">Confirm on the enrolled machine</h4>
      <p>
        Open a local terminal in the repository. Set <code>STATE</code> to this
        agent’s existing enrollment directory. Review the request and type the
        confirmation before {stamp(row.expires)}.
      </p>
      <code className="block break-all">{command}</code>
      <Button
        type="button"
        variant="outline"
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(command);
            say("Command copied. Review it in the local terminal.");
          } catch {
            say(
              "Select and copy the command above. Clipboard access is unavailable.",
            );
          }
        }}
      >
        Copy simulation command
      </Button>
      <p role="status">{status}</p>
      <p className={dim}>
        This runs one in-memory cycle. The enrolled machine’s MAC and IP stay
        unchanged.
      </p>
    </section>
  );
}
function RecordView({
  row,
  admin,
  busy,
  cancel,
}: {
  row: LabChange;
  admin: boolean;
  busy: boolean;
  cancel: () => void;
}) {
  const frozen = row.status === "restore_required";
  const end = row.finished
    ? Date.parse(row.finished)
    : row.status === "expired"
      ? Date.parse(row.expires)
      : Date.now();
  const elapsed = Math.max(
    0,
    Math.floor((end - Date.parse(row.created)) / 1000),
  );
  const completed = row.runs.filter((r) => r.status === "restored").length;
  const failures = row.runs.filter((r) =>
    ["failed", "restore_required"].includes(r.status),
  ).length;
  return (
    <article className={panel}>
      <div className="flex flex-wrap gap-2 items-center">
        <h3
          className={
            "font-medium text-base mr-auto " +
            (frozen || row.status === "failed"
              ? "text-amber-300"
              : row.status === "restored"
                ? "text-teal-300"
                : "")
          }
        >
          {labels[row.status]}
        </h3>
        <span>
          {row.backend === "simulator" ? "Simulation" : "Disposable namespace"}{" "}
          · {row.interface}
        </span>
        {admin && ["requested", "approved", "running"].includes(row.status) && (
          <Button variant="outline" onClick={cancel} disabled={busy}>
            Cancel test
          </Button>
        )}
      </div>
      <p className="font-mono break-all text-xs">{row.request_id}</p>
      <p>
        {completed}/{row.cycles} verified cycles · {failures} failed or
        unverified · {elapsed}s elapsed
        {row.cycles > 1 && " · " + row.interval_seconds + "s interval"}
      </p>
      <p className={dim}>
        Requested {stamp(row.created)}
        {row.requester && " by user " + row.requester} · Deadline{" "}
        {stamp(row.expires)}
        {row.approved && (
          <>
            {" "}
            · Approved {stamp(row.approved)} {row.operator}
          </>
        )}
        {row.cancelled && (
          <>
            {" "}
            · Cancelled {stamp(row.cancelled)}
            {row.cancelled_by && " by user " + row.cancelled_by}
          </>
        )}
        {row.finished && <> · Closed {stamp(row.finished)}</>}
      </p>
      {admin && row.status === "expired" && !row.runs.length && (
        <p>
          The approval deadline passed before any run. Request a new test when
          you have the local terminal ready.
        </p>
      )}
      {admin &&
        row.status === "requested" &&
        row.backend === "simulator" &&
        row.cycles === 1 && <LocalApproval row={row} />}
      {admin && row.status === "requested" && (
        <details>
          <summary className={link + " cursor-pointer"}>
            Local approval instructions · private policy file
          </summary>
          <p>
            On the enrolled machine, preview the request with the agent’s state
            directory. Check the agent ID and deadline. Save the matching policy
            below as lab-approval.json in that directory with permissions 0600.
            Review the risk before using --approve and confirming locally.
          </p>
          <code className="break-all">
            python -m python_agent.lab --state &quot;$STATE&quot; --request{" "}
            {row.request_id}
          </code>
          <pre className="whitespace-pre-wrap break-all text-xs bg-zinc-900 p-3 mt-2">
            {JSON.stringify(
              {
                request_id: row.request_id,
                backend: row.backend,
                profile: row.profile,
                interface: row.interface,
                cycles: row.cycles,
                interval_seconds: row.interval_seconds,
              },
              null,
              2,
            )}
          </pre>
        </details>
      )}
      {frozen && (
        <p role="alert" className="text-amber-300">
          Further tests are locked. Check the local receipt and recover it if
          available. Keep the lab isolated until restoration is verified.
        </p>
      )}
      {row.runs.map((r) => (
        <section
          key={r.number}
          className="border-t border-zinc-800 pt-3 space-y-2"
        >
          <p>
            Cycle {r.number} · {labels[r.status]} · Rollback{" "}
            {r.rollback.replace("_", " ")}
            {r.result && " · " + r.result.elapsed_ms + " ms"}
            {r.result?.error && " · Error during " + r.result.error}
          </p>
          <p className={dim}>
            {stamp(r.started)}
            {r.finished && " – " + stamp(r.finished)}
          </p>
          {admin && r.result && (
            <div className="grid gap-2 md:grid-cols-3">
              <Reading title="Before" value={r.result.before} />
              <Reading title="Observed during test" value={r.result.observed} />
              <Reading title="After restore" value={r.result.after} />
            </div>
          )}
        </section>
      ))}
    </article>
  );
}

function useLabTests(id: string) {
  const [page, go] = useState(1);
  const [version, refresh] = useState(0);
  const [data, setData] = useState<Page>();
  const [failure, fail] = useState("");
  const [issue, showIssue] = useState("");
  const [busy, setBusy] = useState(false);
  const [accepted, accept] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    let timer: number;
    async function load() {
      try {
        const result = await labApi.list(
          id,
          page,
          AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]),
        );
        if (!controller.signal.aborted) {
          setData(result);
          fail("");
        }
      } catch (e) {
        if (!controller.signal.aborted) {
          fail(message(e));
          setData(undefined);
        }
      } finally {
        if (!controller.signal.aborted) timer = window.setTimeout(load, 5000);
      }
    }
    void load();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [id, page, version]);
  async function save(action: () => Promise<LabChange>) {
    setBusy(true);
    showIssue("");
    try {
      const row = await action();
      setData((prior) => {
        if (!prior) return prior;
        const present = prior.results.some(
          (r) => r.request_id === row.request_id,
        );
        return {
          ...prior,
          count: prior.count + (present ? 0 : 1),
          results: present
            ? prior.results.map((r) =>
                r.request_id === row.request_id ? row : r,
              )
            : [row, ...prior.results].slice(0, 25),
        };
      });
      accept(false);
    } catch (e) {
      showIssue(message(e));
    } finally {
      setBusy(false);
      refresh((x) => x + 1);
    }
  }
  function move(next: number) {
    setData(undefined);
    go(next);
    accept(false);
  }
  const locked = data?.results.find((r) =>
    [
      "requested",
      "approved",
      "running",
      "cancel_requested",
      "restore_required",
    ].includes(r.status),
  );
  return {
    page,
    move,
    data,
    refresh,
    failure,
    issue,
    accepted,
    accept,
    busy,
    save,
    locked,
  };
}

function SingleTest({ id }: { id: string }) {
  const { data, failure, issue, locked, busy, save, accept, accepted } =
    useLabTests(id);
  const [selected, select] = useState("");
  const current =
    locked ?? data?.results.find((r) => r.request_id === selected);
  const activeId = locked?.request_id;
  useEffect(() => {
    // Follow a pending request through restoration even after reopening the dialog.
    if (activeId) select(activeId);
  }, [activeId]);

  if (failure) return <p role="alert">{failure}</p>;
  if (!data) return <p role="status">Loading agent…</p>;
  if (!data.admin) return <p>Administrator access required.</p>;

  return (
    <div className="min-w-0 space-y-4 text-sm">
      <p className="break-all">{data.name} · siemlab0 · In memory</p>
      {issue && <p role="alert">{issue}</p>}
      {current && (
        <RecordView
          key={current.request_id}
          row={current}
          admin={data.admin}
          busy={busy}
          cancel={() => {
            select(current.request_id);
            void save(() => labApi.cancel(id, current.request_id));
          }}
        />
      )}
      {!data.active ? (
        <p>Agent credential revoked. Tests disabled.</p>
      ) : (
        !locked && (
          <>
            <div className="grid sm:grid-cols-2 gap-3 rounded-lg border p-3">
              <Reading title="Original" value={data.original} />
              <Reading title="Proposed" value={data.proposed} />
            </div>
            <label className="flex gap-2 items-start">
              <input
                type="checkbox"
                className="mt-1"
                checked={accepted}
                onChange={(e) => accept(e.target.checked)}
              />
              I have permission to run this isolated simulation.
            </label>
            <Button
              type="button"
              disabled={!accepted || busy || !data.original || !data.proposed}
              onClick={() => {
                const request_id = crypto.randomUUID();
                select(request_id);
                void save(() =>
                  labApi.propose(id, {
                    request_id,
                    backend: "simulator",
                    cycles: 1,
                    interval_seconds: 5,
                    acknowledge: true,
                  }),
                );
              }}
            >
              Request one simulation
            </Button>
            {(!data.original || !data.proposed) && (
              <p>Simulation profile unavailable.</p>
            )}
          </>
        )
      )}
      <Link className={link + " block"} to={"/agents/" + id + "/lab"}>
        All tests and history
      </Link>
    </div>
  );
}

export function SimulateNow({ id }: { id: string }) {
  return (
    <Dialog>
      <DialogTrigger className="ui-btn-accent">Simulate MAC now</DialogTrigger>
      <DialogContent className="max-h-[90dvh] w-[calc(100%-1.5rem)] max-w-xl overflow-y-auto rounded-lg p-4 sm:p-6">
        <DialogTitle className="pr-7">One-time MAC simulation</DialogTitle>
        <DialogDescription>
          Confirm locally within 15 minutes to test a temporary MAC and LAN IP
          once, then verify rollback. No schedule is created. Your network
          settings stay unchanged.
        </DialogDescription>
        <SingleTest id={id} />
      </DialogContent>
    </Dialog>
  );
}

function AgentLab({ id }: { id: string }) {
  const {
    page,
    move,
    data,
    refresh,
    failure,
    issue,
    accepted,
    accept,
    busy,
    save,
    locked,
  } = useLabTests(id);
  const [backend, setBackend] = useState<LabChange["backend"]>("simulator");
  const [cycles, setCycles] = useState(1);
  const [interval, setIntervalSeconds] = useState(5);
  return (
    <div className="space-y-5 text-sm">
      <header className="flex gap-3 items-center flex-wrap">
        <h1 className="text-2xl font-semibold mr-auto">Lab tests</h1>
        <Link className={link} to="/agents">
          Agents
        </Link>
        <Link className={link} to={"/agents/" + id + "/health"}>
          Host health
        </Link>
        <Link className={link} to={"/network?agent_id=" + id}>
          Interfaces
        </Link>
        <Button variant="outline" onClick={() => refresh((x) => x + 1)}>
          Refresh
        </Button>
      </header>
      {(issue || failure) && (
        <p role="alert" className="text-amber-300">
          {failure || issue}
        </p>
      )}
      {!data && !failure && <p role="status">Loading tests…</p>}
      {data && (
        <>
          <p className="break-all">
            {data.name} · {data.admin ? "Administrator" : "Read-only history"}
          </p>
          {data.admin && page === 1 && (
            <section className={panel}>
              <h2 className="text-lg font-medium">MAC and LAN IP simulation</h2>
              <p className={dim}>
                Request a test, confirm locally, then check rollback below. The
                simulator uses a fixed profile on siemlab0.
              </p>
              <div className="grid sm:grid-cols-2 gap-3">
                <Reading title="Original" value={data.original} />
                <Reading title="Proposed" value={data.proposed} />
              </div>
              {!data.active ? (
                <p>Agent credential revoked. Tests disabled.</p>
              ) : locked ? (
                <p role="status">
                  {data.results.some((r) => r.status === "requested")
                    ? "A test is waiting for local approval. Follow the instructions below or cancel the request."
                    : "A test is active or awaiting recovery. Check its history below."}
                </p>
              ) : (
                <form
                  className="space-y-4"
                  onChange={() => accept(false)}
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (accepted && !busy)
                      void save(() =>
                        labApi.propose(id, {
                          request_id: crypto.randomUUID(),
                          backend,
                          cycles,
                          interval_seconds: interval,
                          acknowledge: true,
                        }),
                      );
                  }}
                >
                  <div className="flex flex-wrap gap-4">
                    <label>
                      Environment
                      <select
                        className={control}
                        value={backend}
                        onChange={(e) =>
                          setBackend(
                            e.target.value === "simulator"
                              ? "simulator"
                              : "namespace",
                          )
                        }
                      >
                        <option value="simulator">In-memory simulation</option>
                        <option disabled value="namespace">
                          Linux namespace · requires isolated validation
                        </option>
                      </select>
                    </label>
                    <label>
                      Cycles
                      <select
                        className={control}
                        value={cycles}
                        onChange={(e) => setCycles(Number(e.target.value))}
                      >
                        {[1, 2, 3].map((n) => (
                          <option key={n}>{n}</option>
                        ))}
                      </select>
                    </label>
                    {cycles > 1 && (
                      <label>
                        Interval in seconds
                        <input
                          className={control}
                          type="number"
                          min="5"
                          max="30"
                          required
                          value={interval || ""}
                          onChange={(e) =>
                            setIntervalSeconds(Number(e.target.value))
                          }
                        />
                      </label>
                    )}
                  </div>
                  <p className="text-amber-200">
                    Local approval expires in 15 minutes. The Linux namespace
                    option is disabled pending isolated validation.
                  </p>
                  <label className="flex gap-2 items-start">
                    <input
                      type="checkbox"
                      className="mt-1"
                      checked={accepted}
                      onChange={(e) => {
                        e.stopPropagation();
                        accept(e.target.checked);
                      }}
                    />
                    I understand the risks and have permission to use this
                    isolated lab.
                  </label>
                  <Button type="submit" disabled={!accepted || busy}>
                    Request test
                  </Button>
                </form>
              )}
            </section>
          )}
          <div className="flex items-center gap-3 flex-wrap">
            <h2 className="font-medium text-lg mr-auto">
              Test history · {data.count}
            </h2>
            <span className={dim}>Page {page} · Refreshes every 5s</span>
            {page > 1 && (
              <Button variant="outline" onClick={() => move(page - 1)}>
                Previous
              </Button>
            )}
            {page * 25 < data.count && (
              <Button variant="outline" onClick={() => move(page + 1)}>
                Next
              </Button>
            )}
          </div>
          {!data.results.length && <p>No requests on this page.</p>}
          {data.results.map((row) => (
            <RecordView
              key={row.request_id}
              row={row}
              admin={data.admin}
              busy={busy}
              cancel={() => void save(() => labApi.cancel(id, row.request_id))}
            />
          ))}
        </>
      )}
    </div>
  );
}

export default function Lab() {
  const { id = "" } = useParams();
  return <AgentLab key={id} id={id} />;
}
