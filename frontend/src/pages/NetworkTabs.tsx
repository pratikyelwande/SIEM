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
  const pinned = params.get("interface_id") || "";
  const focused = view === "planning" && !!pinned;
  const choices = Object.entries(tabs).filter(([k]) => k !== "assets" || admin);
  const main = ["identity", "services", "map", "planning"];
  const target = (k: string) => "/network?workspace=" + ws + "&view=" + k;
  const active = choices.find(([key]) => key === view);
  function menu(items: typeof choices, title: string, style: string) {
    return (
      <select
        aria-label={title}
        className={style}
        value={items.some(([key]) => key === view) ? view : ""}
        onChange={(e) => set({ workspace: String(ws), view: e.target.value })}
      >
        <option disabled value="">
          More views
        </option>
        {items.map(([key, label]) => (
          <option key={key} value={key}>
            {label}
          </option>
        ))}
      </select>
    );
  }
  return (
    <div className="nv space-y-4">
      {focused ? (
        <div className="flex flex-wrap items-center gap-4 text-sm">
          <Link
            className="text-teal-300"
            to={
              target("identity") + "&interface_id=" + encodeURIComponent(pinned)
            }
          >
            ← Interface history
          </Link>
          <Link className="text-teal-300" to={target("planning")}>
            All interfaces
          </Link>
          <span className="text-zinc-400 ml-auto">{m.name}</span>
        </div>
      ) : (
        <nav aria-label="Network views" className="network-views">
          {main.map((k) => (
            <Link
              key={k}
              aria-current={view === k ? "page" : undefined}
              to={target(k)}
            >
              {tabs[k as keyof typeof tabs]}
            </Link>
          ))}
          {menu(
            choices.filter(([k]) => !main.includes(k)),
            "More network views",
            "network-extra",
          )}
          {menu(choices, "Network view", "network-picker")}
          {view !== "identity" && memberships.length > 1 && (
            <select
              aria-label="Network workspace"
              className="ml-auto"
              value={ws}
              onChange={(e) => set({ view, workspace: e.target.value })}
            >
              {memberships.map((x) => (
                <option key={x.workspace_id} value={x.workspace_id}>
                  {x.name}
                </option>
              ))}
            </select>
          )}
          {active && !main.includes(view) && (
            <span className="sr-only">{active[1]}</span>
          )}
        </nav>
      )}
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
        <Planning
          key={[ws, pinned, params.get("activity")].join("/")}
          {...props}
        />
      ) : view === "services" || (view === "assets" && admin) ? (
        <Services key={ws + view} {...props} approving={view === "assets"} />
      ) : (
        <p>View unavailable.</p>
      )}
    </div>
  );
}
