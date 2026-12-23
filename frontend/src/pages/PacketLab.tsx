import { useState } from "react";

const scenarios = {
  "Service responds": [
    "0 ms · Request",
    "14 ms · Response",
    "Service replied to this request only.",
  ],
  Closed: ["0 ms · Request", "6 ms · Refusal", "Explicit closure observed."],
  Filtered: [
    "0 ms · Request",
    "1,000 ms · Timeout",
    "No response. Filtering and loss remain possible.",
  ],
  "Uncertain OS": [
    "0 ms · Request",
    "31 ms · Response",
    "Ambiguous fixture fingerprint · OS unknown.",
  ],
};
export default function PacketLab() {
  const [scenario, choose] =
    useState<keyof typeof scenarios>("Service responds");
  return (
    <section className="panel">
      <h2>Packet simulator · Synthetic fixture</h2>
      <p>Local timeline only. No traffic is sent or captured.</p>
      <div className="row">
        {(Object.keys(scenarios) as (keyof typeof scenarios)[]).map((k) => (
          <button
            type="button"
            key={k}
            className="act"
            aria-pressed={scenario === k}
            onClick={() => choose(k)}
          >
            {k}
          </button>
        ))}
      </div>
      <ol aria-live="polite">
        {scenarios[scenario].map((v, i) => (
          <li key={i} className="line">
            {v}
          </li>
        ))}
      </ol>
    </section>
  );
}
