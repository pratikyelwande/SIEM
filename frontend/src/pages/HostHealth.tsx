import { useEffect, useState } from "react";
import Monitor from "./Monitor";
import Identity from "./Identity";
import { Link, useParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { hostHealth, message } from "@/lib/api";

type Report = Awaited<ReturnType<typeof hostHealth>>;
const link = "text-teal-300 hover:underline";
const muted = "text-zinc-400";
const box = "rounded-lg border border-zinc-800 p-4 space-y-2 min-w-0";
const bytes = (size: number) =>
  size >= 1048576
    ? (size / 1048576).toFixed(1) + " MiB"
    : (size / 1024).toFixed(1) + " KiB";

function Samples({ rows }: { rows: Report["results"] }) {
  const [sample, setSample] = useState("");
  const index = Math.max(
    0,
    rows.findIndex((r) => r.id === sample),
  );
  const row = rows[index],
    before = rows[index + 1];
  if (!row) return <p>No health samples received for this page.</p>;
  const seconds = before
    ? (Date.parse(row.observed) - Date.parse(before.observed)) / 1000
    : 0;
  function rate(field: "rx_bytes" | "tx_bytes") {
    if (
      !before ||
      row.interface !== before.interface ||
      seconds <= 0 ||
      seconds > 600 ||
      row[field] < before[field]
    )
      return "Rate unavailable";
    return bytes((row[field] - before[field]) / seconds) + "/s";
  }
  return (
    <>
      <div className="flex items-center gap-3 flex-wrap">
        <select
          aria-label="Health sample"
          className="max-w-full border rounded bg-zinc-900 p-2"
          value={row.id}
          onChange={(e) => setSample(e.target.value)}
        >
          {rows.map((r, i) => (
            <option key={r.id} value={r.id}>
              {new Date(r.observed).toLocaleString()}
              {i === 0 ? " · Newest on page" : ""}
            </option>
          ))}
        </select>
        <span className={muted}>
          Received {new Date(row.received).toLocaleString()}
        </span>
      </div>
      <div className="grid sm:grid-cols-3 gap-3">
        {(
          [
            ["CPU", row.cpu],
            ["Memory", row.memory],
            ["Root disk", row.disk],
          ] as const
        ).map(([name, value]) => (
          <div key={name} className={box}>
            <h2>{name}</h2>
            <p className="text-2xl tabular-nums">{value}%</p>
            <div className="h-1.5 rounded bg-zinc-800">
              <div
                className="bg-teal-400 h-full rounded"
                style={{ width: value + "%" }}
              />
            </div>
          </div>
        ))}
      </div>
      <p>
        {(row.memory_bytes / 1073741824).toFixed(1)} GiB RAM · {row.processes}{" "}
        processes · {row.running} running · {row.connections ?? "Unknown"}{" "}
        visible established TCP connections
      </p>
      <div className="grid gap-3 sm:grid-cols-2">
        <section className={box}>
          <h2 className="font-medium">
            {row.interface} · {row.link}
          </h2>
          <p>
            Received {bytes(row.rx_bytes)} · {rate("rx_bytes")}
          </p>
          <p>
            Sent {bytes(row.tx_bytes)} · {rate("tx_bytes")}
          </p>
          <p className={muted}>
            Totals are interface counters. Rates use consecutive samples.
          </p>
          <p>
            Wi-Fi signal ·{" "}
            {row.signal_dbm === null ? "Unavailable" : row.signal_dbm + " dBm"}
          </p>
          <p>
            Internet check · {row.connectivity}
            {row.latency_ms != null ? " · " + row.latency_ms + " ms HTTPS" : ""}
          </p>
        </section>
        <section className={box}>
          <h2 className="font-medium">Router and gateway</h2>
          <p className="break-all">
            Default gateways · {row.gateways.join(", ") || "None observed"}
          </p>
          {row.router ? (
            <>
              <p>
                {row.router.count} devices in local export ·{" "}
                {new Date(row.router.observed).toLocaleString()}
              </p>
              <p className="break-words">
                {row.router.devices?.join(", ") ?? "Labels masked"}
              </p>
            </>
          ) : (
            <p className={muted}>
              No router export supplied. Connected devices are unknown.
            </p>
          )}
        </section>
      </div>
    </>
  );
}

export default function HostHealth() {
  const { id = "" } = useParams();
  const [page, go] = useState(1);
  const [version, refresh] = useState(0);
  const [data, setData] = useState<Report>();
  const [failure, setFailure] = useState("");
  useEffect(() => {
    let live = true;
    const controller = new AbortController();
    setData(undefined);
    setFailure("");
    async function load() {
      try {
        const row = await hostHealth(
          id,
          page,
          AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]),
        );
        if (live) {
          setData(row);
          setFailure("");
        }
      } catch (e) {
        if (live) {
          setFailure(message(e));
          setData(undefined);
        }
      }
    }
    void load();
    const timer = setInterval(load, 30000);
    return () => {
      live = false;
      clearInterval(timer);
      controller.abort();
    };
  }, [id, page, version]);
  return (
    <div className="space-y-5 text-sm">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold mr-auto">Host health</h1>
        <Link to="/agents" className={link}>
          Agents
        </Link>
        <Link to={"/events?agent_id=" + id} className={link}>
          Host events
        </Link>
        <Link className={link} to={"/agents/" + id + "/lab"}>
          Lab tests
        </Link>
        <Link to={"/network?agent_id=" + id} className={link}>
          Interfaces
        </Link>
        <Button variant="outline" onClick={() => refresh((x) => x + 1)}>
          Refresh
        </Button>
      </div>
      <Identity agent={id} key={id + version} />
      {data && <Monitor agent={data.agent.id} key={data.agent.id} />}
      {failure ? (
        <p role="alert">{failure}</p>
      ) : !data ? (
        <p role="status">Loading readings…</p>
      ) : (
        <>
          <p className="break-all">
            {data.agent.name} · {data.agent.kind} · Last contact{" "}
            {data.agent.last_seen
              ? new Date(data.agent.last_seen).toLocaleString()
              : "never"}{" "}
            · {data.heartbeat}
          </p>
          <Samples rows={data.results} />
          <div className="flex items-center gap-3 flex-wrap">
            <span>
              {data.count} samples · Page {page} · Refreshes every 30 seconds
            </span>
            <Button
              variant="outline"
              disabled={page === 1}
              onClick={() => go((n) => n - 1)}
            >
              Newer
            </Button>
            <Button
              variant="outline"
              disabled={page * 25 >= data.count || page >= 10000}
              onClick={() => go((n) => n + 1)}
            >
              Older
            </Button>
          </div>
          <section className={box}>
            <h2 className="font-medium">Daily collection · UTC</h2>
            <div className="overflow-x-auto">
              <table className="text-left w-full whitespace-nowrap [&_td]:p-2 [&_th]:p-2">
                <thead>
                  <tr>
                    <th>Received</th>
                    <th>Health samples</th>
                    <th>Events</th>
                    <th>Fixtures</th>
                  </tr>
                </thead>
                <tbody>
                  {data.daily.map((r) => (
                    <tr key={r.day}>
                      <td>{r.day}</td>
                      <td>{r.samples}</td>
                      <td>{r.events}</td>
                      <td>{r.fixtures}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Link className={link} to="/advisories">
              Check workspace training data
            </Link>
          </section>
        </>
      )}
    </div>
  );
}
