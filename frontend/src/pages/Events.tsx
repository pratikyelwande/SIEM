import { useEffect, useState } from "react";
import { RefreshCw, Search } from "lucide-react";
import { message, searchEvents, type EventPage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAppSelector } from "@/store/hooks";

const colors = {
  info: "text-sky-300",
  warning: "text-amber-300",
  error: "text-rose-300",
  critical: "text-red-400",
};
const selectStyle = "h-10 bg-zinc-900 rounded-md border border-zinc-700 px-2";
export default function Events() {
  const scopes = useAppSelector((s) => s.auth.user?.memberships) ?? [];
  const [params, setParams] = useState(
    () => new URLSearchParams(location.search),
  );
  const [data, setData] = useState<EventPage>();
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState("");
  const page = Number(params.get("page") || 1);
  function go(next: number) {
    const copy = new URLSearchParams(params);
    copy.set("page", String(next));
    setParams(copy);
  }
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    let active = true;
    setError("");
    setData(undefined);
    setExpanded("");
    searchEvents(params, controller.signal)
      .then((result) => {
        if (active) setData(result);
      })
      .catch((e) => {
        if (active) setError(message(e));
      })
      .finally(() => clearTimeout(timer));
    return () => {
      active = false;
      clearTimeout(timer);
      controller.abort();
    };
  }, [params]);
  return (
    <section className="space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-3xl font-semibold tracking-tight">Events</h1>
        <Button variant="outline" onClick={() => go(page)}>
          <RefreshCw className="w-4 mr-2" /> Refresh
        </Button>
      </div>
      <form
        className="text-sm space-y-3"
        onSubmit={(e) => {
          e.preventDefault();
          const next = new URLSearchParams();
          new FormData(e.currentTarget).forEach((value, key) => {
            const text = String(value).trim();
            if (text)
              next.set(
                key,
                ["since", "until"].includes(key)
                  ? new Date(text).toISOString()
                  : text,
              );
          });
          setParams(next);
        }}
      >
        <div className="grid grid-cols-2 gap-3 sm:flex sm:flex-wrap">
          <Input
            name="q"
            aria-label="Search messages"
            placeholder="Search messages"
            maxLength={128}
            className="col-span-2 sm:flex-1 sm:min-w-48"
          />
          <select aria-label="Severity" name="severity" className={selectStyle}>
            <option value="">All severities</option>
            {Object.keys(colors).map((key) => (
              <option key={key}>{key}</option>
            ))}
          </select>
          <select aria-label="Source" name="source" className={selectStyle}>
            <option value="">All sources</option>
            <option value="linux.auth">Linux auth</option>
            <option value="linux.system">System</option>
            <option value="linux.app">Application</option>
            <option value="linux.network">Linux network</option>
            <option value="fixture">Fixtures</option>
          </select>
          <Button className="col-span-2">
            <Search className="w-4 mr-2" />
            Search
          </Button>
        </div>
        <details className="text-zinc-300">
          <summary className="cursor-pointer">Agent and time filters</summary>
          <div className="grid md:grid-cols-3 gap-3 mt-3">
            <label>
              Agent UUID
              <Input
                name="agent_id"
                defaultValue={params.get("agent_id") ?? ""}
                maxLength={36}
              />
            </label>
            <label>
              From (local)
              <Input name="since" type="datetime-local" />
            </label>
            <label>
              Until (local)
              <Input name="until" type="datetime-local" />
            </label>
          </div>
        </details>
      </form>
      {error && (
        <p role="alert" className="text-rose-300">
          {error}{" "}
          <button className="underline" onClick={() => go(page)}>
            Retry
          </button>
        </p>
      )}
      {!error && !data && <p role="status">Searching…</p>}
      {data && (
        <>
          <div
            role="status"
            className="flex flex-wrap gap-4 text-sm text-zinc-400 border-b border-zinc-800 pb-4"
          >
            <span>
              {data.count} matching {data.count === 1 ? "event" : "events"}
            </span>
            <span className="ml-auto">
              {data.queue.pending} pending indexing
            </span>
            <span className={data.queue.failed ? "text-rose-300" : ""}>
              {data.queue.failed} failed
            </span>
          </div>
          {!data.results.length && (
            <p>
              {scopes.length ? "No matching events." : "No workspace access."}
            </p>
          )}
          <div className="divide-y divide-zinc-800">
            {data.results.map((event) => {
              const id = event.agent_id + event.event_id;
              return (
                <article key={id}>
                  <button
                    className="w-full text-left grid md:grid-cols-[11rem_5rem_7rem_1fr] gap-3 py-4 text-sm items-start hover:bg-zinc-900"
                    aria-expanded={expanded === id}
                    onClick={() => setExpanded(expanded === id ? "" : id)}
                  >
                    <time
                      className="text-zinc-400"
                      dateTime={event.observed_at_utc}
                    >
                      {new Date(event.observed_at_utc)
                        .toISOString()
                        .slice(0, 19)
                        .replace("T", " ")}{" "}
                      UTC
                    </time>
                    <span className={colors[event.severity]}>
                      {event.severity}
                    </span>
                    <span>
                      {event.source === "fixture"
                        ? "Fixture replay"
                        : event.source === "linux.network"
                          ? "Linux network"
                          : event.source === "linux.app"
                            ? "Application"
                            : event.source === "linux.system"
                              ? "System"
                              : "Linux auth"}
                    </span>
                    <span className="min-w-0 break-words">
                      {event.message}
                      <span className="block text-xs text-zinc-400 mt-1">
                        {event.event_type} ·{" "}
                        {
                          scopes.find(
                            (m) => m.workspace_id === event.workspace_id,
                          )?.name
                        }{" "}
                        · {event.agent_id}
                      </span>
                    </span>
                  </button>
                  {expanded === id && (
                    <pre className="bg-zinc-900 rounded-md p-4 mb-4 text-xs whitespace-pre-wrap break-all">
                      {JSON.stringify(event, null, 2)}
                    </pre>
                  )}
                </article>
              );
            })}
          </div>
          {data.count > 25 && (
            <div className="flex items-center gap-4">
              <Button disabled={page === 1} onClick={() => go(page - 1)}>
                Previous
              </Button>
              Page {page}
              <Button
                disabled={page >= 400 || page * 25 >= data.count}
                onClick={() => go(page + 1)}
              >
                Next
              </Button>
              {page === 400 && <span>Narrow the time range to see more.</span>}
            </div>
          )}
        </>
      )}
    </section>
  );
}
