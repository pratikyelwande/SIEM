import { useState } from "react";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { useAppSelector } from "@/store/hooks";
import {
  learningApi,
  families,
  message,
  type Family,
  type LearningAction,
  type TrainingPage,
} from "@/lib/api";

type Run = TrainingPage["results"][number];
type Version = NonNullable<Run["model"]>;
type Metrics = Version["candidate"]["fresh"];
const names: Record<Family, string> = {
  logistic: "Logistic regression",
  mlp: "MLP",
  autoencoder: "Autoencoder",
  lstm: "LSTM",
  transformer: "Transformer",
};
const panel = "rounded-lg border border-zinc-800 p-4 space-y-3 min-w-0";
const field =
  "bg-zinc-900 rounded-md border border-zinc-700 px-3 py-2 max-w-full";
const muted = "text-zinc-400";
const date = (at: string) => new Date(at).toLocaleString();
const percent = (x: number) => (100 * x).toFixed(1) + "%";
const short = (v: string | null) => (v ? v.slice(0, 12) : "None");

function Comparison({ model }: { model: Version }) {
  const sets = ["holdout", "fresh"] as const;
  function row(label: string, value: Metrics) {
    return (
      <tr key={label} className="border-t border-zinc-800">
        <th className="font-normal py-2 pr-3">{label}</th>
        <td>{value.n}</td>
        <td>{percent(value.macro_f1)}</td>
        <td>{percent(value.recall)}</td>
        <td>{percent(value.average_precision)}</td>
        <td>
          {value.false_alerts} ({percent(value.fpr)})
        </td>
        <td>{value.p95_ms.toFixed(3)} ms</td>
      </tr>
    );
  }
  const c = model.card;
  return (
    <>
      <div className="overflow-x-auto">
        <table className="w-full text-left tabular-nums whitespace-nowrap [&_td]:pr-5 [&_th]:pr-5">
          <thead className={muted}>
            <tr>
              <th>Evaluation</th>
              <th>Rows</th>
              <th>Macro F1</th>
              <th>Recall</th>
              <th>Avg. precision</th>
              <th>False positives</th>
              <th>p95</th>
            </tr>
          </thead>
          <tbody>
            {sets.map((k) => {
              const title = k === "fresh" ? "Recent" : "Fixed";
              return [
                row(title + " · Candidate", model.candidate[k]),
                model.champion && row(title + " · Champion", model.champion[k]),
              ];
            })}
          </tbody>
        </table>
      </div>
      <p className={muted}>
        Compared with{" "}
        {model.compared ? short(model.compared) : "no prior champion"} ·
        Threshold {c.threshold.toPrecision(4)} · {c.fit_rows} training windows
      </p>
      <div className="grid sm:grid-cols-2 gap-4">
        <div>
          <p>
            {c.objective} · {c.loss.length}{" "}
            {c.loss.length === 1 ? "measurement" : "epochs"}
          </p>
          <p className="tabular-nums">
            {c.loss[0].toPrecision(4)}
            {c.loss.length > 1 &&
              " → " + c.loss[c.loss.length - 1].toPrecision(4)}
          </p>
          {c.loss.length > 1 && (
            <div
              className="flex gap-1 h-10 items-end mt-2"
              aria-label="Training loss by epoch"
            >
              {c.loss.map((v, i) => (
                <span
                  key={i}
                  title={"Epoch " + (i + 1) + " · " + v.toPrecision(5)}
                  className="bg-teal-400/70 flex-1"
                  style={{
                    height: (100 * v) / Math.max(...c.loss, 1e-10) + "%",
                  }}
                />
              ))}
            </div>
          )}
        </div>
        <div>
          <p>
            {c.seconds.toFixed(2)}s fit and evaluation ·{" "}
            {c.cpu_seconds.toFixed(2)}s CPU
          </p>
          <p>{c.peak_mb.toFixed(1)} MiB peak RAM</p>
          <p className={muted}>
            {c.features} · Seed {c.seed}
          </p>
        </div>
      </div>
      <details>
        <summary className="cursor-pointer text-teal-300">
          Class and host results
        </summary>
        {sets.map((k) => {
          const m = model.candidate[k];
          return (
            <div key={k} className="mt-3 space-y-1">
              <h4 className="font-medium">
                {k === "fresh" ? "Recent validation" : "Fixed holdout"} ·
                Majority baseline F1 {percent(m.majority_f1)}
              </h4>
              {m.rule_f1 !== undefined && (
                <p>
                  Reviewed rule alerts {m.n} · False alerts{" "}
                  {m.rule_false_alerts} · Rule macro F1 {percent(m.rule_f1)}.
                  Candidate flags {m.predicted_alerts} · False alerts{" "}
                  {m.false_alerts}.
                  {m.detection_delay_seconds != null &&
                    ` Median detection window ${m.detection_delay_seconds.toFixed(1)} s.`}
                  {m.eval_cpu_ms !== undefined &&
                    ` Eval CPU ${m.eval_cpu_ms.toFixed(1)} ms`}
                  {m.max_rss_kib !== undefined &&
                    ` · Peak RSS ${(m.max_rss_kib / 1024).toFixed(1)} MiB`}
                </p>
              )}
              {(["confirmed", "false_positive"] as const).map((label) => {
                const s = m[label];
                return (
                  <p key={label}>
                    {label.replace("_", " ")} · {s.support} samples · Precision{" "}
                    {percent(s.precision)} · Recall {percent(s.recall)} · F1{" "}
                    {percent(s.f1)}
                  </p>
                );
              })}
              {Object.entries(m.hosts).map(([host, h]) => (
                <p key={host} className={muted}>
                  Group {host} · {h.n} rows · Macro F1 {percent(h.macro_f1)} ·{" "}
                  {h.false_per_observed_day.toFixed(2)} false positives per
                  observed day
                </p>
              ))}
            </div>
          );
        })}
      </details>
    </>
  );
}

function Attempt({
  run: r,
  data,
  busy,
  act,
}: {
  run: Run;
  data: TrainingPage;
  busy: boolean;
  act: (body: LearningAction) => void;
}) {
  const model = r.model,
    manifest = r.manifest,
    drift = r.drift;
  const canApprove =
    data.admin &&
    data.enabled &&
    model &&
    model.verdict === "passed" &&
    data.latest === model.version &&
    r.generation === data.generation;
  const active = ["queued", "running"].includes(r.status);
  return (
    <article className={panel}>
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="text-base font-medium mr-auto capitalize">
          {r.status} {model && "· " + model.verdict}
        </h3>
        <span className={muted}>
          {date(r.created)} · {r.scheduled ? "Scheduled" : "Manual"} · Attempts{" "}
          {r.attempts}
        </span>
        {data.admin && active && (
          <Button
            variant="outline"
            disabled={busy || r.cancel_requested}
            onClick={() => act({ action: "cancel", run: r.id })}
          >
            {r.cancel_requested ? "Stopping…" : "Cancel job"}
          </Button>
        )}
        {data.admin &&
          data.enabled &&
          r.status === "failed" &&
          r.attempts < 3 && (
            <Button
              variant="outline"
              disabled={busy}
              onClick={() => act({ action: "retry", run: r.id })}
            >
              Retry job
            </Button>
          )}
      </div>
      {!model && r.reason && <p className="text-amber-200">{r.reason}</p>}
      {drift && (
        <>
          <p>
            {drift.eligible} eligible · {drift.fresh} new · Drift {drift.status}{" "}
            {drift.shift !== null &&
              "· " + drift.shift.toFixed(3) + " against " + drift.threshold}
          </p>
          {Object.keys(drift.excluded).length > 0 && (
            <p className={muted}>
              Excluded ·{" "}
              {Object.entries(drift.excluded)
                .map(([k, n]) => n + " " + k.replace(/_/g, " "))
                .join(" · ")}
            </p>
          )}
        </>
      )}
      {manifest && (
        <details>
          <summary className="cursor-pointer text-teal-300">
            Dataset {short(r.snapshot)} · {manifest.rows} rows
          </summary>
          <p className="break-all font-mono text-xs mt-2">{r.snapshot}</p>
          <p>
            {manifest.provenance} · {manifest.license}
          </p>
          <p className={muted}>
            {manifest.features} · {manifest.labels} · {manifest.split}
          </p>
          {Object.entries(manifest.splits).map(([name, s]) => (
            <p key={name}>
              {name} · {s.n} rows · {s.positive} confirmed · {s.hosts} groups ·{" "}
              {new Date(s.start * 1000).toLocaleDateString()} –{" "}
              {new Date(s.end * 1000).toLocaleDateString()}
            </p>
          ))}
        </details>
      )}
      {model && (
        <>
          <p className="text-xs font-mono break-all">Version {model.version}</p>
          {model.reasons.length > 0 && (
            <p className="text-amber-200">
              Blocked · {model.reasons.join(" / ")}
            </p>
          )}
          <Comparison model={model} />
          {canApprove && (
            <Button
              disabled={busy}
              onClick={() => {
                if (
                  window.confirm(
                    "Approve " +
                      short(model.version) +
                      " for this " +
                      data.source +
                      " workspace after reviewing both evaluations?",
                  )
                )
                  act({
                    action: "approve",
                    version: model.version,
                    generation: data.generation,
                    acknowledge: true,
                  });
              }}
            >
              Approve candidate
            </Button>
          )}
        </>
      )}
    </article>
  );
}

function Workspace({
  workspace,
  family,
}: {
  workspace: number;
  family: Family;
}) {
  const [page, go] = useState(1),
    [history, goHistory] = useState(1);
  const [busy, setBusy] = useState(false),
    [error, fail] = useState(""),
    [notice, tell] = useState("");
  const query = useQuery({
    queryKey: ["models", workspace, family, page, history],
    queryFn: ({ signal }) =>
      learningApi.history(
        workspace,
        family,
        page,
        history,
        AbortSignal.any([signal, AbortSignal.timeout(15000)]),
      ),
    refetchInterval: 6000,
    retry: false,
  });
  const data = query.data;
  if (query.error)
    return (
      <div role="alert">
        {message(query.error)}{" "}
        <Button variant="outline" onClick={() => void query.refetch()}>
          Retry
        </Button>
      </div>
    );
  if (!data) return <p role="status">Loading training history…</p>;
  const { active, config } = data;
  async function act(body: LearningAction | "probe") {
    if (busy) return;
    setBusy(true);
    fail("");
    tell("");
    try {
      if (body === "probe") {
        const sample = await learningApi.score(workspace, family);
        if (sample.version !== active) throw new Error();
        tell(
          "Test score " +
            sample.score.toPrecision(4) +
            " · Threshold " +
            sample.threshold.toPrecision(4) +
            " · " +
            short(sample.version),
        );
      } else {
        await learningApi.action(workspace, family, body);
        go(1);
        goHistory(1);
      }
      await query.refetch();
    } catch (e) {
      fail(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      {data.source === "synthetic" ? (
        <p className="text-amber-200">
          Synthetic workspace · Generated examples only. These scores cannot be
          applied to real incidents.
        </p>
      ) : (
        <p className={muted}>
          Local incident triage · Only resolved incidents with consistent human
          reviews are eligible.{" "}
          <Link className="text-teal-300" to="/incidents">
            Review incidents
          </Link>
        </p>
      )}
      {error && (
        <p role="alert" className="text-amber-200">
          {error}
        </p>
      )}
      <div className="grid lg:grid-cols-2 gap-4">
        <section className={panel}>
          <h2 className="font-medium text-base">Active model</h2>
          <p className="font-mono break-all">{active || "No approved model"}</p>
          {active && (
            <>
              <p>
                Generation {data.generation} ·{" "}
                {data.checks.filter((c) => c.probe).length} test checks ·{" "}
                {data.checks.filter((c) => !c.probe).length} incident scores ·{" "}
                {data.checks.filter((c) => c.score === null).length} failures
              </p>
              {data.checks[0] && (
                <p className={muted}>
                  Last{" "}
                  {data.checks[0].probe
                    ? "synthetic check"
                    : "incident request"}{" "}
                  {date(data.checks[0].at)} ·{" "}
                  {data.checks[0].latency_ms.toFixed(1)} ms
                </p>
              )}
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  disabled={busy}
                  onClick={() => void act("probe")}
                >
                  Test active model
                </Button>
                {data.admin && (
                  <Button
                    variant="outline"
                    disabled={busy}
                    onClick={() => {
                      if (
                        window.confirm(
                          "Roll back " +
                            short(active) +
                            " to the previous approved version? The first rollback without a predecessor disables scoring.",
                        )
                      )
                        void act({
                          action: "rollback",
                          version: active,
                          generation: data.generation,
                          acknowledge: true,
                        });
                    }}
                  >
                    Roll back
                  </Button>
                )}
              </div>
              {notice && <p role="status">{notice}</p>}
            </>
          )}
        </section>
        <section className={panel}>
          <h2 className="font-medium text-base">
            Training · {data.enabled ? "Enabled" : "Disabled"}
          </h2>
          <p className={muted}>
            {data.due
              ? "Next scheduled check " + date(data.due)
              : "No scheduled checks"}{" "}
            · {config.min_rows} reviewed rows minimum · {config.min_fresh} fresh
          </p>
          {data.admin ? (
            <>
              <form
                key={data.hours + "-" + data.enabled}
                className="flex gap-3 items-end flex-wrap"
                onSubmit={(e) => {
                  e.preventDefault();
                  const f = new FormData(e.currentTarget);
                  const enabled = f.get("enabled") === "on";
                  if (
                    window.confirm(
                      enabled
                        ? "Authorize this workspace’s reviewed data for training with the selected schedule? Deployment needs separate approval."
                        : "Disable training and stop any pending work for this family?",
                    )
                  )
                    void act({
                      action: "configure",
                      enabled,
                      hours: Number(f.get("hours")),
                      acknowledge: true,
                    });
                }}
              >
                <label className="py-2">
                  <input
                    type="checkbox"
                    name="enabled"
                    defaultChecked={data.enabled}
                  />{" "}
                  Enable training
                </label>
                <label>
                  Hours (0 for manual)
                  <input
                    className={field + " block w-24 mt-1"}
                    name="hours"
                    type="number"
                    min={0}
                    max={720}
                    required
                    defaultValue={data.hours}
                  />
                </label>
                <Button disabled={busy} variant="outline">
                  Save policy
                </Button>
              </form>
              <Button
                disabled={
                  busy ||
                  !data.enabled ||
                  data.results.some((r) =>
                    ["running", "queued"].includes(r.status),
                  )
                }
                onClick={() => void act({ action: "queue" })}
              >
                Queue evaluation
              </Button>
            </>
          ) : (
            <p>Read-only training history</p>
          )}
        </section>
      </div>
      <details className={panel}>
        <summary className="cursor-pointer">
          Release gates · {config.version}
        </summary>
        <p>
          Both sets need macro F1 ≥ {percent(config.min_f1)}, recall ≥{" "}
          {percent(config.min_recall)} and false positive rate ≤{" "}
          {percent(config.max_fpr)}. Maximum regression{" "}
          {percent(config.max_regression)}. p95 ≤ {config.max_latency_ms} ms.
          Peak memory ≤ {config.max_rss_mb} MiB.
        </p>
        <p>
          Metrics describe previously alerted incidents. A model passing both
          sets still requires administrator approval.
        </p>
      </details>
      <div className="flex flex-wrap gap-2 items-center">
        <h2 className="text-lg mr-auto">Training runs · {data.count}</h2>
        <Button variant="outline" onClick={() => void query.refetch()}>
          Refresh
        </Button>
        {page > 1 && (
          <Button variant="outline" onClick={() => go(page - 1)}>
            Previous
          </Button>
        )}
        {page * 25 < data.count && (
          <Button variant="outline" onClick={() => go(page + 1)}>
            Next
          </Button>
        )}
      </div>
      {!data.count && (
        <p>
          No training runs yet. A worker evaluates queued and scheduled jobs.
        </p>
      )}
      {data.results.map((run) => (
        <Attempt key={run.id} run={run} data={data} act={act} busy={busy} />
      ))}
      <section className={panel}>
        <h2 className="font-medium text-base">
          Deployment history · {data.deployment_count}
        </h2>
        {!data.deployment_count && <p>No deployments yet.</p>}
        {data.deployments.map((d) => (
          <p key={d.generation} className="break-words">
            {date(d.at)} · {d.action} · Administrator {d.actor} ·{" "}
            {short(d.previous)} → {short(d.current)}
          </p>
        ))}
        {history > 1 && (
          <Button variant="outline" onClick={() => goHistory(history - 1)}>
            Newer
          </Button>
        )}
        {history * 25 < data.deployment_count && (
          <Button variant="outline" onClick={() => goHistory(history + 1)}>
            Older
          </Button>
        )}
      </section>
    </>
  );
}

export default function Models() {
  const [client] = useState(() => new QueryClient());
  const memberships = useAppSelector((s) => s.auth.user?.memberships) ?? [];
  const [params] = useSearchParams();
  const [chosen, choose] = useState(Number(params.get("workspace"))),
    [family, setFamily] = useState<Family>("logistic");
  const workspace =
    memberships.find((m) => m.workspace_id === chosen)?.workspace_id ??
    memberships[0]?.workspace_id;
  return (
    <QueryClientProvider client={client}>
      <div className="space-y-5 text-sm">
        <header className="flex flex-wrap items-end gap-3">
          <h1 className="mr-auto w-full sm:w-auto text-2xl font-semibold">
            Models &amp; training
          </h1>
          {workspace && (
            <>
              <label className="grid gap-1 min-w-0">
                Workspace
                <select
                  className={field}
                  value={workspace}
                  onChange={(e) => choose(Number(e.target.value))}
                >
                  {memberships.map((m) => (
                    <option key={m.workspace_id} value={m.workspace_id}>
                      {m.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="grid gap-1">
                Model family
                <select
                  className={field}
                  value={family}
                  onChange={(e) => setFamily(e.target.value as Family)}
                >
                  {families.map((f) => (
                    <option key={f} value={f}>
                      {names[f]}
                    </option>
                  ))}
                </select>
              </label>
            </>
          )}
        </header>
        {workspace ? (
          <Workspace
            key={workspace + "-" + family}
            workspace={workspace}
            family={family}
          />
        ) : (
          <p>Workspace membership is required.</p>
        )}
      </div>
    </QueryClientProvider>
  );
}
