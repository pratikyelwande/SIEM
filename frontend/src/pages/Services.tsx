import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { message, request } from "@/lib/api";
import {
  assets,
  reports,
  detail,
  id,
  get,
  root,
  upload,
  approve,
} from "@/lib/visibility";
import { date } from "@/lib/visibility";
import { type Scope, Pages, Result } from "./NetworkParts";

const url = (ws: number, asset: string, report = "") =>
  "/network?view=services&workspace=" +
  ws +
  "&asset=" +
  asset +
  (report ? "&report=" + report : "");
export function Report({
  ws,
  pk,
  asset,
  preset,
}: {
  ws: number;
  pk: string;
  asset: string;
  preset?: URLSearchParams;
}) {
  const [params, set] = useSearchParams();
  const [page, go] = useState(1);
  const q = new URLSearchParams({ page: String(page) });
  const filters = preset ?? params;
  for (const key of ["protocol", "change", "before", "state"])
    if (filters.get(key)) q.set(key, filters.get(key)!);
  const { data, error } = useQuery({
    queryKey: ["detail", ws, asset, pk, q.toString()],
    queryFn: ({ signal }) =>
      get(
        ws,
        "reports/" + id.parse(pk) + "/?" + q,
        detail.refine(
          (d) =>
            d.report.id === pk &&
            d.report.asset === asset &&
            d.asset.id === asset,
        ),
        signal,
      ),
  });
  function filter(k: string, v: string) {
    const p = new URLSearchParams(params);
    if (v) p.set(k, v);
    else p.delete(k);
    set(p);
    go(1);
  }
  if (!data) return <Result error={error} />;
  const { report: r, before: b } = data;
  return (
    <section className="panel">
      <h2>
        {data.asset.fixture ? "Fixture · " : ""}
        {r.source} · {data.asset.target}
      </h2>
      <small>
        Reported {date(r.reported)} · Imported {date(r.imported)}{" "}
        {data.operator && " · User " + data.operator}
      </small>
      <div className="row">
        {b ? (
          <Link to={url(ws, asset, b.id)}>Before · {date(b.reported)}</Link>
        ) : (
          "First report"
        )}
        <Link to={url(ws, asset, r.id)}>After · {date(r.reported)}</Link>
      </div>
      <small>
        Scope · One approved asset · Coverage {r.coverage} · {r.count} reported
        ports. Missing ports are unobserved.
      </small>
      <div className="row">
        {preset && <span>Whole report</span>}
        {Object.entries(r.states).map(([k, n]) => (
          <strong key={k}>
            {n} {k}
          </strong>
        ))}
      </div>
      <small>
        Reported OS guess ·{" "}
        {data.os_guess
          ? data.os_guess + " (" + data.os_confidence + "% confidence)"
          : "Unknown or restricted"}
        . A reported version alone cannot establish a vulnerability.
      </small>
      {preset ? (
        <h3>Matching observations · {data.count}</h3>
      ) : (
        <div className="row">
          {[
            ["protocol", "tcp", "udp", "sctp"],
            [
              "state",
              "open",
              "closed",
              "filtered",
              "unfiltered",
              "open|filtered",
              "closed|filtered",
            ],
            [
              "change",
              "newly open",
              "confirmed closure",
              "not observed",
              "service changed",
              "first observed",
              "unchanged",
              "inconclusive",
            ],
          ].map(([key, ...opts]) => (
            <select
              key={key}
              aria-label={"Filter " + key}
              value={params.get(key) ?? ""}
              onChange={(e) => filter(key, e.target.value)}
            >
              <option value="">Any {key}</option>
              {opts.map((o) => (
                <option key={o}>{o}</option>
              ))}
            </select>
          ))}
        </div>
      )}
      {!data.count && <p>No matching observations.</p>}
      {data.results.map((row, i) => (
        <div key={i} className="row line">
          <b>
            {row.protocol.toUpperCase()} · {row.port ?? "masked"}
          </b>
          <span>
            {row.before
              ? [
                  row.before.state,
                  row.before.service,
                  row.before.product,
                  row.before.version,
                ]
                  .filter(Boolean)
                  .join(" ")
              : "No earlier reading"}{" "}
            →{" "}
            {row.after
              ? [
                  row.after.state,
                  row.after.service,
                  row.after.product,
                  row.after.version,
                  row.after.cpes?.length
                    ? "(" + row.after.cpes.join(", ") + ")"
                    : "",
                ]
                  .filter(Boolean)
                  .join(" ")
              : "Not observed"}
          </span>
          <strong>{row.change}</strong>
        </div>
      ))}
      <Pages n={page} total={data.count} go={go} />
    </section>
  );
}

function History({ ws, asset }: { ws: number; asset: string }) {
  const [page, go] = useState(1);
  const [params] = useSearchParams();
  const { data, error } = useQuery({
    queryKey: ["reports", ws, asset, page],
    queryFn: ({ signal }) =>
      get(
        ws,
        "assets/" + id.parse(asset) + "/reports/?page=" + page,
        reports,
        signal,
      ),
  });
  if (!data) return <Result error={error} />;
  const pk = params.get("report") || data.results[0]?.id;
  return (
    <>
      <section className="panel">
        <h2>Asset history</h2>
        {!data.count && "No reports imported."}
        {data.results.map((r) => (
          <div key={r.id} className="row">
            <Link to={url(ws, asset, r.id)}>
              {date(r.reported)} · {r.count} ports
            </Link>
            {pk &&
              r.id !== pk &&
              (!data.results.find((v) => v.id === pk) ||
                r.reported <
                  data.results.find((v) => v.id === pk)!.reported) && (
                <Link to={url(ws, asset, pk) + "&before=" + r.id}>
                  Compare with selected report
                </Link>
              )}
          </div>
        ))}
        <Pages n={page} total={data.count} go={go} />
      </section>
      {pk && <Report key={pk} ws={ws} pk={pk} asset={asset} />}
    </>
  );
}

export default function Services({
  ws,
  admin,
  approving,
}: Scope & { approving: boolean }) {
  const [params, set] = useSearchParams();
  const [page, go] = useState(1),
    [notice, say] = useState(""),
    [busy, wait] = useState(false),
    [nonce, bump] = useState(0);
  const { data, error, refetch } = useQuery({
    queryKey: ["assets", ws, page],
    queryFn: ({ signal }) => get(ws, "assets/?page=" + page, assets, signal),
  });
  const active = data?.results.filter((a) => !a.retired) ?? [];
  const selected = params.get("asset") || active[0]?.id || data?.results[0]?.id;
  const approved = active.find((a) => a.id === selected);
  async function act(fn: () => Promise<string>) {
    wait(true);
    say("");
    try {
      say(await fn());
      await refetch();
      bump((v) => v + 1);
    } catch (e) {
      say(message(e));
    } finally {
      wait(false);
    }
  }
  return (
    <div className="space-y-4">
      {approving ? (
        <form
          className="panel"
          onSubmit={(e) => {
            e.preventDefault();
            const form = e.currentTarget,
              f = new FormData(form);
            void act(async () => {
              await approve(ws, {
                target: f.get("target"),
                agent_id: f.get("agent") || undefined,
                role: f.get("role"),
                exposure: f.get("exposure"),
                reachability: f.get("reachability"),
                authorized: true,
                fixture: f.has("fixture"),
              });
              form.reset();
              go(1);
              return "Target approved";
            });
          }}
        >
          <h2>Approve an owned lab asset</h2>
          <div className="row">
            <input
              name="target"
              required
              aria-label="Exact IP"
              placeholder="Exact IP address"
            />
            <input
              name="agent"
              aria-label="Linked agent"
              placeholder="Optional enrolled agent UUID"
            />
          </div>
          <div className="row">
            {Object.entries({
              role: ["workstation", "database", "web", "gateway", "other"],
              exposure: ["expected", "unexpected"],
              reachability: ["local", "internal", "external"],
            }).map(([key, options]) => (
              <label key={key}>
                {key === "exposure" ? "New exposure" : key}{" "}
                <select
                  name={key}
                  aria-label={key === "exposure" ? "New exposure" : key}
                >
                  <option value="unknown">Unknown</option>
                  {options.map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </label>
            ))}
          </div>
          <label>
            <input name="fixture" type="checkbox" /> Synthetic fixture
          </label>
          <label>
            <input type="checkbox" required /> I own this lab target and
            authorize inventory import.
          </label>
          <button className="act justify-self-start" disabled={busy}>
            Approve target
          </button>
        </form>
      ) : (
        admin && (
          <form
            className="panel"
            onSubmit={(e) => {
              e.preventDefault();
              const form = e.currentTarget,
                file = new FormData(form).get("xml") as File;
              if (!file.size || file.size > 262144) {
                say("Select XML up to 256 KiB.");
                return;
              }
              void act(async () => {
                if (!approved) return "Select an active approval.";
                const d = await upload(ws, file, approved.id);
                form.reset();
                const first = d.reports[0];
                set({
                  view: "services",
                  workspace: String(ws),
                  asset: first.asset,
                  report: first.id,
                });
                return d.reports.every((r) => r.duplicate)
                  ? "Already imported"
                  : "Report imported";
              });
            }}
          >
            <h2>Assessment · Import offline Nmap XML</h2>
            <label>
              Approved asset{" "}
              <select
                required
                aria-label="Approved asset"
                value={approved?.id ?? ""}
                onChange={(e) =>
                  set({
                    view: "services",
                    workspace: String(ws),
                    asset: e.target.value,
                  })
                }
              >
                <option value="" disabled>
                  Select an active approval
                </option>
                {active.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.fixture ? "Fixture · " : ""}
                    {a.target} · {a.role}
                  </option>
                ))}
              </select>
            </label>
            {!approved && (
              <small>
                Choose an active asset on this page or open Asset approvals
                first.
              </small>
            )}
            <small>
              Owned, pre-approved targets only · 256 KiB · DTD-free · No scans
              run here.
            </small>
            <div className="row">
              <input
                required
                type="file"
                name="xml"
                aria-label="Nmap XML"
                accept=".xml,application/xml"
              />
              <button className="act" disabled={busy || !approved}>
                Import report
              </button>
            </div>
          </form>
        )
      )}
      <p role="status">{notice}</p>
      <section className="panel">
        <h2>Lab assets</h2>
        {!data ? (
          <Result error={error} />
        ) : (
          <>
            {!data.count && "No approved assets yet."}
            {data.results.map((a) => (
              <div key={a.id} className="row">
                <Link to={url(ws, a.id)}>
                  {a.fixture ? "Fixture · " : ""}
                  {a.target} · {a.id.slice(0, 8)}
                </Link>
                <small>
                  {a.retired ? "Retired" : "Approved"} ·{" "}
                  {date(a.retired || a.approved)}
                </small>
                {approving && !a.retired && (
                  <button
                    disabled={busy}
                    className="act"
                    onClick={() =>
                      void act(async () => {
                        await request(
                          root(ws) + "assets/" + a.id + "/retire/",
                          {},
                        );
                        return "Approval retired. History preserved.";
                      })
                    }
                  >
                    Retire approval
                  </button>
                )}
              </div>
            ))}
            <Pages n={page} total={data.count} go={go} />
          </>
        )}
      </section>
      {!approving && selected && (
        <History key={selected + nonce} ws={ws} asset={selected} />
      )}
    </div>
  );
}
