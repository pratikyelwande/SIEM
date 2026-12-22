import { useState, useEffect, useRef } from "react";
import { Link, useParams } from "react-router-dom";
import { type z } from "zod";
import { id, root, review } from "@/lib/visibility";
import { request, message } from "@/lib/api";
import { date } from "@/lib/visibility";

import "./visibility.css";

export default function NetworkAnalyst() {
  const { workspace = "", kind = "", id: key = "" } = useParams();
  if (
    !id.safeParse(key).success ||
    !Number.isSafeInteger(Number(workspace)) ||
    Number(workspace) < 1 ||
    !["service", "identity"].includes(kind)
  )
    return <p>Unknown evidence.</p>;
  return (
    <Evidence
      key={workspace + kind + key}
      ws={Number(workspace)}
      kind={kind}
      pk={key}
    />
  );
}

function Evidence({ ws, kind, pk }: { ws: number; kind: string; pk: string }) {
  const [row, set] = useState<z.infer<typeof review>>(),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  const active = useRef<AbortController>();
  useEffect(() => () => active.current?.abort(), []);
  async function ask(question: string) {
    const controller = new AbortController();
    active.current = controller;
    set(undefined);
    fail("");
    wait(true);
    try {
      const result = await request(
        root(ws) + "analysis/" + kind + "/" + pk + "/",
        { question },
        AbortSignal.any([controller.signal, AbortSignal.timeout(135000)]),
      );
      if (!controller.signal.aborted) set(review.parse(result));
    } catch (e) {
      if (!controller.signal.aborted) fail(message(e));
    } finally {
      if (!controller.signal.aborted) wait(false);
    }
  }
  const path = "/network?workspace=" + ws;
  return (
    <section className="nv space-y-5">
      <h1 className="text-2xl font-semibold">AI Analyst · Network evidence</h1>
      <div className="panel">
        <Link
          to={
            kind === "service"
              ? path + "&view=findings&finding=" + pk
              : "/alerts/" + pk
          }
        >
          Return to alert
        </Link>
        <small>
          Read-only review of two authorized observations. No changes can be
          made here.
        </small>
        <div className="row">
          <button
            className="act"
            disabled={busy}
            onClick={() => void ask("explain")}
          >
            Explain finding
          </button>
          <button
            className="act"
            disabled={busy}
            onClick={() => void ask("actor")}
          >
            Who made this change?
          </button>
        </div>
        {error && <p role="alert">{error}</p>}
        {busy && <p role="status">Checking evidence…</p>}
        {row && (
          <div className="space-y-3" aria-live="polite">
            <strong>
              {
                {
                  abstained: "Insufficient evidence",
                  grounded: "Cited assessment",
                  evidence_only: "Evidence only",
                }[row.status]
              }
            </strong>
            {row.fixture && <p>Fixture evidence</p>}
            {row.status === "evidence_only" && (
              <p>
                Local model unavailable or answer could not be verified. Showing
                recorded facts.
              </p>
            )}
            {row.observation && (
              <>
                <h2>Observation</h2>
                <p>{row.observation}</p>
              </>
            )}
            {row.inference && (
              <>
                <h2>Possible explanation</h2>
                <p>{row.inference} [E1, E2]</p>
              </>
            )}
            <h2>Limits</h2>
            <p>{row.limit}</p>
            {row.citations.map((v, i) => (
              <Link
                key={v.id}
                className="block"
                to={
                  kind === "service"
                    ? path +
                      "&view=services&asset=" +
                      v.owner +
                      "&report=" +
                      v.id
                    : path + "&interface_id=" + v.owner + "&event_id=" + v.id
                }
              >
                E{i + 1} · {i ? "After" : "Before"} · {date(v.at)}
              </Link>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
