import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import * as Tabs from "@radix-ui/react-tabs";
import {
  FileText,
  History,
  Layers,
  Monitor,
  Network,
  Search,
  Server,
  Table2,
  X,
} from "lucide-react";
import type { z } from "zod";
import { networkApi } from "@/lib/api";
import { assets, date, get, type detail } from "@/lib/visibility";
import { useReportHistory, useServiceReport } from "./useServiceReports";
import { Pages, Result } from "./NetworkParts";
import Topology from "./Topology";

const profiles = {
  "Open ports": "state=open",
  "Newly open ports": "change=newly+open",
  "Confirmed closures": "change=confirmed+closure",
  "Service changes": "change=service+changed",
  "Filtered ports": "state=filtered",
  "Unobserved ports": "change=not+observed",
  "All observations": "",
};
const views = [
  ["ports", "Ports / Hosts", Table2],
  ["output", "Report output", FileText],
  ["topology", "Topology", Network],
  ["host", "Host details", Monitor],
  ["history", "Reports", History],
] as const;

type Evidence = z.infer<typeof detail>;
type Row = Evidence["results"][number];
const version = (v: Row["after"]) =>
  [v?.product, v?.version].filter(Boolean).join(" ");
const service = (row: Row) => row.after?.service || "Unreported";
const describe = (v: Row["after"]) =>
  v
    ? [v.state, v.service, version(v)].filter(Boolean).join(" ")
    : "No observation";

function PortTable({ rows }: { rows: Row[] }) {
  return (
    <table className="port-grid" aria-label="Port observations">
      <thead>
        <tr>
          {["Port", "Protocol", "State", "Service", "Version", "Change"].map(
            (name) => (
              <th key={name} scope="col">
                {name}
              </th>
            ),
          )}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.protocol + "/" + row.port}>
            <th scope="row">{row.port ?? "Masked"}</th>
            <td data-label="Protocol">{row.protocol.toUpperCase()}</td>
            <td data-label="State">
              <span className="port-state" data-state={row.after?.state}>
                {row.after?.state ?? "Unobserved"}
              </span>
            </td>
            <td data-label="Service">{service(row)}</td>
            <td data-label="Version">{version(row.after) || "—"}</td>
            <td data-label="Change">{row.change}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function HostDetails({ data }: { data: Evidence }) {
  const { asset, report, before } = data;
  const fields = {
    "IP address": asset.target,
    "Asset role": asset.role,
    "Expected exposure": asset.exposure,
    Reachability: asset.reachability,
    "Reported OS guess": data.os_guess
      ? data.os_guess +
        (data.os_confidence == null
          ? ""
          : " (" + data.os_confidence + "% confidence)")
      : "Unknown",
    Source: report.source,
    Coverage: report.coverage,
    Reported: date(report.reported),
    Imported: date(report.imported),
    "Compared with": before ? date(before.reported) : "No earlier report",
  };
  return (
    <dl className="report-fields">
      {Object.entries(fields).map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
      {asset.agent_id && (
        <div>
          <dt>Linked agent</dt>
          <dd>
            <Link to={"/agents/" + asset.agent_id + "/health"}>
              View host health
            </Link>
          </dd>
        </div>
      )}
    </dl>
  );
}

function ReportHistory({
  ws,
  asset,
  pk,
  choose,
}: {
  ws: number;
  asset: string;
  pk: string;
  choose: (key: string) => void;
}) {
  const [page, go] = useState(1);
  const { data, error } = useReportHistory(ws, asset, page);
  if (!data) return <Result error={error} />;
  return (
    <div className="report-history">
      <p>Imported reports by observation time</p>
      {data.results.map((report) => (
        <button
          key={report.id}
          type="button"
          aria-pressed={pk === report.id}
          onClick={() => choose(report.id)}
        >
          <History size={15} aria-hidden />
          {date(report.reported)}
          <span>
            {report.count} ports · {report.coverage}
          </span>
          {pk === report.id && <b>Selected</b>}
        </button>
      ))}
      <Pages n={page} total={data.count} go={go} />
    </div>
  );
}

export default function PortReview({ ws }: { ws: number }) {
  const [browse, expand] = useState(false);
  const [hostPage, hostsTo] = useState(1);
  const [keyword, search] = useState("");
  const [input, edit] = useState<string | null>(null);
  const [profile, setProfile] = useState(profiles["Open ports"]);
  const [selected, select] = useState("");
  const [page, go] = useState(1);
  const [view, show] = useState("ports");
  const [name, focusService] = useState("");
  const hosts = useQuery({
    queryKey: ["assets", ws, hostPage],
    queryFn: ({ signal }) =>
      get(ws, "assets/?page=" + hostPage, assets, signal),
  });
  const active = hosts.data?.results.filter((a) => !a.retired) ?? [];
  const visible = active.filter((a) =>
    a.target.toLowerCase().includes(keyword.trim().toLowerCase()),
  );
  const lookup = useMutation({
    mutationFn: (target: string) => networkApi.portReport(ws, target),
    gcTime: 0,
  });
  // Initially show the first approved asset. An edited address must match a fresh lookup.
  const initial = input === null ? active[0] : undefined;
  const address = input ?? initial?.target ?? "";
  const asset = lookup.data?.asset ?? initial?.id ?? "";
  const history = useReportHistory(ws, asset, 1);
  const latest = history.data?.results[0]?.id ?? lookup.data?.report ?? "";
  const pk = selected || latest;
  const { data, error } = useServiceReport(
    ws,
    asset,
    pk,
    page,
    new URLSearchParams(profile),
  );
  const rows = data?.results ?? [];
  const services = Array.from(new Set(rows.map(service))).sort();
  const filtered = name ? rows.filter((r) => service(r) === name) : rows;

  function changePage(next: number) {
    focusService("");
    go(next);
  }
  function chooseReport(key: string) {
    select(key);
    show("ports");
    changePage(1);
  }
  function changeTarget(value: string, review = false) {
    edit(value);
    expand(false);
    chooseReport("");
    lookup.reset();
    if (review) lookup.mutate(value);
  }
  const status = lookup.error || history.error || error;
  return (
    <section className="report-console" aria-label="Port review">
      <form
        className="review-toolbar"
        onSubmit={(e) => {
          e.preventDefault();
          if (!lookup.isPending && address.trim()) changeTarget(address, true);
        }}
      >
        <label>
          Target IP
          <input
            value={address}
            placeholder="Approved IPv4 or IPv6"
            maxLength={45}
            autoComplete="off"
            spellCheck={false}
            required
            onChange={(e) => changeTarget(e.target.value)}
          />
        </label>
        <label>
          Profile
          <select
            aria-label="Profile"
            value={profile}
            onChange={(e) => {
              setProfile(e.target.value);
              changePage(1);
              show("ports");
            }}
          >
            {Object.entries(profiles).map(([label, value]) => (
              <option key={label} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <button
          type="submit"
          className="act act-primary"
          disabled={!address.trim() || lookup.isPending}
        >
          <Search size={15} aria-hidden />
          Review ports
        </button>
        <button
          type="button"
          className="act"
          onClick={() => changeTarget("")}
          disabled={!address}
        >
          <X size={14} aria-hidden />
          Clear
        </button>
      </form>
      <div className="review-source">
        <FileText size={14} aria-hidden />
        <span>Imported Nmap XML only · No traffic sent</span>
        {data && (
          <span>
            {selected && selected !== latest
              ? "Historical report"
              : "Latest report"}{" "}
            · {date(data.report.reported)}
          </span>
        )}
      </div>
      <div className="report-split">
        <button
          className="report-browse"
          type="button"
          aria-expanded={browse}
          aria-controls="report-sidebar"
          onClick={() => expand(!browse)}
        >
          <Layers size={15} aria-hidden /> {browse ? "Hide" : "Browse"} hosts
          and services
        </button>
        <Tabs.Root
          id="report-sidebar"
          className="report-sidebar"
          defaultValue="hosts"
        >
          <Tabs.List aria-label="Browse observations">
            <Tabs.Trigger value="hosts">
              <Monitor size={14} />
              Hosts
            </Tabs.Trigger>
            <Tabs.Trigger value="services">
              <Layers size={14} />
              Services
            </Tabs.Trigger>
          </Tabs.List>
          <Tabs.Content value="hosts">
            <input
              type="search"
              aria-label="Filter hosts on this page"
              placeholder="Filter hosts"
              value={keyword}
              onChange={(e) => search(e.target.value)}
            />
            {!hosts.data ? (
              <Result error={hosts.error} />
            ) : (
              <>
                {visible.map((a) => (
                  <button
                    key={a.id}
                    type="button"
                    className="report-item"
                    aria-pressed={asset === a.id}
                    onClick={() => changeTarget(a.target, true)}
                  >
                    <Server size={15} aria-hidden />
                    <span>
                      {a.target}
                      <small>
                        {a.fixture && "Fixture · "}
                        {a.role}
                      </small>
                    </span>
                  </button>
                ))}
                {!visible.length && (
                  <p>
                    {keyword
                      ? "No matches on this page."
                      : "No active approvals on this page."}
                  </p>
                )}
                <Pages
                  n={hostPage}
                  total={hosts.data.count}
                  go={(n) => {
                    hostsTo(n);
                    search("");
                    edit(null);
                    lookup.reset();
                    chooseReport("");
                  }}
                />
              </>
            )}
          </Tabs.Content>
          <Tabs.Content value="services">
            <p>Services on this page</p>
            {["", ...services].map((value) => (
              <button
                key={value}
                className="report-item"
                type="button"
                aria-pressed={value === name}
                onClick={() => {
                  focusService(value);
                  expand(false);
                  show("ports");
                }}
              >
                {value || "All services"}
                <small>
                  {value
                    ? rows.filter((r) => service(r) === value).length
                    : rows.length}
                </small>
              </button>
            ))}
          </Tabs.Content>
        </Tabs.Root>
        <Tabs.Root className="report-main" value={view} onValueChange={show}>
          <Tabs.List aria-label="Assessment results">
            {views.map(([value, label, Icon]) => (
              <Tabs.Trigger key={value} value={value}>
                <Icon size={14} aria-hidden />
                {label}
              </Tabs.Trigger>
            ))}
          </Tabs.List>
          {view === "topology" ? (
            <Tabs.Content value="topology" className="report-map">
              <p>Workspace topology · Recent observations across all hosts</p>
              <Topology ws={ws} />
            </Tabs.Content>
          ) : status ? (
            <div className="review-message">
              <Result error={status} />
            </div>
          ) : lookup.isPending ||
            (hosts.isPending && input === null) ||
            (asset && !history.data) ||
            (pk && !data) ? (
            <p className="review-message" role="status">
              Loading report…
            </p>
          ) : !data ? (
            <p className="review-message" role="status">
              {asset
                ? "No reports for this approval. Use Import Nmap XML to add one."
                : hosts.data?.count === 0
                  ? "Open Asset approvals to add an owned host, then import its XML report."
                  : "Select a host or enter an approved IP and choose Review ports."}
            </p>
          ) : (
            <>
              <div className="report-meta">
                <strong>{data.asset.target}</strong>
                {data.asset.fixture && (
                  <span className="ui-pill ui-pill-amber">Fixture</span>
                )}
                <span>{data.report.coverage} coverage</span>
                <span className="state-counts" aria-label="Whole report">
                  {Object.entries(data.report.states).map(([state, n]) => (
                    <span className="port-state" key={state} data-state={state}>
                      {n} {state}
                    </span>
                  ))}
                </span>
              </div>
              <Tabs.Content value="ports">
                {filtered.length ? (
                  <PortTable rows={filtered} />
                ) : (
                  <p className="review-message">
                    No matching observations in this report.
                  </p>
                )}
              </Tabs.Content>
              <Tabs.Content value="output" className="report-output">
                <p>Normalized observations on this page · Earlier → Selected</p>
                <pre>
                  {filtered
                    .map(
                      (r) =>
                        r.protocol.toUpperCase() +
                        "/" +
                        (r.port ?? "masked") +
                        "   " +
                        describe(r.before) +
                        " → " +
                        describe(r.after) +
                        "  [" +
                        r.change +
                        "]",
                    )
                    .join("\n") || "No matching observations."}
                </pre>
              </Tabs.Content>
              <Tabs.Content value="host">
                <HostDetails data={data} />
              </Tabs.Content>
              <Tabs.Content value="history">
                <ReportHistory
                  ws={ws}
                  asset={asset}
                  pk={pk}
                  choose={chooseReport}
                />
              </Tabs.Content>
              {(view === "ports" || view === "output") && (
                <footer>
                  <span role="status">
                    Matching observations · {data.count}
                  </span>
                  {name && (
                    <button className="act" onClick={() => focusService("")}>
                      {name} · {filtered.length}{" "}
                      <X size={12} aria-label="Clear service filter" />
                    </button>
                  )}
                  <Pages n={page} total={data.count} go={changePage} />
                  <Link
                    to={
                      "/network?view=services&workspace=" +
                      ws +
                      "&asset=" +
                      asset +
                      "&report=" +
                      pk
                    }
                  >
                    Compare reports
                  </Link>
                </footer>
              )}
            </>
          )}
        </Tabs.Root>
      </div>
    </section>
  );
}
