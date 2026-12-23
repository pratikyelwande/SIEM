import { useEffect, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAppSelector } from "@/store/hooks";
import {
  message,
  reviewApi,
  learningApi,
  families,
  type Family,
  type IncidentDetail,
  type ReviewAction,
  type ScoreJob,
} from "@/lib/api";

const titles = { alerts: "Alerts", incidents: "Incidents", scoring: "Scoring" };
type Screen = keyof typeof titles;
const link = "text-teal-300 hover:underline underline-offset-4";
const field = "rounded-md border border-zinc-700 bg-zinc-900 p-2";
const date = (s: string) => new Date(s).toLocaleString();
const detector = (row: Pick<ScoreJob, "detector" | "source">) =>
  (row.detector === "identity_change"
    ? "Network identity rule"
    : row.detector === "transformer"
      ? "BGL Transformer"
      : row.detector === "auth_failures"
        ? "Authentication rule"
        : row.detector.replace(/_/g, " ")) +
  (row.source === "fixture"
    ? " · Fixture"
    : row.source === "linux.network"
      ? " · Linux network"
      : " · " + row.source);

async function load(
  screen: Screen,
  id: string | undefined,
  page: number,
  state: string,
  signal: AbortSignal,
) {
  if (screen === "scoring")
    return {
      type: "jobs" as const,
      data: await reviewApi.jobs(page, state, signal),
    };
  if (screen === "alerts")
    return id
      ? { type: "alert" as const, data: await reviewApi.alert(id, signal) }
      : { type: "alerts" as const, data: await reviewApi.alerts(page, signal) };
  return id
    ? {
        type: "incident" as const,
        data: await reviewApi.incident(id, page, signal),
      }
    : {
        type: "incidents" as const,
        data: await reviewApi.incidents(page, signal),
      };
}

function Score({ job }: { job: ScoreJob }) {
  return (
    <div className="text-sm space-y-1 break-words">
      <p className="font-medium">
        {detector(job)} · {job.agent_name}
      </p>
      <p className="text-zinc-400">
        Window ended {date(job.observed)} · {job.event_ids.length} events
      </p>
      {job.score !== null && job.threshold !== null && (
        <p className="tabular-nums">
          Score {job.score.toFixed(4)} · Threshold {job.threshold.toFixed(4)} ·{" "}
          {job.score_type}
          {job.unknown_tokens !== null && (
            <> · {job.unknown_tokens} unknown tokens</>
          )}
        </p>
      )}
      {job.rationale && <p>{job.rationale}</p>}
      <p className="break-all text-xs text-zinc-400">
        Version {job.version || "unassigned"} · {job.feature_version}
      </p>
    </div>
  );
}

function Triage({ item, admin }: { item: IncidentDetail; admin: boolean }) {
  const [model, setModel] = useState<Family>("logistic");
  const [info, tell] = useState("");
  const [busy, setBusy] = useState(false);
  async function action(choice: "score" | "curate" | "withdraw") {
    if (
      choice !== "score" &&
      !window.confirm(
        choice === "curate"
          ? "Independently reviewed this incident and confirmed the entire window represents normal activity?"
          : "Withdraw this window from future normal training data?",
      )
    )
      return;
    tell("");
    setBusy(true);
    try {
      if (choice === "score") {
        const r = await learningApi.score(item.workspace_id, model, item.id);
        tell(
          model +
            " · Score " +
            r.score.toPrecision(4) +
            " · Threshold " +
            r.threshold.toPrecision(4) +
            " · " +
            (r.score >= r.threshold
              ? "Above or at threshold"
              : "Below threshold") +
            " · " +
            r.version.slice(0, 12),
        );
      } else {
        await learningApi.action(item.workspace_id, "autoencoder", {
          action: "curate",
          enabled: choice === "curate",
          incident: item.id,
          acknowledge: true,
        });
        tell(
          choice === "curate"
            ? "Normal window review recorded."
            : "Normal window review withdrawn.",
        );
      }
    } catch (e) {
      tell(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="space-y-3 text-sm">
      <summary className="cursor-pointer text-teal-300">Model triage</summary>
      <p>
        Scores use the current alert window. They never set the incident
        decision.{" "}
        <Link className={link} to="/models">
          Models and metrics
        </Link>
      </p>
      <div className="flex flex-wrap gap-2">
        <select
          className={field}
          aria-label="Triage model"
          disabled={busy}
          value={model}
          onChange={(e) => {
            setModel(e.target.value as Family);
            tell("");
          }}
        >
          {families.map((f) => (
            <option key={f}>{f}</option>
          ))}
        </select>
        <Button
          disabled={busy}
          variant="outline"
          onClick={() => void action("score")}
        >
          Score incident
        </Button>
      </div>
      {admin && item.status === "resolved" && (
        <>
          <p>
            Only reviewed false positives are eligible for the autoencoder.
            Check the entire window independently.
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              disabled={busy}
              variant="outline"
              onClick={() => void action("curate")}
            >
              Mark window normal
            </Button>
            <Button
              disabled={busy}
              variant="outline"
              onClick={() => void action("withdraw")}
            >
              Withdraw normal review
            </Button>
          </div>
        </>
      )}
      {info && <p role="status">{info}</p>}
    </details>
  );
}

function Actions({
  item,
  refresh,
}: {
  item: IncidentDetail;
  refresh: () => void;
}) {
  const user = useAppSelector((s) => s.auth.user);
  const managed =
    !item.owner ||
    item.owner.id === user?.id ||
    user?.memberships.some(
      (m) => m.workspace_id === item.workspace_id && m.role === "admin",
    );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const retry = useRef({ body: "", id: "" });
  type Action =
    | Omit<Extract<ReviewAction, { action: "feedback" }>, "request_id">
    | Omit<
        Extract<
          ReviewAction,
          { action: "claim" | "release" | "resolve" | "reopen" }
        >,
        "request_id"
      >
    | Omit<
        Extract<
          ReviewAction,
          { action: "raise" | "lower" | "dismiss" | "note" }
        >,
        "request_id"
      >;
  async function act(data: Action) {
    if (busy) return;
    setError("");
    setBusy(true);
    try {
      const body = JSON.stringify(data);
      if (retry.current.body !== body)
        retry.current = { body, id: crypto.randomUUID() };
      await reviewApi.act(item.id, { ...data, request_id: retry.current.id });
      retry.current = { body: "", id: "" };
      refresh();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="space-y-4 border-y border-zinc-800 py-5">
      {item.source !== "fixture" &&
        ["auth_failures", "identity_change"].includes(item.detector) && (
          <Triage
            key={item.id}
            item={item}
            admin={
              !!user?.memberships.some(
                (m) =>
                  m.workspace_id === item.workspace_id && m.role === "admin",
              )
            }
          />
        )}
      {managed && (
        <div className="flex gap-3">
          {item.status === "open" ? (
            <Button disabled={busy} onClick={() => act({ action: "claim" })}>
              Claim incident
            </Button>
          ) : item.status === "resolved" ? (
            <Button disabled={busy} onClick={() => act({ action: "reopen" })}>
              Reopen incident
            </Button>
          ) : (
            <>
              <Button
                disabled={busy}
                onClick={() => act({ action: "resolve" })}
              >
                Resolve incident
              </Button>
              <Button
                disabled={busy}
                variant="outline"
                onClick={() => act({ action: "release" })}
              >
                Release
              </Button>
            </>
          )}
        </div>
      )}
      <form
        className="flex gap-3 flex-wrap items-end text-sm"
        onSubmit={(e) => {
          e.preventDefault();
          const form = new FormData(e.currentTarget);
          const decision = form.get("decision");
          if (
            decision === "confirmed" ||
            decision === "false_positive" ||
            decision === "expected" ||
            decision === "uncertain"
          )
            act({
              action: "feedback",
              decision,
              note: String(form.get("note") || ""),
            });
        }}
      >
        <label className="grid gap-2">
          Assessment
          <select name="decision" className={field} defaultValue="" required>
            <option value="" disabled>
              Choose a decision
            </option>
            <option value="confirmed">Confirmed finding</option>
            <option value="expected">Expected change</option>
            <option value="false_positive">False positive</option>
            <option value="uncertain">Insufficient evidence</option>
          </select>
        </label>
        <label className="flex-1 min-w-48 grid gap-2">
          Note (optional)
          <input
            name="note"
            maxLength={500}
            className={field}
            placeholder="Evidence or context, no secrets"
          />
        </label>
        <Button disabled={busy} variant="outline">
          Save feedback
        </Button>
      </form>
      {managed && (
        <form
          className="flex flex-wrap gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            const action = f.get("change");
            if (
              action === "note" ||
              action === "raise" ||
              action === "lower" ||
              action === "dismiss"
            )
              void act({ action, note: String(f.get("message") || "") });
          }}
        >
          <select name="change" aria-label="Case action" className={field}>
            <option value="note">Add case note</option>
            <option value="raise">Set high severity</option>
            <option value="lower">Set medium severity</option>
            {item.status !== "resolved" && (
              <option value="dismiss">Dismiss incident</option>
            )}
          </select>
          <input
            className={field + " min-w-0 flex-1"}
            name="message"
            aria-label="Case note"
            required
            maxLength={500}
            placeholder="Reason or supporting evidence"
          />
          <Button disabled={busy}>Record action</Button>
        </form>
      )}
      {error && (
        <p role="alert" className="text-rose-300">
          {error}
        </p>
      )}
    </div>
  );
}

function Severity({ value }: { value: string }) {
  return (
    <span className={value === "high" ? "text-rose-300" : "text-amber-300"}>
      {value} severity
    </span>
  );
}

export default function Review({ screen }: { screen: Screen }) {
  const { id } = useParams();
  const scopes = useAppSelector((s) => s.auth.user?.memberships) ?? [];
  const [query, setQuery] = useSearchParams();
  const page = Number(query.get("page") || 1);
  const state = query.get("state") || "";
  const [revision, bump] = useState(0);
  const refresh = () => bump((n) => n + 1);
  const [result, setResult] = useState<Awaited<ReturnType<typeof load>>>();
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const timer = setTimeout(() => controller.abort(), 15000);
    setError("");
    setResult(undefined);
    load(screen, id, page, state, controller.signal)
      .then((data) => {
        if (active) setResult(data);
      })
      .catch((e) => {
        if (active) setError(message(e));
      })
      .finally(() => clearTimeout(timer));
    return () => {
      active = false;
      controller.abort();
      clearTimeout(timer);
    };
  }, [id, screen, page, state, revision]);
  const count =
    !result || result.type === "alert"
      ? undefined
      : result.type === "incident"
        ? result.data.timeline.count
        : result.data.count;
  const go = (n: number) =>
    setQuery({ page: String(n), ...(state ? { state } : {}) });
  return (
    <section className="space-y-6">
      <div className="flex items-center justify-between gap-4">
        <h1 className="text-3xl font-semibold tracking-tight">
          {id
            ? screen === "alerts"
              ? "Alert evidence"
              : "Incident review"
            : titles[screen]}
        </h1>
        <Button variant="outline" onClick={refresh}>
          <RefreshCw className="w-4 mr-2" />
          Refresh
        </Button>
      </div>
      {screen === "alerts" && !id && (
        <div className="flex gap-4 flex-wrap">
          {scopes.map((m) => (
            <Link
              key={m.workspace_id}
              className={link}
              to={"/network?view=findings&workspace=" + m.workspace_id}
            >
              Service alerts · {m.name}
            </Link>
          ))}
        </div>
      )}
      {id && (
        <Link className={link} to={"/" + screen}>
          All {screen}
        </Link>
      )}
      {error ? (
        <p role="alert" className="text-rose-300">
          {error}
        </p>
      ) : (
        !result && <p role="status">Loading…</p>
      )}
      {result?.type === "jobs" && (
        <>
          <div className="flex flex-wrap gap-5 items-center text-sm">
            <select
              className={field}
              aria-label="Job status"
              value={state}
              onChange={(e) =>
                setQuery(e.target.value ? { state: e.target.value } : {})
              }
            >
              <option value="">All jobs</option>
              {Object.keys(result.data.counts).map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
            {Object.entries(result.data.counts).map(([key, n]) => (
              <span
                key={key}
                className={key === "failed" && n ? "text-rose-300" : ""}
              >
                {n} {key}
              </span>
            ))}
          </div>
          <ul className="divide-y divide-zinc-800">
            {result.data.results.map((job) => (
              <li
                key={job.id}
                className="py-4 grid gap-3 sm:grid-cols-[12rem_1fr]"
              >
                <div className="text-sm">
                  {job.state} · {job.attempts} attempts
                  {job.error && <p className="text-amber-300">{job.error}</p>}
                </div>
                <Score job={job} />
              </li>
            ))}
          </ul>
        </>
      )}
      {result?.type === "alerts" && (
        <ul className="divide-y divide-zinc-800">
          {result.data.results.map((a) => (
            <li key={a.id} className="grid sm:grid-cols-[12rem_1fr] gap-4 py-5">
              <div className="flex flex-col items-start text-sm gap-2">
                <Severity value={a.severity} />
                <Link className={link} to={"/alerts/" + a.id}>
                  View evidence
                </Link>
                <Link className={link} to={"/incidents/" + a.incident_id}>
                  Review incident
                </Link>
              </div>
              <Score job={a.job} />
            </li>
          ))}
        </ul>
      )}
      {result?.type === "alert" && (
        <>
          <Score job={result.data.job} />
          <Link
            className={link + " inline-block"}
            to={
              result.data.job.detector === "identity_change"
                ? "/network?interface_id=" +
                  result.data.evidence[1].attributes.interface_id +
                  "&event_id=" +
                  result.data.evidence[1].event_id
                : "/analyst/" +
                  result.data.incident_id +
                  "?alert=" +
                  result.data.id
            }
          >
            {result.data.job.detector === "identity_change"
              ? "View identity change"
              : "Investigate this alert"}
          </Link>
          {result.data.job.detector === "identity_change" && (
            <Link
              className={link}
              to={
                "/analyst/network/" +
                result.data.job.workspace_id +
                "/identity/" +
                result.data.id
              }
            >
              Review with AI Analyst
            </Link>
          )}
          <p className="break-all text-sm">
            Agent {result.data.job.agent_id} · Scored{" "}
            {date(result.data.created)} ·{" "}
            <Severity value={result.data.severity} />
          </p>
          <Link className={link} to={"/incidents/" + result.data.incident_id}>
            Review incident
          </Link>
          <h2 className="font-medium">Evidence in scoring order</h2>
          <ol className="divide-y divide-zinc-800 text-sm">
            {result.data.evidence.map((e) => (
              <li className="py-4 break-words" key={e.event_id}>
                <p>
                  {date(e.observed_at_utc)} · {e.event_type} ·{" "}
                  {e.parser_version}
                </p>
                <p className="font-mono my-1">{e.message}</p>
                <code className="text-xs text-zinc-400 break-all">
                  {e.event_id}
                </code>
              </li>
            ))}
          </ol>
        </>
      )}
      {result?.type === "incidents" && (
        <ul className="divide-y divide-zinc-800">
          {result.data.results.map((i) => (
            <li
              key={i.id}
              className="grid sm:grid-cols-[1fr_12rem_12rem] gap-2 py-5 text-sm"
            >
              <div>
                <Link
                  className={link + " font-medium text-base"}
                  to={"/incidents/" + i.id}
                >
                  {detector(i)}
                </Link>
                <p className="mt-1">
                  {i.agent_name} · {i.alert_count}{" "}
                  {i.alert_count === 1 ? "alert" : "alerts"} ·{" "}
                  <Severity value={i.severity} />
                </p>
              </div>
              <div className="capitalize">
                {i.status}
                <p className="text-zinc-400 normal-case">
                  {i.owner?.name || "Unassigned"}
                </p>
              </div>
              <div className="text-zinc-400">
                Window start<p>{date(i.bucket)}</p>
              </div>
            </li>
          ))}
        </ul>
      )}
      {result?.type === "incident" && (
        <>
          <div className="space-y-1 break-words">
            <h2 className="text-xl">
              {detector(result.data)} · {result.data.agent_name}
            </h2>
            <p>
              <Severity value={result.data.severity} /> · {result.data.status} ·{" "}
              {result.data.owner?.name || "Unassigned"}
            </p>
            <p className="text-sm text-zinc-400 break-all">
              30-minute window from {date(result.data.bucket)} · Agent{" "}
              {result.data.agent_id}
            </p>
          </div>
          <Link
            className={link + " inline-block"}
            to={
              result.data.detector === "identity_change"
                ? "/network?agent_id=" + result.data.agent_id
                : "/analyst/" + result.data.id
            }
          >
            {result.data.detector === "identity_change"
              ? "Agent network history"
              : "Ask AI Analyst"}
          </Link>
          <Actions
            key={result.data.id}
            item={result.data}
            refresh={() => (page === 1 ? refresh() : go(1))}
          />
          <h2 className="font-medium">Timeline · Newest first</h2>
          <ol className="divide-y divide-zinc-800 text-sm">
            {result.data.timeline.results.map((t) => (
              <li key={t.id} className="py-4 space-y-1">
                <p className="text-zinc-400">
                  {date(t.at)} · {t.actor?.name || "Detection worker"}
                </p>
                <p>
                  {t.action} {t.decision.replace("_", " ")}{" "}
                  {t.alert_id && (
                    <>
                      <Link className={link} to={"/alerts/" + t.alert_id}>
                        View evidence
                      </Link>
                      {" · "}
                      <Link
                        className={link}
                        to={"/analyst/" + result.data.id + "?alert=" + t.alert_id}
                      >
                        Ask AI Analyst
                      </Link>
                    </>
                  )}
                </p>
                {t.note && <p className="break-words">{t.note}</p>}
              </li>
            ))}
          </ol>
        </>
      )}
      {count !== undefined && (
        <>
          {count === 0 && (
            <p role="status" className="text-zinc-400">
              No matching records in your workspaces.
            </p>
          )}
          {(count > 25 || page > 1) && (
            <div className="flex gap-4 items-center text-sm">
              <Button
                variant="outline"
                disabled={page <= 1}
                onClick={() => go(page - 1)}
              >
                Previous
              </Button>
              <span>
                Page {page} of {Math.ceil(count / 25)}
              </span>
              <Button
                variant="outline"
                disabled={page * 25 >= count}
                onClick={() => go(page + 1)}
              >
                Next
              </Button>
            </div>
          )}
        </>
      )}
    </section>
  );
}
