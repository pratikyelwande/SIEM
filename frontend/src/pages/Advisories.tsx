import { useState } from "react";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { ArrowUpRight, ChevronDown, RefreshCw, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAppSelector } from "@/store/hooks";
import { advisoryApi, message, type Bulletin } from "@/lib/api";

const style =
  "h-10 rounded-md border border-zinc-700 bg-zinc-900 px-3 max-w-full";
const dim = "text-zinc-400";
const link = "inline-flex gap-1 items-center text-teal-300 hover:underline";
const date = (stamp: string) => new Date(stamp).toLocaleDateString();
const label = (token: string) => token.replace(/_/g, " ");
const colors = {
  critical: "text-rose-300",
  high: "text-orange-300",
  medium: "text-amber-300",
  low: "text-sky-300",
  none: "text-zinc-300",
  unknown: dim,
};
const feeds = { nvd: "NVD", kev: "CISA KEV", cve: "CVE Program", osv: "OSV" };

function Pager({
  count,
  page,
  go,
}: {
  count: number;
  page: number;
  go: (page: number) => void;
}) {
  if (count <= 25 && page === 1) return null;
  return (
    <div className="flex flex-wrap gap-3 items-center justify-end">
      <Button
        variant="outline"
        size="sm"
        disabled={page === 1}
        onClick={() => go(page - 1)}
      >
        Previous
      </Button>
      Page {page} of {Math.ceil(count / 25)}
      <Button
        variant="outline"
        size="sm"
        disabled={25 * page >= count || page >= 10000}
        onClick={() => go(page + 1)}
      >
        Next
      </Button>
    </div>
  );
}

function Training({ workspace }: { workspace: number }) {
  const { data, error } = useQuery({
    queryKey: ["training", workspace],
    queryFn: ({ signal }) => advisoryApi.readiness(workspace, signal),
  });
  if (error) return <p role="alert">{message(error)}</p>;
  if (!data) return <p role="status">Checking reviews…</p>;
  const excluded = Object.entries(data.counts).filter(
    ([key]) => !["confirmed", "false_positive"].includes(key),
  );
  return (
    <div className="rounded-lg border border-zinc-800 bg-zinc-900/40 px-5 py-4 space-y-2">
      <h2 className="font-medium text-base">Training data · Incident review</h2>
      <div className="flex gap-x-6 gap-y-1 flex-wrap tabular-nums">
        <span className="text-teal-300">{data.eligible} eligible examples</span>
        <span>{data.counts.confirmed ?? 0} confirmed</span>
        <span>{data.counts.false_positive ?? 0} false positives</span>
        <span>{data.groups} agent groups</span>
      </div>
      <p className={dim}>
        Only resolved incidents with consistent analyst feedback qualify. Public
        advisories supply context. No training runs here.
      </p>
      {excluded.length > 0 && (
        <p>
          Excluded ·{" "}
          {excluded
            .map(([name, count]) => count + " " + label(name))
            .join(" · ")}
        </p>
      )}
      {data.truncated && (
        <p className="text-amber-300">
          Showing the latest {data.limit} incidents. Export paused.
        </p>
      )}
    </div>
  );
}

function Detail({ item, workspace }: { item: Bulletin; workspace: number }) {
  const [page, go] = useState(1);
  const { data, error } = useQuery({
    queryKey: ["packages", workspace, item.cve, page],
    queryFn: ({ signal }) =>
      advisoryApi.packages(workspace, item.cve, page, signal),
  });
  return (
    <div className="border-l border-teal-600 pl-4 mb-6 space-y-4 break-words">
      <h3 className="font-medium">Published evidence</h3>
      {item.sources.map((source) => (
        <div key={source.source} className="space-y-1">
          <a
            className={link}
            target="_blank"
            rel="noreferrer"
            href={source.url}
          >
            {feeds[source.source]} · {date(source.updated)}{" "}
            <ArrowUpRight size={14} />
          </a>
          <p className="text-zinc-300">{source.summary}</p>
          {source.action && <p>Recommended action · {source.action}</p>}
        </div>
      ))}
      <h3 className="font-medium">Latest package reviews</h3>
      {error ? (
        <p role="alert">{message(error)}</p>
      ) : !data ? (
        <p role="status">Loading reviews…</p>
      ) : !data.count ? (
        <p className={dim}>No matching review. Device exposure is unknown.</p>
      ) : (
        <>
          {data.results.map((p, i) => (
            <div className="bg-zinc-900 rounded-md p-3 space-y-1" key={i}>
              <p>
                <span className="font-mono">
                  {p.package} {p.installed}
                </span>{" "}
                ·{" "}
                <span
                  className={
                    p.status === "affected" ? "text-amber-300" : "text-zinc-200"
                  }
                >
                  {label(p.status)}
                </span>
              </p>
              <p className={dim}>
                {p.agent
                  ? p.agent + " · " + p.agent_id
                  : "Device and installed version hidden"}{" "}
                · {date(p.observed)}
              </p>
              <p>
                Vendor reference {p.reference} ·{" "}
                {p.fixed ? "Fixed version " + p.fixed : "Fixed version unknown"}
              </p>
            </div>
          ))}
          <Pager page={page} count={data.count} go={go} />
        </>
      )}
    </div>
  );
}

function List({ workspace }: { workspace: number }) {
  const [params, setParams] = useState(() => {
    const q = new URLSearchParams(location.search).get("q");
    return new URLSearchParams(q ? { q } : {});
  });
  const [open, setOpen] = useState("");
  const page = Number(params.get("page") || 1);
  const { data, error } = useQuery({
    queryKey: ["catalog", workspace, params.toString()],
    queryFn: ({ signal }) => advisoryApi.list(workspace, params, signal),
  });
  function go(next: number) {
    const updated = new URLSearchParams(params);
    updated.set("page", String(next));
    setParams(updated);
    setOpen("");
  }
  return (
    <>
      <Training workspace={workspace} />
      <section className="space-y-4">
        <div className="flex items-center gap-3 flex-wrap">
          <h2 className="text-lg font-medium">Vulnerability catalog</h2>
          {data && (
            <span className={dim}>
              {data.reviewed_agents} agents with inventory reviews
            </span>
          )}
        </div>
        <p className={dim}>
          A CISA KEV listing means exploitation has been observed elsewhere.
          Check the vendor review for each device.
        </p>
        {data?.feeds.map((f) => (
          <p
            key={f.source}
            className={f.error || f.stale ? "text-amber-300" : "text-zinc-300"}
          >
            {feeds[f.source]} ·{" "}
            {f.succeeded
              ? "Last sync " + new Date(f.succeeded).toLocaleString()
              : "No successful sync"}
            {f.published && " · Source revision " + date(f.published)}
            {f.error && " · " + f.error}
            {f.stale && f.succeeded && " · Sync overdue"}
          </p>
        ))}
        <form
          className="flex gap-2 flex-wrap items-center"
          onSubmit={(e) => {
            e.preventDefault();
            const args = new URLSearchParams();
            new FormData(e.currentTarget).forEach((v, k) => {
              if (String(v).trim()) args.set(k, String(v).trim());
            });
            setParams(args);
            setOpen("");
          }}
          onReset={() => {
            setParams(new URLSearchParams());
            setOpen("");
          }}
        >
          <input
            aria-label="Search advisories"
            name="q"
            defaultValue={params.get("q") || ""}
            maxLength={100}
            className={style + " min-w-0 flex-1 basis-48"}
            placeholder="CVE ID, product or advisory"
          />
          <select className={style} name="severity" aria-label="Severity">
            <option value="">All severities</option>
            {Object.keys(colors).map((key) => (
              <option key={key} value={key}>
                {key}
              </option>
            ))}
          </select>
          <select className={style} name="status" aria-label="Package status">
            <option value="">All reviews</option>
            {["affected", "fixed", "not_affected", "under_investigation"].map(
              (key) => (
                <option key={key} value={key}>
                  {label(key)}
                </option>
              ),
            )}
          </select>
          <label className="flex items-center gap-2 mx-1">
            <input type="checkbox" name="kev" value="true" />
            KEV only
          </label>
          <Button>
            <Search />
            Search
          </Button>
          <Button variant="outline" type="reset">
            Clear
          </Button>
        </form>
        {error ? (
          <p role="alert">{message(error)}</p>
        ) : !data ? (
          <p role="status">Loading catalog…</p>
        ) : !data.feeds.some((f) => f.succeeded) ? (
          <p>
            No catalog available. An operator can import a free public feed.
          </p>
        ) : (
          <>
            <div className="flex justify-between items-center flex-wrap gap-2">
              <p aria-live="polite">
                {data.count.toLocaleString()} matching advisories
              </p>
              <Pager count={data.count} page={page} go={go} />
            </div>
            <ul className="divide-y divide-zinc-800">
              {data.results.map((item) => {
                const active = item.cve === open;
                const reviewed = Object.values(item.statuses).reduce(
                  (sum, v) => sum + v,
                  0,
                );
                return (
                  <li key={item.cve}>
                    <button
                      aria-expanded={active}
                      onClick={() => setOpen(active ? "" : item.cve)}
                      className="w-full py-4 text-left grid gap-2 md:gap-5 md:grid-cols-[12rem_minmax(0,1fr)_10rem_1.5rem] items-center hover:bg-zinc-900/50"
                    >
                      <span>
                        <span className="font-mono text-teal-300">
                          {item.cve}
                        </span>
                        <span className={"block mt-1 " + colors[item.severity]}>
                          {item.withdrawn
                            ? "Rejected record"
                            : item.score == null
                              ? "CVSS unknown"
                              : "CVSS " +
                                item.scale +
                                " · " +
                                item.score.toFixed(1) +
                                " " +
                                item.severity}
                        </span>
                      </span>
                      <span className="line-clamp-2 break-words text-zinc-300">
                        {item.sources[0].summary}
                      </span>
                      <span>
                        {item.kev && (
                          <span className="text-amber-300 font-medium block">
                            CISA KEV
                          </span>
                        )}
                        {reviewed
                          ? reviewed +
                            " reviews · " +
                            item.statuses.affected +
                            " affected"
                          : "No review"}
                      </span>
                      <ChevronDown
                        size={17}
                        className={active ? "rotate-180" : dim}
                      />
                    </button>
                    {active && <Detail item={item} workspace={workspace} />}
                  </li>
                );
              })}
            </ul>
            {data.count > 10 && (
              <Pager count={data.count} page={page} go={go} />
            )}
          </>
        )}
      </section>
    </>
  );
}

export default function Advisories() {
  const memberships = useAppSelector((s) => s.auth.user?.memberships) ?? [];
  const [chosen, setChosen] = useState(
    Number(new URLSearchParams(location.search).get("workspace") || 0),
  );
  const workspace =
    memberships.find((item) => item.workspace_id === chosen)?.workspace_id ??
    memberships[0]?.workspace_id;
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { retry: false, gcTime: 0, refetchOnWindowFocus: false },
        },
      }),
  );
  return (
    <QueryClientProvider client={client}>
      <div className="space-y-6 text-sm">
        <div className="flex flex-wrap gap-3 items-center">
          <h1 className="text-2xl font-semibold mr-auto">Advisories</h1>
          {workspace && (
            <>
              <select
                aria-label="Workspace"
                value={workspace}
                className={style}
                onChange={(e) => setChosen(Number(e.target.value))}
              >
                {memberships.map((item) => (
                  <option key={item.workspace_id} value={item.workspace_id}>
                    {item.name}
                  </option>
                ))}
              </select>
              <Button
                variant="outline"
                onClick={() => client.invalidateQueries()}
              >
                <RefreshCw />
                Refresh
              </Button>
            </>
          )}
        </div>
        {workspace ? (
          <List key={workspace} workspace={workspace} />
        ) : (
          <p>Workspace membership is required to view advisories.</p>
        )}
      </div>
    </QueryClientProvider>
  );
}
