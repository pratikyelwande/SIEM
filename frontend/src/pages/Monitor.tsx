import { useState, useEffect } from "react";
import { z } from "zod";
import { message, request } from "@/lib/api";
const count = z.number().int().nonnegative(),
  time = z.string().nullable();
const schema = z.object({
  admin: z.boolean(),
  settings: z.object({
    interval: z.union([z.literal(60), z.literal(300)]),
    cpu: count,
    memory: count,
    duration: count,
    fixture: z.boolean(),
    maintenance: z.boolean(),
  }),
  maintenance_end: time,
  contact: z.enum(["never", "recent", "stale", "offline", "revoked"]),
  heartbeat: time,
  last_event: time,
  last_sample: time,
  endpoint_queue: z
    .object({
      queued: count,
      previous: z.enum(["failed", "unknown", "acknowledged"]),
    })
    .nullable(),
  queue_observed: time,
  outcome: z.string().nullable(),
  pending_samples: count,
  baseline: count,
  baseline_version: z.string().nullable(),
  accepted: count,
  index: z.record(count),
  scores: z.record(count),
});
const date = (s: string | null) => (s ? new Date(s).toLocaleString() : "Never");
const field =
  "block bg-zinc-900 border border-zinc-700 rounded px-2 py-1 w-full mt-1";
export default function Monitor({ agent }: { agent: string }) {
  const [data, set] = useState<z.infer<typeof schema>>();
  const [error, fail] = useState(""),
    [notice, say] = useState(""),
    [busy, wait] = useState(false);
  const path = "agents/" + z.string().uuid().parse(agent) + "/monitor/";
  useEffect(() => {
    const controller = new AbortController();
    const load = async () => {
      try {
        const res = schema.parse(
          await request(
            path,
            undefined,
            AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]),
          ),
        );
        if (!controller.signal.aborted) {
          set(res);
          fail("");
        }
      } catch (e) {
        if (!controller.signal.aborted) {
          fail(message(e));
          set(undefined);
        }
      }
    };
    void load();
    const timer = setInterval(load, 30000);
    return () => {
      controller.abort();
      clearInterval(timer);
    };
  }, [path]);
  if (!data)
    return <p role="status">{error || "Loading monitoring policy…"}</p>;
  const { settings: s, index, scores } = data;
  return (
    <section className="surface p-4 border border-zinc-800 rounded-xl space-y-3">
      <h2 className="font-semibold">
        {s.fixture && "Fixture · "}Monitoring · {data.contact}
      </h2>
      <dl className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {Object.entries({
          "Last heartbeat": date(data.heartbeat),
          "Last event accepted": date(data.last_event),
          "Last health sample": date(data.last_sample),
          Events:
            data.accepted + " accepted · " + (index.indexed ?? 0) + " indexed",
          "Endpoint log queue": data.endpoint_queue
            ? data.endpoint_queue.queued +
              " pending before sync · Prior delivery " +
              data.endpoint_queue.previous +
              " · Observed " +
              date(data.queue_observed)
            : "No queue report received",
          "Index queue":
            (index.pending ?? 0) +
            " pending · " +
            (index.failed ?? 0) +
            " failed",
          Scoring:
            (scores.complete ?? 0) +
            " complete · " +
            ((scores.pending ?? 0) + (scores.running ?? 0)) +
            " pending · " +
            (scores.failed ?? 0) +
            " failed",
          "Resource checks":
            (data.outcome ?? "No samples") +
            " · " +
            data.pending_samples +
            " pending",
          Baseline: data.baseline
            ? data.baseline +
              " reviewed samples · " +
              data.baseline_version?.slice(0, 12)
            : data.baseline_version
              ? "Reviewed baseline paused · Policy changed or maintenance active"
              : "Learning baseline · Short-term rules only",
          "Collection interval": s.interval / 60 + " min",
        }).map(([k, v]) => (
          <div key={k}>
            <dt className="text-xs text-zinc-400">{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
      </dl>
      <p>
        CPU above {s.cpu}% or memory above {s.memory}% for {s.duration} min.{" "}
        {s.maintenance &&
          "Resource maintenance until " + date(data.maintenance_end)}
      </p>
      {data.admin && (
        <details>
          <summary className="text-teal-300 cursor-pointer">
            Configure monitoring
          </summary>
          <form
            className="mt-3 grid gap-3 sm:grid-cols-3"
            onSubmit={async (e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              const values = Object.fromEntries(
                [...f]
                  .filter(([, v]) => v !== "")
                  .map(([k, v]) => [k, Number(v)]),
              );
              wait(true);
              say("");
              try {
                set(schema.parse(await request(path, values)));
                say(
                  "Saved. The running health agent picks up its interval on the next acknowledgement.",
                );
              } catch (e) {
                say(message(e));
              } finally {
                wait(false);
              }
            }}
          >
            <label>
              Interval
              <select
                className={field}
                name="interval"
                defaultValue={s.interval}
              >
                <option value="60">1 minute</option>
                <option value="300">5 minutes</option>
              </select>
            </label>
            {(["cpu", "memory", "duration"] as const).map((k) => (
              <label key={k}>
                {k === "duration"
                  ? "Sustained minutes"
                  : k === "cpu"
                    ? "CPU %"
                    : "Memory %"}
                <input
                  className={field}
                  type="number"
                  name={k}
                  required
                  defaultValue={s[k]}
                  min={1}
                  max={k === "duration" ? 60 : 99}
                />
              </label>
            ))}
            <label>
              Maintenance minutes
              <input
                className={field}
                type="number"
                min="0"
                max="1440"
                name="maintenance"
                placeholder="Unchanged · 0 to end"
              />
            </label>
            <button
              disabled={busy}
              className="self-end border border-zinc-700 rounded p-2"
            >
              Save monitoring
            </button>
          </form>
          <p role="status">{notice}</p>
          <p className="text-zinc-400">
            Start the health agent locally to collect samples. Optional log
            sources need local approval.
          </p>
        </details>
      )}
    </section>
  );
}
