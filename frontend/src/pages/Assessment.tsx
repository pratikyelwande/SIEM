import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { FileUp, Radio, Search } from "lucide-react";
import { useAppSelector } from "@/store/hooks";
import Services from "./Services";
import PacketLab from "./PacketLab";
import PortReview from "./PortReview";
import "./visibility.css";
import "./assessment.css";

function AssessmentWorkspace() {
  const navigate = useNavigate();
  const memberships = useAppSelector((s) => s.auth.user?.memberships) ?? [];
  const [selectedWs, setSelectedWs] = useState(0);
  const [tab, setTab] = useState<"ports" | "xml" | "sim">("ports");
  const m =
    memberships.find((v) => v.workspace_id === selectedWs) ?? memberships[0];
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
  const active = !admin && tab === "ports" ? "xml" : tab;
  const tools = [
    ["ports", "Port review", Search],
    ["xml", admin ? "Import Nmap XML" : "Report history", FileUp],
    ["sim", "Packet simulator", Radio],
  ] as const;
  const available = tools.filter(([key]) => admin || key !== "ports");
  const links = Object.entries({
    assets: "Asset approvals",
    route: "Route hops",
    capture: "Flow history",
    map: "Network map",
  }).filter(([key]) => admin || key !== "assets");
  const networkLink = (view: string) =>
    "/network?workspace=" + ws + "&view=" + view;
  return (
    <div className="nv assessment space-y-4">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <h1>Assessment Lab</h1>
        <select
          aria-label="Assessment workspace"
          value={ws}
          onChange={(e) => {
            setSelectedWs(Number(e.target.value));
            setTab("ports");
          }}
        >
          {memberships.map((x) => (
            <option value={x.workspace_id} key={x.workspace_id}>
              {x.name}
            </option>
          ))}
        </select>
      </header>

      <div className="assessment-tools">
        {available.map(([key, label, Icon]) => (
          <button
            type="button"
            className="act"
            key={key}
            aria-pressed={active === key}
            onClick={() => setTab(key)}
          >
            <Icon aria-hidden size={15} /> {label}
          </button>
        ))}
        <div className="assessment-links">
          {links.map(([key, label]) => (
            <Link key={key} to={networkLink(key)}>
              {label}
            </Link>
          ))}
        </div>
        <select
          aria-label="Assessment view"
          value={active}
          onChange={(e) => {
            const value = e.target.value;
            const tool = available.find(([key]) => key === value);
            if (tool) setTab(tool[0]);
            else if (links.some(([key]) => key === value))
              navigate(networkLink(value));
          }}
        >
          {available.map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
          <optgroup label="Network">
            {links.map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </optgroup>
        </select>
      </div>

      {active === "ports" ? (
        <PortReview key={ws} ws={ws} />
      ) : active === "xml" ? (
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
