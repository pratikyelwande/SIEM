import "./overview.css";
import { get, findings } from "@/lib/visibility";
import Identity from "./Identity";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import {
  Activity,
  ArrowRight,
  Bell,
  CalendarDays,
  ChevronRight,
  FolderOpen,
  Layers3,
  Monitor,
  RefreshCw,
  type LucideIcon,
} from "lucide-react";
import { useAppSelector } from "@/store/hooks";
import {
  workspaceReports,
  message,
  type Period,
  type OverviewData,
} from "@/lib/api";

const number = (value: number) => value.toLocaleString();
const clock = (d: string) =>
  new Date(d).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "UTC",
  });
const detectors = {
  cpu_sustained: "Sustained CPU",
  memory_sustained: "Sustained memory",
  cpu_spike: "CPU deviation",
  memory_spike: "Memory deviation",
  service_open: "Service exposure",
  application_signal: "Application warning",
  auth_failures: "Authentication rule",
  identity_change: "Network identity change",
  transformer: "BGL Transformer",
};

function Metric({
  label,
  value,
  hint,
  icon: Icon,
  to,
}: {
  label: string;
  value: number;
  hint: string;
  icon: LucideIcon;
  to: string;
}) {
  return (
    <Link to={to} className="metric surface">
      <span className="flex items-center gap-2">
        <Icon size={16} />
        {label}
      </span>
      <strong>{number(value)}</strong>
      <span className="subtle">{hint}</span>
    </Link>
  );
}

function Timeline({ data }: { data: OverviewData }) {
  const [mode, select] = useState<"events" | "alerts">("events");
  const [index, inspect] = useState<number | null>(null);
  const [focus, setFocus] = useState(data.series.length - 1);
  const week = data.period === "week";
  const series = data.series;
  const peak = Math.max(...series.map((b) => b[mode]));
  const scale = peak < 4 ? Math.max(peak, 1) : Math.ceil(peak / 4) * 4;
  const ticks = scale <= 3 ? scale : 4;
  const bin = series[index ?? series.length - 1];
  const date = (s: string) =>
    new Date(s).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      timeZone: "UTC",
    });
  const time = (s: string) => date(s) + (week ? "" : " · " + clock(s)) + " UTC";
  return (
    <section className="surface timeline">
      <div className="panel-title">
        <h2>Activity</h2>
        <div className="segments" role="group" aria-label="Activity measure">
          {(["events", "alerts"] as const).map((field) => (
            <button
              type="button"
              key={field}
              aria-pressed={mode === field}
              onClick={() => select(field)}
            >
              {field === "events" ? "Events" : "Alerts"}
            </button>
          ))}
        </div>
      </div>
      <div className="subtle readout">
        <span>{time(bin.at)}</span>
        <span>
          {number(bin.events)} {bin.events === 1 ? "event" : "events"} ·{" "}
          {number(bin.alerts)} {bin.alerts === 1 ? "alert" : "alerts"}
        </span>
      </div>
      {peak === 0 ? (
        <div className="chart-empty">No {mode} in this period</div>
      ) : (
        <div className="plot" data-mode={mode}>
          <div className="grid-lines" aria-hidden="true">
            {Array.from({ length: ticks + 1 }, (_, i) => (
              <span key={i}>
                {Intl.NumberFormat("en", { notation: "compact" }).format(
                  scale - (i * scale) / ticks,
                )}
              </span>
            ))}
          </div>
          <div
            className={week ? "columns days" : "columns hours"}
            role="group"
            aria-label="Activity by UTC interval"
            onMouseLeave={(e) => {
              inspect(
                e.currentTarget.contains(document.activeElement) ? focus : null,
              );
            }}
          >
            {series.map((b, i) => (
              <button
                key={b.at}
                type="button"
                aria-label={
                  time(b.at) +
                  ", " +
                  number(b.events) +
                  " events, " +
                  number(b.fixtures) +
                  " fixtures, " +
                  number(b.alerts) +
                  " alerts"
                }
                onFocus={() => {
                  inspect(i);
                  setFocus(i);
                }}
                onBlur={() => inspect(null)}
                onMouseEnter={() => inspect(i)}
                onClick={() => inspect(i)}
                tabIndex={i === focus ? 0 : -1}
                onKeyDown={(e) => {
                  const move: Record<string, number> = {
                    ArrowLeft: i - 1,
                    ArrowRight: i + 1,
                    Home: 0,
                    End: series.length - 1,
                  };
                  if (e.key in move) {
                    e.preventDefault();
                    (
                      e.currentTarget.parentElement?.children[move[e.key]] as
                        | HTMLElement
                        | undefined
                    )?.focus();
                  }
                }}
              >
                {b[mode] > 0 && (
                  <span
                    key={mode}
                    className="bar"
                    style={{
                      height: (100 * b[mode]) / scale + "%",
                      animationDelay: i * 12 + "ms",
                    }}
                  />
                )}
                {(week || i % 4 === 0 || i === series.length - 1) && (
                  <span className="axis-label" aria-hidden="true">
                    {week
                      ? new Date(b.at).toLocaleDateString("en", {
                          weekday: "short",
                          timeZone: "UTC",
                        })
                      : clock(b.at)}
                  </span>
                )}
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}

function Scoring({ data }: { data: OverviewData }) {
  const { complete, pending, failed } = data.scoring;
  const total = complete + pending + failed;
  const parts = [
    { label: "Complete", count: complete, color: "#63dbc2", offset: 0 },
    {
      label: "In progress",
      count: pending,
      color: "#eab765",
      offset: complete,
    },
    {
      label: "Failed",
      count: failed,
      color: "#fb8491",
      offset: complete + pending,
    },
  ];
  return (
    <section className="surface scoring">
      <div className="panel-title">
        <h2>Scoring jobs</h2>
        <Link className="action" to="/scoring">
          View jobs <ArrowRight size={14} />
        </Link>
      </div>
      <div className="distribution">
        <div className="score-ring">
          <svg viewBox="0 0 100 100" aria-hidden="true">
            <circle
              cx="50"
              cy="50"
              r="44"
              fill="none"
              stroke="#2a2b30"
              strokeWidth="8"
            />
            {parts
              .filter((p) => p.count > 0)
              .map((p) => (
                <circle
                  key={p.label}
                  cx="50"
                  cy="50"
                  r="44"
                  pathLength="100"
                  fill="none"
                  stroke={p.color}
                  strokeWidth="8"
                  strokeDasharray={(100 * p.count) / total + " 100"}
                  strokeDashoffset={(-100 * p.offset) / total}
                />
              ))}
          </svg>
          <div>
            <strong>{number(total)}</strong>
            <span className="subtle">All jobs</span>
          </div>
        </div>
        <dl>
          {parts.map((p) => (
            <div key={p.label}>
              <dt>
                <span style={{ background: p.color }} />
                {p.label}
              </dt>
              <dd>{number(p.count)}</dd>
            </div>
          ))}
        </dl>
      </div>
      <Link className="model-row" to={"/models?workspace=" + data.workspace}>
        <Layers3 size={16} />
        {data.champions
          ? number(data.champions) +
            " active triage model" +
            (data.champions === 1 ? "" : "s")
          : "No active triage models"}
        <ChevronRight size={15} className="ml-auto" />
      </Link>
    </section>
  );
}

function ServiceTotal({ ws }: { ws: number }) {
  const { data, error } = useQuery({
    queryKey: ["service-alerts", ws],
    queryFn: ({ signal }) => get(ws, "findings/", findings, signal),
    retry: false,
    refetchInterval: 60000,
  });
  return (
    <Link className="action" to={"/network?view=findings&workspace=" + ws}>
      Service alerts ·{" "}
      {error ? "Unavailable" : data ? data.count + " all time" : "Loading"}
    </Link>
  );
}
function Snapshot({ data }: { data: OverviewData }) {
  const total = (key: "events" | "fixtures" | "alerts") =>
    data.series.reduce((n, b) => n + b[key], 0);
  const { agents, incidents } = data;
  const stale = agents.enrolled - agents.recent - agents.never;
  return (
    <>
      <div className="metrics">
        <Metric
          label="Events received"
          value={total("events")}
          icon={Activity}
          to="/events"
          hint={
            total("fixtures")
              ? number(total("fixtures")) + " from fixtures"
              : "In selected period"
          }
        />
        <Metric
          label="Active agents"
          value={agents.recent}
          icon={Monitor}
          to="/agents"
          hint={
            agents.enrolled
              ? number(agents.enrolled) +
                " enrolled · " +
                stale +
                " stale · " +
                agents.never +
                " unseen"
              : "No agents enrolled"
          }
        />
        <Metric
          label="Alerts"
          value={total("alerts")}
          icon={Bell}
          to="/alerts"
          hint="In selected period"
        />
        <Metric
          label="Open incidents"
          value={incidents.total}
          icon={FolderOpen}
          to="/incidents"
          hint={number(incidents.high) + " high severity · Now"}
        />
      </div>
      <Identity workspace={data.workspace} key={data.workspace} />
      <div className="analysis-grid">
        <Timeline data={data} key={data.workspace + data.period} />
        <Scoring data={data} />
      </div>
      <section className="surface recent">
        <div className="panel-title">
          <h2>Recent alerts</h2>
          <ServiceTotal ws={data.workspace} />
          <Link className="action" to="/alerts">
            View all alerts <ArrowRight size={14} />
          </Link>
        </div>
        {data.recent.length === 0 ? (
          <p className="empty">No alerts in this period</p>
        ) : (
          <ul>
            {data.recent.map((a) => (
              <li key={a.id}>
                <Link to={"/alerts/" + a.id} className="alert-row">
                  <span className={"severity " + a.severity}>{a.severity}</span>
                  <span className="font-medium">{detectors[a.detector]}</span>
                  <span className="text-zinc-400">
                    {a.agent}
                    {a.source === "fixture" && " · Fixture"}
                  </span>
                  <time dateTime={a.created}>
                    {new Date(a.created).toLocaleString(undefined, {
                      month: "short",
                      day: "numeric",
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </time>
                  <ChevronRight size={16} />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
      <p className="subtle">
        Activity uses UTC {data.period === "day" ? "hours" : "days"}, including
        the current partial interval. Activity follows each machine’s configured
        heartbeat interval. Incident counts include investigations. Registry and queue
        totals are current.
      </p>
    </>
  );
}

function Report() {
  const memberships = useAppSelector((s) => s.auth.user?.memberships) ?? [];
  const [params, setParams] = useSearchParams();
  const workspace =
    memberships.find(
      (m) => m.workspace_id === Number(params.get("workspace")),
    ) ?? memberships[0];
  const period: Period = params.get("period") === "week" ? "week" : "day";
  function change(key: string, value: string) {
    setParams(
      (prev) => {
        prev.set(key, value);
        return prev;
      },
      { replace: true },
    );
  }
  const { data, isFetching, error, refetch } = useQuery({
    queryKey: ["overview", workspace?.workspace_id, period],
    enabled: !!workspace,
    queryFn: ({ signal }) =>
      workspaceReports.overview(
        workspace.workspace_id,
        period,
        AbortSignal.any([signal, AbortSignal.timeout(15000)]),
      ),
    retry: false,
    refetchInterval: 60000,
    refetchIntervalInBackground: false,
  });
  if (!workspace)
    return (
      <section className="space-y-6">
        <h1>Overview</h1>
        <p className="surface p-6">
          No workspace access yet. Ask your operator to grant access, then
          reload.
        </p>
      </section>
    );
  return (
    <div className="overview">
      <div className="report-header">
        <div>
          <h1>Overview</h1>
          <div className="subtle mt-1 flex flex-wrap gap-x-2">
            {data && !error && (
              <>
                <span>Updated {clock(data.as_of)} UTC</span>
                {data.includes_fixtures && (
                  <span className="text-amber-300">
                    · Includes fixture data
                  </span>
                )}
              </>
            )}
          </div>
        </div>
        <div className="filters">
          <select
            value={workspace.workspace_id}
            aria-label="Workspace"
            onChange={(e) => change("workspace", e.target.value)}
          >
            {memberships.map((m) => (
              <option key={m.workspace_id} value={m.workspace_id}>
                {m.name}
              </option>
            ))}
          </select>
          <label>
            <CalendarDays size={15} aria-hidden="true" />
            <select
              value={period}
              aria-label="Time range"
              onChange={(e) => change("period", e.target.value)}
            >
              <option value="day">24 hours</option>
              <option value="week">7 days</option>
            </select>
          </label>
          <button
            className="icon-button"
            disabled={isFetching}
            aria-label="Refresh overview"
            title="Refresh overview"
            onClick={() => void refetch()}
          >
            <RefreshCw size={16} className={isFetching ? "animate-spin" : ""} />
          </button>
        </div>
      </div>
      {error ? (
        <p className="surface p-5" role="alert">
          Overview unavailable. {message(error)}{" "}
          <button className="action" onClick={() => void refetch()}>
            Retry
          </button>
        </p>
      ) : data ? (
        <Snapshot data={data} />
      ) : (
        <p className="surface empty" role="status">
          Loading workspace activity…
        </p>
      )}
    </div>
  );
}

export default function Overview() {
  const [client] = useState(
    () => new QueryClient({ defaultOptions: { queries: { gcTime: 0 } } }),
  );
  return (
    <QueryClientProvider client={client}>
      <Report />
    </QueryClientProvider>
  );
}
