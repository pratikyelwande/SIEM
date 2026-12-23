import { useState } from "react";
import { Link } from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { ShieldCheck, FileUp, Radio, Map, Activity } from "lucide-react";
import { useAppSelector } from "@/store/hooks";
import Services from "./Services";
import PacketLab from "./PacketLab";
import "./visibility.css";

function AssessmentWorkspace() {
  const memberships = useAppSelector((s) => s.auth.user?.memberships) ?? [];
  const [selectedWs, setSelectedWs] = useState(0);
  const [tab, setTab] = useState<"xml" | "sim">("xml");
  const m =
    memberships.find((v) => v.workspace_id === selectedWs) ?? memberships[0];
  // Warm cache isn't needed across switches; query stays scoped to current workspace
  useQuery({
    queryKey: ["assessment-ping", m?.workspace_id],
    queryFn: () => Promise.resolve(m?.workspace_id ?? 0),
    enabled: !!m,
  });
  if (!m) {
    return (
      <section className="space-y-4">
        <h1>Assessment Lab</h1>
        <p className="ui-card p-6 text-slate-300">
          No workspace access yet. Ask your operator to grant access, then
          reload.
        </p>
      </section>
    );
  }
  const ws = m.workspace_id;
  const admin = m.role === "admin";
  return (
    <div className="nv space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className="ui-pill ui-pill-mint">
              <ShieldCheck size={13} /> Authorized Offline Workflow
            </span>
          </div>
          <h1>Assessment Lab</h1>
          <p className="text-sm text-slate-400 max-w-2xl">
            Import operator-produced Nmap XML for approved assets and replay
            zero-traffic response scenarios. Browser-triggered scans against
            arbitrary targets are disabled.
          </p>
        </div>
        <select
          aria-label="Assessment workspace"
          value={ws}
          onChange={(e) => setSelectedWs(Number(e.target.value))}
        >
          {memberships.map((x) => (
            <option value={x.workspace_id} key={x.workspace_id}>
              {x.name}
            </option>
          ))}
        </select>
      </header>

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          className="act"
          aria-pressed={tab === "xml"}
          onClick={() => setTab("xml")}
        >
          <FileUp size={15} /> Offline Nmap XML Import
        </button>
        <button
          type="button"
          className="act"
          aria-pressed={tab === "sim"}
          onClick={() => setTab("sim")}
        >
          <Radio size={15} /> Zero-Traffic Simulator
        </button>
        <div className="flex flex-wrap gap-2 ml-auto text-xs">
          <Link
            className="ui-pill hover:border-teal-400/50"
            to={"/network?workspace=" + ws + "&view=assets"}
          >
            Asset approvals
          </Link>
          <Link
            className="ui-pill hover:border-teal-400/50"
            to={"/network?workspace=" + ws + "&view=route"}
          >
            <Map size={12} /> Route hops
          </Link>
          <Link
            className="ui-pill hover:border-teal-400/50"
            to={"/network?workspace=" + ws + "&view=capture"}
          >
            <Activity size={12} /> Flow history
          </Link>
          <Link
            className="ui-pill hover:border-teal-400/50"
            to={"/network?workspace=" + ws + "&view=map"}
          >
            Network map
          </Link>
        </div>
      </div>

      {tab === "xml" ? (
        <Services key={ws} ws={ws} admin={admin} approving={false} />
      ) : (
        <PacketLab />
      )}
    </div>
  );
}

export default function Assessment() {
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
      <AssessmentWorkspace />
    </QueryClientProvider>
  );
}
