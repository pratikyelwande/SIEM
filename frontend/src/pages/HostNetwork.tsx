import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Activity, Monitor, Server } from "lucide-react";
import { api, message, type Agent } from "@/lib/api";
import Identity from "./Identity";

export default function HostNetwork() {
  const [host, setHost] = useState<Agent | null>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    api
      .host()
      .then((a) => {
        if (active) setHost(a);
      })
      .catch((e) => {
        if (active) setError(message(e));
      });
    return () => {
      active = false;
    };
  }, []);
  return (
    <div className="space-y-6 text-sm">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className="ui-pill ui-pill-mint">
              <Server size={12} aria-hidden /> SIEM Server Host
            </span>
          </div>
          <h1>Host &amp; Network</h1>
          <p className="text-slate-400">
            Live read-only identity, separate link-local/LAN/public fields, and
            local operator change planning.
          </p>
        </div>
        {host && (
          <div className="flex flex-wrap gap-2">
            <Link
              className="ui-btn-accent"
              to={"/agents/" + host.id + "/health"}
            >
              <Activity size={14} aria-hidden /> Host health
            </Link>
            <Link className="ui-btn-accent" to="/agents">
              <Monitor size={14} aria-hidden /> All machines
            </Link>
          </div>
        )}
      </header>
      {error ? (
        <p role="alert">{error}</p>
      ) : host === undefined ? (
        <p role="status" className="ui-card p-6 text-slate-400">
          Loading host…
        </p>
      ) : !host ? (
        <p className="ui-card p-6 text-slate-300">
          No SIEM host is visible. A local operator must bind the enrolled agent
          UUID and grant workspace access.
        </p>
      ) : (
        <>
          <div className="ui-card px-4 py-3 flex flex-wrap gap-3 items-center">
            {host.active && <span className="status-dot" aria-hidden />}
            <h2 className="text-base font-semibold break-all text-slate-50">
              {host.name}
            </h2>
            <span className={"ui-pill " + (host.active ? "ui-pill-mint" : "ui-pill-rose")}>
              {host.active ? "Enrolled" : "Credential revoked"}
            </span>
            <span className="text-slate-400 text-xs ml-auto">
              Last contact{" "}
              {host.last_seen
                ? new Date(host.last_seen).toLocaleString()
                : "unknown"}
            </span>
          </div>
          <Identity agent={host.id} key={host.id} />
        </>
      )}
    </div>
  );
}
