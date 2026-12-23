import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Activity, Monitor } from "lucide-react";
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
        <div>
          <h1>Host &amp; Network</h1>
          {host && (
            <p className="flex flex-wrap gap-2 items-center mt-2 text-sm">
              <strong>{host.name}</strong>
              <span className="text-zinc-400">
                {host.active ? "Enrolled" : "Credential revoked"}
              </span>
              <span className="text-zinc-400">
                · Last contact{" "}
                {host.last_seen
                  ? new Date(host.last_seen).toLocaleString()
                  : "unknown"}
              </span>
            </p>
          )}
        </div>
        {host && (
          <div className="flex flex-wrap gap-2">
            <Link
              className="ui-btn-accent"
              to={"/agents/" + host.id + "/health"}
            >
              <Activity size={14} aria-hidden /> Host health
            </Link>
            <Link
              className="inline-flex items-center text-teal-300 gap-1 px-2"
              to="/agents"
            >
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
        <Identity agent={host.id} key={host.id} />
      )}
    </div>
  );
}
