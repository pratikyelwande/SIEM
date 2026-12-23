import Evidence from "./Evidence";
import { useEffect, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeft, ArrowRight, BookOpen, FileSearch } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  analystApi,
  reviewApi,
  message,
  type Investigation,
  type IncidentDetail,
  type Question,
} from "@/lib/api";

const link = "text-teal-300 hover:underline underline-offset-4";
const muted = "text-sm text-zinc-400";
const date = (s: string) => new Date(s).toLocaleString();
const reasons: Record<string, string> = {
  unsupported_question:
    "This question falls outside the selected alert. Ask about the observed pattern or what to review.",
  insufficient: "No approved section matched the question closely enough.",
  no_knowledge: "No matching knowledge has been published for this workspace.",
  unsafe: "The input contains instructions that cannot be used as evidence.",
  knowledge_revoked:
    "The cited material is no longer available to this workspace.",
  missing_evidence: "The scored window could not be verified in full.",
  search_unavailable:
    "Search could not verify all required records. Check indexing and retry.",
  generator_unavailable: "The pinned local model is unavailable.",
  invalid_generation: "The model response failed verification.",
  analyst_unavailable: "The private analyst service is unavailable or busy.",
};
function label(item: Pick<IncidentDetail, "source" | "detector">) {
  return (
    (item.detector === "identity_change"
      ? "Network identity rule"
      : item.detector === "transformer"
        ? "BGL Transformer"
        : item.detector === "auth_failures"
          ? "Authentication rule"
          : item.detector.replace(/_/g, " ")) +
    " · " +
    (item.source === "fixture"
      ? "Fixture"
      : item.source === "linux.network"
        ? "Linux network"
        : item.source)
  );
}
function Pager({
  page,
  count,
  go,
}: {
  page: number;
  count: number;
  go: (page: number) => void;
}) {
  if (page <= 1 && count <= 25) return null;
  return (
    <div className="flex gap-3 items-center text-sm">
      <Button
        variant="outline"
        disabled={page <= 1}
        onClick={() => go(page - 1)}
      >
        Previous
      </Button>
      Page {page} of {Math.ceil(count / 25)}
      <Button
        variant="outline"
        disabled={page * 25 >= count}
        onClick={() => go(page + 1)}
      >
        Next
      </Button>
    </div>
  );
}

function SelectIncident() {
  const [page, go] = useState(1);
  const [data, setData] =
    useState<Awaited<ReturnType<typeof reviewApi.incidents>>>();
  const [error, setError] = useState("");
  const [retry, bump] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setError("");
    setData(undefined);
    reviewApi
      .incidents(
        page,
        AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]),
      )
      .then((response) => {
        if (!controller.signal.aborted) setData(response);
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(message(e));
      });
    return () => controller.abort();
  }, [page, retry]);
  return (
    <div className="space-y-5">
      <p className="text-zinc-300">
        Choose an incident to review its evidence and ask a question.
      </p>
      {error ? (
        <p role="alert">
          {error}{" "}
          <button className={link} onClick={() => bump((n) => n + 1)}>
            Retry
          </button>
        </p>
      ) : (
        !data && <p role="status">Loading incidents…</p>
      )}
      {data && (
        <>
          {data.count === 0 && (
            <p role="status">No incidents are available in your workspaces.</p>
          )}
          <ul className="divide-y divide-zinc-800 border-y border-zinc-800">
            {data.results.map((i) => (
              <li key={i.id}>
                <Link
                  className="flex gap-4 items-center py-4 group"
                  to={"/analyst/" + i.id}
                >
                  <span className="flex-1 min-w-0 break-words">
                    <span className={link}>{label(i)}</span>
                    <span className="block text-sm mt-1">
                      {i.agent_name} · {i.status} · {date(i.bucket)}
                    </span>
                  </span>
                  <span className={muted}>
                    {i.alert_count} {i.alert_count === 1 ? "alert" : "alerts"}
                  </span>
                  <ArrowRight
                    className="size-4 group-hover:text-teal-300"
                    aria-hidden
                  />
                </Link>
              </li>
            ))}
          </ul>
          <Pager page={page} go={go} count={data.count} />
        </>
      )}
    </div>
  );
}

function Report({ result: r }: { result: Investigation }) {
  const finding = r.finding;
  const doc = r.document;
  const url = "/alerts/" + r.alert_id;
  return (
    <article
      className="space-y-5 break-words"
      aria-label="Investigation result"
    >
      <div>
        <p className={muted}>
          {date(r.created)} · {label(r)}
        </p>
        <h3 className="font-medium text-lg mt-1">{r.question}</h3>
      </div>
      {finding ? (
        <div className="space-y-3">
          <p className="text-teal-300 text-sm">
            Local model · Citations verified
          </p>
          <p>
            {finding.summary}{" "}
            <Link className={link} to={url}>
              [E1]
            </Link>
          </p>
          <p>
            <strong>Possible explanation</strong> · {finding.hypothesis}{" "}
            <a className={link} href={"#source-" + r.id}>
              [K1]
            </a>
          </p>
          <p className="text-zinc-300">
            <strong>Uncertainty</strong> · {finding.uncertainty}
          </p>
          <p>
            <strong>Review step</strong> · {finding.next_step}{" "}
            <a className={link} href={"#source-" + r.id}>
              [K1]
            </a>
          </p>
        </div>
      ) : (
        <div
          role="status"
          className="border-l-2 border-amber-400 pl-4 space-y-1"
        >
          <h4 className="text-amber-300">
            {r.status === "abstained"
              ? "Unable to answer"
              : "Evidence only · No AI answer"}
          </h4>
          <p>{reasons[r.reason] || "An answer could not be verified."}</p>
        </div>
      )}
      <div className="rounded-md border border-zinc-800 divide-y divide-zinc-800 text-sm">
        <div className="p-4 space-y-2">
          <Link className={link + " inline-flex items-center gap-2"} to={url}>
            <FileSearch className="size-4" aria-hidden />
            E1 · View {r.event_ids.length} scored events
          </Link>
          <p className="tabular-nums">
            Score {r.score.toFixed(4)} · Threshold {r.threshold.toFixed(4)}
          </p>
          <details className="text-zinc-400">
            <summary className="cursor-pointer">
              Event identifiers in scoring order
            </summary>
            <ol className="mt-2 font-mono text-xs break-all">
              {r.event_ids.map((id) => (
                <li key={id}>{id}</li>
              ))}
            </ol>
          </details>
        </div>
        {doc && (
          <div id={"source-" + r.id} className="p-4 space-y-2 scroll-mt-6">
            <h4 className="flex items-center gap-2 font-medium">
              <BookOpen aria-hidden className="size-4" />
              K1 · {doc.title}
            </h4>
            <p>{doc.text}</p>
            {finding && (
              <details className="space-y-2 text-zinc-300">
                <summary className="cursor-pointer">
                  Reviewed options for this section
                </summary>
                <p>
                  The model selected from these possible explanations and
                  checks.
                </p>
                <ul className="list-disc pl-5">
                  {[...doc.hypotheses, ...doc.checks].map((line) => (
                    <li key={line}>{line}</li>
                  ))}
                </ul>
              </details>
            )}
            <p className={muted}>
              {doc.url ? (
                <a
                  href={doc.url}
                  target="_blank"
                  rel="noreferrer"
                  className={link}
                >
                  {doc.source}
                </a>
              ) : (
                doc.source
              )}{" "}
              · §{doc.section} · {doc.version} · {doc.date}
            </p>
          </div>
        )}
      </div>
      <details className={muted}>
        <summary className="cursor-pointer">Versions and provenance</summary>
        <div className="text-xs font-mono break-all space-y-1 mt-3">
          <p>Detector · {r.version}</p>
          {r.model && <p>Generator · {r.model}</p>}
          {doc && (
            <>
              <p>Retrieval · {r.retrieval}</p>
              <p>Encoder · {r.encoder}</p>
              <p>Section SHA-256 · {doc.digest}</p>
            </>
          )}
        </div>
      </details>
    </article>
  );
}

function InvestigationPanel({
  id,
  alert,
}: {
  id: string;
  alert: string | null;
}) {
  const [item, setItem] = useState<IncidentDetail>();
  const [history, setHistory] =
    useState<Awaited<ReturnType<typeof analystApi.history>>>();
  const [answer, setAnswer] = useState<Investigation>();
  const [page, go] = useState(1);
  const [revision, refresh] = useState(0);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [error, setError] = useState("");
  const [text, setText] = useState("");
  const retry = useRef<Question>();
  const active = useRef<AbortController>();
  useEffect(() => () => active.current?.abort(), []);
  useEffect(() => {
    const controller = new AbortController();
    const signal = AbortSignal.any([
      controller.signal,
      AbortSignal.timeout(15000),
    ]);
    setFailure("");
    setHistory(undefined);
    Promise.all([
      reviewApi.incident(id, 1, signal),
      analystApi.history(id, page, signal),
    ])
      .then(([incident, previous]) => {
        if (!controller.signal.aborted) {
          setItem(incident);
          setHistory(previous);
        }
      })
      .catch((e) => {
        if (!controller.signal.aborted) setFailure(message(e));
      });
    return () => controller.abort();
  }, [id, page, revision]);
  async function ask() {
    const question = text.trim();
    if (busy || !question) return;
    setBusy(true);
    setError("");
    setAnswer(undefined);
    const controller = new AbortController();
    active.current = controller;
    try {
      if (retry.current?.question !== question)
        retry.current = {
          question,
          request_id: crypto.randomUUID(),
          ...(alert ? { alert_id: alert } : {}),
        };
      const response = await analystApi.ask(
        id,
        retry.current,
        AbortSignal.any([controller.signal, AbortSignal.timeout(145000)]),
      );
      if (!controller.signal.aborted) {
        setAnswer(response);
        retry.current = undefined;
        setText("");
        go(1);
        refresh((n) => n + 1);
      }
    } catch (e) {
      if (!controller.signal.aborted) setError(message(e));
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  if (failure)
    return (
      <p role="alert">
        {failure}{" "}
        <button className={link} onClick={() => refresh((n) => n + 1)}>
          Retry
        </button>
      </p>
    );
  if (!item) return <p role="status">Loading evidence…</p>;
  if (
    !["auth_failures", "transformer", "identity_change"].includes(item.detector)
  )
    return <Evidence key={id + alert} incident={id} alert={alert} />;
  if (item.detector === "identity_change")
    return (
      <p>
        AI analysis is unavailable for network changes.{" "}
        <Link className={link} to={"/network?agent_id=" + item.agent_id}>
          View agent network history
        </Link>
      </p>
    );
  const suggestion =
    item.detector === "transformer"
      ? "Why did the BGL sequence cross the Transformer threshold?"
      : "What might explain these failed SSH logins?";
  const selected =
    answer ?? history?.results.find((row) => !alert || row.alert_id === alert);
  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_17rem]">
      <div className="space-y-6 min-w-0">
        <div className="space-y-1 break-words">
          <h2 className="text-lg font-medium">
            {label(item)} · {item.agent_name}
          </h2>
          <p className={muted}>
            {date(item.bucket)} · {alert ? "Selected alert" : "Latest alert"} ·{" "}
            <Link className={link} to={"/incidents/" + id}>
              Review incident
            </Link>
          </p>
        </div>
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            ask();
          }}
        >
          <label htmlFor="analyst-question" className="font-medium text-sm">
            Ask about this alert
          </label>
          <textarea
            id="analyst-question"
            className="w-full min-h-24 rounded-md border border-zinc-700 bg-zinc-900 p-3 focus-visible:outline-teal-400"
            value={text}
            minLength={5}
            maxLength={240}
            required
            placeholder={suggestion}
            onChange={(e) => setText(e.target.value)}
            disabled={busy}
          />
          <p className={muted}>
            Questions and results are visible to this workspace. Omit names,
            addresses and credentials.
          </p>
          <div className="flex gap-3 flex-wrap items-center">
            <Button disabled={busy || text.trim().length < 5}>
              Investigate
            </Button>
            <button
              type="button"
              className={link + " text-sm"}
              disabled={busy}
              onClick={() => setText(suggestion)}
            >
              Use suggested question
            </button>
          </div>
        </form>
        {busy && (
          <p role="status">
            Checking evidence and preparing the local analysis…
          </p>
        )}
        {error && (
          <p role="alert" className="text-rose-300">
            {error}
          </p>
        )}
        {!busy && !error && selected && (
          <div className="border-t border-zinc-800 pt-6" aria-live="polite">
            <Report result={selected} />
          </div>
        )}
      </div>
      <aside className="space-y-4 lg:pl-6 lg:border-l border-zinc-800">
        <h2 className="font-medium">Investigation history</h2>
        {!history ? (
          <p role="status">Loading history…</p>
        ) : (
          <>
            {history.count === 0 && (
              <p className={muted}>No saved questions for this incident.</p>
            )}
            <ul className="divide-y divide-zinc-800">
              {history.results.map((row) => (
                <li key={row.id}>
                  <button
                    disabled={busy}
                    aria-pressed={selected?.id === row.id}
                    className="text-left w-full text-sm py-3 break-words aria-pressed:text-teal-300"
                    onClick={() => {
                      setError("");
                      setAnswer(row);
                    }}
                  >
                    {row.question}
                    <span className="block text-xs text-zinc-400 mt-1">
                      {date(row.created)}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
            <Pager page={page} count={history.count} go={go} />
          </>
        )}
      </aside>
    </div>
  );
}

export default function Analyst() {
  const { id } = useParams();
  const [params] = useSearchParams();
  const alert = params.get("alert");
  return (
    <section className="space-y-6">
      {id && (
        <Link
          className={link + " inline-flex items-center gap-1 text-sm"}
          to="/analyst"
        >
          <ArrowLeft className="size-4" />
          All incidents
        </Link>
      )}
      <h1 className="text-3xl font-semibold tracking-tight">AI Analyst</h1>
      {id ? (
        <InvestigationPanel key={id + alert} id={id} alert={alert} />
      ) : (
        <SelectIncident />
      )}
    </section>
  );
}
