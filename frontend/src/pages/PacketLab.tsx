import { useState } from "react";
import { Radio, ShieldCheck, Clock, HelpCircle, XCircle } from "lucide-react";

const scenarios = {
  "Service responds": {
    icon: ShieldCheck,
    pill: "ui-pill-mint",
    barClass: "bg-teal-400",
    pct: 14,
    steps: [
      "0 ms · Request",
      "14 ms · Response",
      "Service replied to this request only.",
    ],
  },
  Closed: {
    icon: XCircle,
    pill: "ui-pill-sky",
    barClass: "bg-sky-400",
    pct: 8,
    steps: [
      "0 ms · Request",
      "6 ms · Refusal",
      "Explicit closure observed.",
    ],
  },
  Filtered: {
    icon: Clock,
    pill: "ui-pill-amber",
    barClass: "bg-amber-400",
    pct: 100,
    steps: [
      "0 ms · Request",
      "1,000 ms · Timeout",
      "No response. Filtering and loss remain possible.",
    ],
  },
  "Uncertain OS": {
    icon: HelpCircle,
    pill: "ui-pill-rose",
    barClass: "bg-rose-400",
    pct: 31,
    steps: [
      "0 ms · Request",
      "31 ms · Response",
      "Ambiguous fixture fingerprint · OS unknown.",
    ],
  },
} as const;

export default function PacketLab() {
  const [scenario, choose] =
    useState<keyof typeof scenarios>("Service responds");
  const current = scenarios[scenario];
  const Icon = current.icon;
  return (
    <section className="panel">
      <div className="row justify-between">
        <div className="space-y-1">
          <h2 className="flex items-center gap-2">
            <Radio size={17} className="text-teal-300" aria-hidden />
            Packet simulator · Synthetic fixture
          </h2>
          <small>Local timeline only. No traffic is sent or captured.</small>
        </div>
        <span className={"ui-pill " + current.pill}>
          <Icon size={13} aria-hidden /> {scenario}
        </span>
      </div>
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
      <div className="space-y-2 pt-2">
        <div className="flex justify-between text-xs text-slate-400">
          <span>Simulated elapsed window (0–1,000 ms)</span>
          <span>{current.steps[1]}</span>
        </div>
        <div className="h-2 rounded-full bg-slate-800/80 overflow-hidden">
          <div
            key={scenario}
            className={"h-full rounded-full origin-left " + current.barClass}
            style={{
              width: current.pct + "%",
              animation: "bar-fill 0.45s cubic-bezier(0.22, 1, 0.36, 1) both",
            }}
          />
        </div>
      </div>
      <ol key={scenario} aria-live="polite" className="space-y-2 pt-1">
        {current.steps.map((v, i) => (
          <li
            key={i}
            className="rounded-lg border border-slate-700/50 bg-slate-900/50 px-3 py-2 text-sm"
            style={{
              animation: "timeline-slide 0.32s cubic-bezier(0.22, 1, 0.36, 1) both",
              animationDelay: i * 65 + "ms",
            }}
          >
            {v}
          </li>
        ))}
      </ol>
    </section>
  );
}
