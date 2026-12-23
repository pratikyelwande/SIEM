import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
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
    <div className="space-y-5 text-sm">
      <h1 className="text-2xl font-semibold">Host &amp; Network</h1>
      {error ? (
        <p role="alert">{error}</p>
      ) : host === undefined ? (
        <p role="status">Loading host…</p>
      ) : !host ? (
        <p>
          No SIEM host is visible. A local operator must bind the enrolled agent
          UUID and grant workspace access.
        </p>
      ) : (
        <>
          <div className="flex flex-wrap gap-3 items-center">
            <h2 className="text-lg font-semibold break-all">{host.name}</h2>
            <span className="text-zinc-400">
              {host.active ? "Enrolled" : "Credential revoked"} · Last contact{" "}
              {host.last_seen
                ? new Date(host.last_seen).toLocaleString()
                : "unknown"}
            </span>
            <Link
              className="text-teal-300 underline"
              to={"/agents/" + host.id + "/health"}
            >
              Host health
            </Link>
            <Link className="text-teal-300 underline" to="/agents">
              All machines
            </Link>
          </div>
          <Identity agent={host.id} key={host.id} />
        </>
      )}
    </div>
  );
}
