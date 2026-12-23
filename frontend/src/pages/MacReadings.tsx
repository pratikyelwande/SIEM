import type { z } from "zod";
import type { maintenance } from "@/lib/api";
import { date } from "@/lib/visibility";
import { planState } from "@/lib/macPlan";

export default function MacReadings({
  window: row,
}: {
  window: z.infer<typeof maintenance>;
}) {
  const r = row.readings;
  if (!r || row.kind !== "mac" || !row.requested) return null;
  return (
    <div className="space-y-2">
      <h3>{planState(row.start, row.end, r, Date.now())}</h3>
      <dl className="plan-readings">
        {[
          ["Before", r.previous, r.previous_at],
          ["Requested", row.requested, null],
          ["Latest in window", r.latest, r.latest_at],
        ].map(([label, value, at]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd className="host-private">{value ?? "Unknown"}</dd>
            {at && <small>{date(at)}</small>}
          </div>
        ))}
      </dl>
      {r.matched_at && (
        <p>
          Matched {date(r.matched_at)}. The current address may have changed
          again.
        </p>
      )}
    </div>
  );
}
