import { Link, useSearchParams } from "react-router-dom";
import { useAppSelector } from "@/store/hooks";
import Topology from "./Topology";
import Findings from "./Findings";
import Planning from "./Planning";
import PacketLab from "./PacketLab";
import Services from "./Services";
import "./visibility.css";

const tabs = {
  identity: "Identity",
  services: "Services",
  simulator: "Packet simulator",
  planning: "Change planning",
  route: "Route hops",
  capture: "Flow history",
  map: "Network map",
  findings: "Service alerts",
  assets: "Asset approvals",
};
export default function NetworkTabs({
  children,
  runs,
}: {
  children: React.ReactNode;
  runs: (kind: string, ws: number) => React.ReactNode;
}) {
  const [params, set] = useSearchParams();
  const memberships = useAppSelector((s) => s.auth.user?.memberships) ?? [];
  const m =
    memberships.find(
      (v) => String(v.workspace_id) === params.get("workspace"),
    ) ?? memberships[0];
  if (!m) return <p>No workspace access.</p>;
  const view = params.get("view") ?? "identity",
    ws = m.workspace_id,
    admin = m.role === "admin";
  const props = { ws, admin };
  return (
    <div className="nv space-y-4">
      <nav
        aria-label="Network views"
        className="flex flex-wrap items-center gap-2"
      >
        {Object.entries(tabs)
          .filter(([k]) => k !== "assets" || admin)
          .map(([k, v]) => (
            <Link
              key={k}
              aria-current={view === k ? "page" : undefined}
              to={"/network?workspace=" + ws + "&view=" + k}
            >
              {v}
            </Link>
          ))}
        {view !== "identity" && (
          <select
            aria-label="Network workspace"
            className="ml-auto"
            value={ws}
            onChange={(e) => set({ view, workspace: e.target.value })}
          >
            {memberships.map((x) => (
              <option value={x.workspace_id} key={x.workspace_id}>
                {x.name}
              </option>
            ))}
          </select>
        )}
      </nav>
      {view === "identity" ? (
        children
      ) : view === "route" || view === "capture" ? (
        runs(view, ws)
      ) : view === "findings" ? (
        <Findings ws={ws} key={ws} />
      ) : view === "simulator" ? (
        <PacketLab />
      ) : view === "map" ? (
        <Topology key={ws} ws={ws} />
      ) : view === "planning" ? (
        <Planning key={ws} {...props} />
      ) : view === "services" || (view === "assets" && admin) ? (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_20rem] items-start">
          <Services key={ws + view} {...props} approving={view === "assets"} />
          {view === "services" && (
            <aside className="space-y-4" aria-label="Assessment companions">
              <div className="panel">
                <h3>Route Hops &amp; Packet Flow</h3>
                <small>
                  Read-only observations and synthetic timelines beside this
                  assessment. No scans or captures run from the browser.
                </small>
                <div className="flex flex-col gap-2">
                  <Link to={"/network?workspace=" + ws + "&view=route"}>
                    Route hops
                  </Link>
                  <Link to={"/network?workspace=" + ws + "&view=capture"}>
                    Packet flow history
                  </Link>
                  <Link to={"/network?workspace=" + ws + "&view=map"}>
                    Network map
                  </Link>
                  <Link to={"/network?workspace=" + ws + "&view=simulator"}>
                    Packet simulator
                  </Link>
                </div>
              </div>
            </aside>
          )}
        </div>
      ) : (
        <p>View unavailable.</p>
      )}
    </div>
  );
}
