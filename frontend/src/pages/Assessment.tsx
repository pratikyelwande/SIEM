import { useState } from "react";
import { Link } from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
  useMutation,
  useQuery,
} from "@tanstack/react-query";
import { FileUp, Radio, Map, Activity, Search } from "lucide-react";
import { message, networkApi } from "@/lib/api";
import { assets, get } from "@/lib/visibility";
import { useAppSelector } from "@/store/hooks";
import Services, { Report } from "./Services";
import PacketLab from "./PacketLab";
import "./visibility.css";

const reviews = {
  "Open ports": "state=open",
  "Newly open ports": "change=newly+open",
  "Confirmed closures": "change=confirmed+closure",
  "Service changes": "change=service+changed",
  "Filtered ports": "state=filtered",
  "Unobserved ports": "change=not+observed",
  "All observations": "",
};

function PortReview({ ws }: { ws: number }) {
  const [address, setAddress] = useState("");
  const [filter, setFilter] = useState(reviews["Open ports"]);
  const { data, error } = useQuery({
    queryKey: ["assets", ws, 1],
    queryFn: ({ signal }) => get(ws, "assets/?page=1", assets, signal),
  });
  const choices = data?.results.filter((a) => !a.retired) ?? [];
  const lookup = useMutation({
    mutationFn: (target: string) => networkApi.portReport(ws, target),
    gcTime: 0,
  });
  const result = lookup.data;
  return (
    <div className="space-y-4">
      <form
        className="panel"
        onSubmit={(e) => {
          e.preventDefault();
          if (!lookup.isPending) lookup.mutate(address);
        }}
      >
        <div>
          <h2>Review port exposure</h2>
          <small>
            Uses the latest imported Nmap report for one approved IP.
          </small>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <label className="grid gap-2 flex-auto text-sm">
            Approved IP address
            <input
              type="text"
              value={address}
              onChange={(e) => {
                setAddress(e.target.value);
                lookup.reset();
              }}
              autoComplete="off"
              spellCheck={false}
              placeholder="Enter IPv4 or IPv6"
              list="approved-addresses"
              maxLength={45}
              required
              disabled={lookup.isPending}
            />
          </label>
          <datalist id="approved-addresses">
            {choices.map((asset) => (
              <option key={asset.id} value={asset.target}>
                {asset.fixture ? "Fixture · " : ""}
                {asset.role}
              </option>
            ))}
          </datalist>
          <label className="grid gap-2 flex-auto text-sm">
            Review type
            <select value={filter} onChange={(e) => setFilter(e.target.value)}>
              {Object.entries(reviews).map(([label, value]) => (
                <option key={label} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <button
            className="act"
            type="submit"
            disabled={lookup.isPending || !address.trim()}
          >
            <Search size={15} aria-hidden />
            {lookup.isPending ? "Looking up…" : "Review ports"}
          </button>
        </div>
        {error && (
          <small>
            Suggestions unavailable. You can still enter an approved IP.
          </small>
        )}
        {data?.count === 0 && (
          <small>
            No assets yet. Start in Asset approvals, then import a report.
          </small>
        )}
        {choices.length > 0 && !address && (
          <div className="row">
            <small>Recent approvals</small>
            {choices.slice(0, 3).map((asset) => (
              <button
                key={asset.id}
                type="button"
                className="ui-pill"
                onClick={() => setAddress(asset.target)}
              >
                {asset.fixture ? "Fixture · " : ""}
                {asset.target}
              </button>
            ))}
          </div>
        )}
        {lookup.error && <p role="alert">{message(lookup.error)}</p>}
        {result && !result.report && (
          <p role="status">
            {result.fixture ? "Fixture · " : ""}Approved IP. No reports yet. Use
            Import Nmap XML to add the first report.
          </p>
        )}
      </form>
      {result?.report && (
        <Report
          key={result.report + filter}
          ws={ws}
          pk={result.report}
          asset={result.asset}
          preset={new URLSearchParams(filter)}
        />
      )}
    </div>
  );
}

function AssessmentWorkspace() {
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
  return (
    <div className="nv space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1">
          <h1>Assessment Lab</h1>
          <p className="text-sm text-slate-400">
            Compare approved reports or try a simulation. No traffic is sent.
          </p>
        </div>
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

      <div className="flex flex-wrap items-center gap-2">
        {admin && (
          <button
            type="button"
            className="act"
            aria-pressed={active === "ports"}
            onClick={() => setTab("ports")}
          >
            <Search size={15} /> Port review
          </button>
        )}
        <button
          type="button"
          className="act"
          aria-pressed={active === "xml"}
          onClick={() => setTab("xml")}
        >
          <FileUp size={15} /> {admin ? "Import Nmap XML" : "Report history"}
        </button>
        <button
          type="button"
          className="act"
          aria-pressed={active === "sim"}
          onClick={() => setTab("sim")}
        >
          <Radio size={15} /> Packet simulator
        </button>
        <div className="flex flex-wrap gap-2 ml-auto text-xs">
          {admin && (
            <Link
              className="ui-pill hover:border-teal-400/50"
              to={"/network?workspace=" + ws + "&view=assets"}
            >
              Asset approvals
            </Link>
          )}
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
