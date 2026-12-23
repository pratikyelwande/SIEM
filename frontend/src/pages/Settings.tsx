import "./overview.css";
import { useState } from "react";
import { Link } from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { workspaceReports, message } from "@/lib/api";
import { remember } from "@/lib/preferences";
import { useAppSelector } from "@/store/hooks";

function History({ workspace }: { workspace: number }) {
  const [page, select] = useState(1);
  const { data, error, refetch } = useQuery({
    queryKey: ["audit", workspace, page],
    retry: false,
    queryFn: ({ signal }) =>
      workspaceReports.audit(
        workspace,
        page,
        AbortSignal.any([signal, AbortSignal.timeout(15000)]),
      ),
  });
  if (error)
    return (
      <p role="alert">
        {message(error)}{" "}
        <button className="action" onClick={() => void refetch()}>
          Retry
        </button>
      </p>
    );
  if (!data) return <p role="status">Loading audit history…</p>;
  return (
    <>
      {!data.count && <p>No activity recorded.</p>}
      <ol className="divide-y divide-zinc-800">
        {data.results.map((item) => (
          <li key={item.id} className="py-3 grid gap-1 sm:grid-cols-3">
            <time dateTime={item.at} className="text-zinc-400">
              {new Date(item.at).toLocaleString()}
            </time>
            <span>{item.action}</span>
            <span>{item.actor ?? "No user recorded"}</span>
          </li>
        ))}
      </ol>
      <div className="flex gap-3 items-center flex-wrap">
        <span className="text-zinc-400 mr-auto">
          {data.count} records · Page {page}
        </span>
        <Button
          size="sm"
          variant="outline"
          disabled={page === 1}
          onClick={() => select(page - 1)}
        >
          Newer
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={page * 25 >= data.count || page >= 10000}
          onClick={() => select(page + 1)}
        >
          Older
        </Button>
      </div>
    </>
  );
}

export default function Settings() {
  const [client] = useState(
    () => new QueryClient({ defaultOptions: { queries: { gcTime: 0 } } }),
  );
  const memberships = useAppSelector((s) => s.auth.user?.memberships) ?? [];
  const [chosen, setChosen] = useState(0);
  const scope =
    memberships.find((m) => m.workspace_id === chosen) ?? memberships[0];
  const [reduce, setReduce] = useState(
    () => document.documentElement.dataset.reduceMotion === "true",
  );
  return (
    <div className="settings space-y-5 text-sm">
      <h1>Settings</h1>
      <section className="surface p-5 space-y-3">
        <h2>Appearance</h2>
        <label className="flex items-center gap-3">
          <input
            type="checkbox"
            checked={reduce}
            onChange={(e) => {
              const value = e.target.checked;
              setReduce(value);
              remember("reduceMotion", value);
              document.documentElement.dataset.reduceMotion = String(value);
            }}
          />
          Reduce motion on this browser
        </label>
        <p className="text-zinc-400">
          Your system’s reduced motion preference always takes priority.
        </p>
      </section>
      <section className="surface p-5 space-y-4">
        <h2>Workspace access</h2>
        {scope ? (
          <div className="flex items-center flex-wrap gap-3">
            <select
              aria-label="Workspace"
              className="rounded-lg border bg-zinc-950 p-2 max-w-full"
              value={scope.workspace_id}
              onChange={(e) => setChosen(Number(e.target.value))}
            >
              {memberships.map((m) => (
                <option key={m.workspace_id} value={m.workspace_id}>
                  {m.name}
                </option>
              ))}
            </select>
            <span>
              Your role · {scope.role === "admin" ? "Administrator" : "Analyst"}
            </span>
          </div>
        ) : (
          <p>No workspace access yet.</p>
        )}
        <p className="text-zinc-400">
          A local operator manages roles and workspace membership.
        </p>
      </section>
      {scope && (
        <>
          <section className="surface p-5 space-y-3 leading-relaxed text-zinc-300">
            <h2>Collection and retention</h2>
            <p>
              Collectors run on each host. Review its last check-in and samples
              in{" "}
              <Link className="action" to="/agents">
                Agents
              </Link>
              . Enabling a collector or sharing router data requires local
              authorization.
            </p>
            <p>
              Event receipts and search copies have no automatic expiry by
              default. Health and network cleanup require explicit local
              operator action. Linked network evidence is protected.
            </p>
            <p>
              Offline advisory imports use operator-approved files. Review feed
              status in{" "}
              <Link className="action" to="/advisories">
                Advisories
              </Link>
              .
            </p>
          </section>
          <section className="surface p-5 space-y-4">
            <h2>Audit history</h2>
            {scope.role === "admin" ? (
              <QueryClientProvider client={client}>
                <History
                  key={scope.workspace_id}
                  workspace={scope.workspace_id}
                />
              </QueryClientProvider>
            ) : (
              <p className="text-zinc-400">
                Workspace administrators can view audit history.
              </p>
            )}
          </section>
        </>
      )}
    </div>
  );
}
