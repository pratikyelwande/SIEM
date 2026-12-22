import { Link } from "react-router-dom";
import { useCallback, useEffect, useState } from "react";
import { useAppSelector } from "@/store/hooks";
import { api, message, type Agent } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export default function Agents() {
  const memberships =
    useAppSelector((state) => state.auth.user?.memberships) ?? [];
  const admins = memberships.filter((m) => m.role === "admin");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<{ count: number; results: Agent[] }>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [revealed, setRevealed] = useState(false);
  const [secret, setSecret] = useState<{ agent: Agent; token: string }>();
  const load = useCallback(async () => {
    setError("");
    setData(undefined);
    setBusy(true);
    try {
      setData(await api.agents(page));
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }, [page]);
  useEffect(() => {
    void load();
  }, [load]);

  async function change(
    action: () => Promise<{ agent: Agent; token?: string }>,
  ) {
    setBusy(true);
    setError("");
    setRevealed(false);
    setSecret(undefined);
    try {
      const { agent, token } = await action();
      if (token) setSecret({ agent, token });
      await load();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="font-semibold text-3xl tracking-tight">Agents</h1>
        <Button variant="outline" disabled={busy} onClick={load}>
          Refresh
        </Button>
      </div>
      {!memberships.length && (
        <p>
          No workspace access yet. Ask your operator to grant access, then
          reload.
        </p>
      )}
      {admins.length > 0 && (
        <form
          className="grid md:grid-cols-[1fr_1fr_2fr_auto] items-end gap-3 p-5 bg-zinc-900 rounded-lg text-sm"
          onSubmit={(e) => {
            e.preventDefault();
            const form = new FormData(e.currentTarget);
            void change(() =>
              api.register(
                Number(form.get("workspace")),
                String(form.get("name")),
                String(form.get("id")).trim() || undefined,
                String(form.get("kind")),
                String(form.get("endpoint")).trim(),
              ),
            );
          }}
        >
          <label>
            Workspace
            <select
              name="workspace"
              className="w-full mt-2 h-10 rounded-md bg-zinc-950 px-2"
            >
              {admins.map((m) => (
                <option key={m.workspace_id} value={m.workspace_id}>
                  {m.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Agent name
            <Input className="mt-2" name="name" required maxLength={100} />
          </label>
          <label>
            Agent ID
            <Input
              name="id"
              required
              placeholder="UUID from python -m python_agent --identity"
              className="mt-2"
            />
          </label>
          <label>
            Machine type
            <select
              name="kind"
              className="block mt-2 w-full rounded-md h-10 bg-zinc-950 px-2"
            >
              <option value="local">Local Linux</option>
              <option value="physical">Physical server</option>
              <option value="virtual">Virtual machine</option>
              <option value="aws">AWS EC2</option>
              <option value="cloud">Other cloud</option>
            </select>
          </label>
          <label className="md:col-span-2">
            IP or hostname · optional inventory label
            <Input
              name="endpoint"
              maxLength={253}
              className="mt-2"
              placeholder="No connection is initiated"
            />
          </label>
          <Button disabled={busy || !!secret}>Register agent</Button>
        </form>
      )}
      {secret && (
        <div className="rounded-lg border border-teal-800 p-5 space-y-3">
          <p>
            Save the credential for {secret.agent.name} now. It will only appear
            once.
          </p>
          <p className="break-all">
            Agent ID <code>{secret.agent.id}</code>
          </p>
          <label className="block">
            Token
            <Input
              readOnly
              type={revealed ? "text" : "password"}
              autoComplete="off"
              onFocus={(e) => e.target.select()}
              value={secret.token}
            />
          </label>
          <Button
            className="mr-3"
            variant="outline"
            onClick={() => setRevealed(!revealed)}
          >
            {revealed ? "Hide token" : "Show token"}
          </Button>
          <Button onClick={() => setSecret(undefined)}>
            Dismiss credential
          </Button>
        </div>
      )}
      {error && (
        <p role="alert" className="text-rose-400">
          {error}
        </p>
      )}
      {busy && <p role="status">Updating registry…</p>}
      {data &&
        memberships.length > 0 &&
        (data.count === 0 ? (
          <p>No registered agents in your workspaces.</p>
        ) : (
          <>
            <div className="overflow-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-zinc-400">
                  <tr>
                    {[
                      "Agent",
                      "Workspace",
                      "Credential",
                      "Last heartbeat",
                      "Actions",
                    ].map((title) => (
                      <th className="font-medium pb-3" key={title}>
                        {title}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((agent) => {
                    const membership = memberships.find(
                      (m) => m.workspace_id === agent.workspace_id,
                    );
                    return (
                      <tr key={agent.id} className="border-t border-zinc-800">
                        <td className="py-5 pr-4">
                          {agent.name} · {agent.kind}
                          {agent.endpoint && (
                            <div className="text-sm break-all">
                              {agent.endpoint}
                            </div>
                          )}
                          <Link
                            className="block text-teal-300 hover:underline"
                            to={"/agents/" + agent.id + "/health"}
                          >
                            <span aria-hidden="true">Agent details · </span>View
                            health
                          </Link>
                          <Link
                            className="block text-teal-300 hover:underline"
                            to={"/agents/" + agent.id + "/lab"}
                          >
                            Lab tests
                          </Link>
                          <div className="text-zinc-400 font-mono text-xs">
                            {agent.id}
                          </div>
                        </td>
                        <td className="pr-4">{membership?.name}</td>
                        <td className="pr-4">
                          {agent.active ? "Issued" : "Revoked"}
                        </td>
                        <td className="pr-4">
                          {agent.last_seen
                            ? new Date(agent.last_seen).toLocaleString()
                            : "Never"}
                        </td>
                        <td>
                          {membership?.role === "admin" && (
                            <div className="flex gap-3">
                              <button
                                disabled={busy || !!secret}
                                onClick={() =>
                                  confirm(
                                    "Invalidate the old token and issue a new one?",
                                  ) && change(() => api.rotate(agent.id))
                                }
                              >
                                Rotate
                              </button>
                              {agent.active && (
                                <button
                                  className="text-rose-400"
                                  disabled={busy || !!secret}
                                  onClick={() =>
                                    confirm("Revoke this agent’s token?") &&
                                    change(() => api.revoke(agent.id))
                                  }
                                >
                                  Revoke
                                </button>
                              )}
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div className="flex gap-4 items-center text-sm">
              <Button
                disabled={busy || page === 1}
                onClick={() => setPage(page - 1)}
              >
                Previous
              </Button>
              Page {page} of {Math.ceil(data.count / 50)}
              <Button
                disabled={busy || page * 50 >= data.count}
                onClick={() => setPage(page + 1)}
              >
                Next
              </Button>
            </div>
          </>
        ))}
    </section>
  );
}
