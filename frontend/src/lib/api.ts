import { z } from "zod";

const membership = z.object({
  workspace_id: z.number(),
  name: z.string(),
  role: z.enum(["admin", "analyst"]),
});
const session = z.object({
  user: z.object({
    id: z.number(),
    name: z.string(),
    email: z.string(),
    memberships: z.array(membership),
  }),
});
export type User = z.infer<typeof session>["user"];

const agent = z.object({
  id: z.string().uuid(),
  name: z.string(),
  workspace_id: z.number(),
  active: z.boolean(),
  kind: z.enum(["unknown", "local", "physical", "virtual", "aws", "cloud"]),
  endpoint: z.string().nullable(),
  last_seen: z.string().nullable(),
  registered_at: z.string(),
});
export type Agent = z.infer<typeof agent>;
const issued = z.object({ agent, token: z.string().min(32) });

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function request(
  path: string,
  data?: object,
  signal?: AbortSignal,
) {
  const headers = new Headers({ Accept: "application/json" });
  if (data) {
    const csrf = await request("auth/csrf/");
    headers.set("X-CSRFToken", z.string().min(1).parse(csrf.csrfToken));
    headers.set(
      "Content-Type",
      data instanceof Blob ? "application/xml" : "application/json",
    );
  }
  const response = await fetch("/api/v1/" + path, {
    headers,
    credentials: "same-origin",
    method: data ? "POST" : "GET",
    body: data instanceof Blob ? data : JSON.stringify(data),
    signal: signal ?? AbortSignal.timeout(15000),
    cache: "no-store",
  });
  if (response.status === 204) return;
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    if (
      response.status === 401 &&
      path !== "auth/login/" &&
      typeof window !== "undefined"
    ) {
      window.dispatchEvent(new Event("session-expired"));
    }
    const reason = body?.detail ?? Object.values(body ?? {}).flat()[0];
    throw new ApiError(
      response.status,
      typeof reason === "string"
        ? reason
        : "Request failed (" + response.status + ")",
    );
  }
  return body;
}

export const message = (e: unknown) =>
  e instanceof ApiError
    ? e.message
    : "Cannot reach or verify the API. Try again.";

export const api = {
  async host() {
    return z
      .object({ agent: agent.nullable() })
      .parse(await request("agents/host/")).agent;
  },
  async me() {
    return session.parse(await request("auth/me/")).user;
  },
  async login(email: string, password: string) {
    return session.parse(await request("auth/login/", { email, password }))
      .user;
  },
  async signup(name: string, email: string, password: string) {
    z.object({ detail: z.string() }).parse(
      await request("auth/signup/", { name, email, password }),
    );
  },
  async logout() {
    await request("auth/logout/", {});
  },
  async agents(page: number) {
    return z
      .object({ count: z.number(), results: z.array(agent) })
      .parse(await request("agents/?page=" + page));
  },
  async register(
    workspace_id: number,
    name: string,
    id?: string,
    kind = "local",
    endpoint = "",
  ) {
    return issued.parse(
      await request("agents/register/", {
        workspace_id,
        name,
        id,
        kind,
        endpoint,
      }),
    );
  },
  async rotate(id: string) {
    return issued.parse(await request("agents/" + id + "/rotate/", {}));
  },
  async revoke(id: string) {
    return z
      .object({ agent })
      .parse(await request("agents/" + id + "/revoke/", {}));
  },
};

const eventPage = z.object({
  count: z.number(),
  queue: z.object({ pending: z.number(), failed: z.number() }),
  results: z.array(
    z.object({
      event_id: z.string().uuid(),
      agent_id: z.string().uuid(),
      workspace_id: z.number(),
      event_type: z.string(),
      schema_version: z.string(),
      parser_version: z.string(),
      message: z.string(),
      source: z.enum([
        "fixture",
        "linux.auth",
        "linux.network",
        "linux.health",
        "inventory",
        "linux.app",
        "linux.system",
      ]),
      severity: z.enum(["info", "warning", "error", "critical"]),
      observed_at_utc: z.string(),
      ingested_at_utc: z.string(),
      attributes: z.record(z.string()),
    }),
  ),
});
export type EventPage = z.infer<typeof eventPage>;
export async function searchEvents(
  params: URLSearchParams,
  signal: AbortSignal,
) {
  return eventPage.parse(
    await request("events/?" + params.toString(), undefined, signal),
  );
}

const uuid = z.string().uuid();
const person = z.object({ id: z.number(), name: z.string() }).nullable();
const origin = z.object({
  agent_id: uuid,
  agent_name: z.string(),
  workspace_id: z.number(),
  source: z.enum([
    "fixture",
    "linux.auth",
    "linux.network",
    "linux.health",
    "inventory",
    "linux.app",
  ]),
  detector: z.enum([
    "auth_failures",
    "transformer",
    "identity_change",
    "cpu_sustained",
    "memory_sustained",
    "cpu_spike",
    "memory_spike",
    "service_open",
    "application_signal",
  ]),
});
const job = origin
  .extend({
    id: uuid,
    observed: z.string(),
    created: z.string(),
    state: z.enum(["pending", "running", "complete", "failed"]),
    attempts: z.number(),
    error: z.string(),
    version: z.string(),
    feature_version: z.string(),
    score_type: z.string(),
    score: z.number().finite().nullable(),
    threshold: z.number().finite().nullable(),
    unknown_tokens: z.number().nullable(),
    scored_at: z.string().nullable(),
    rationale: z.string(),
    event_ids: z.array(uuid).min(1).max(8),
  })
  .refine(
    (j) =>
      j.event_ids.length ===
      (j.detector === "transformer"
        ? 8
        : j.detector === "identity_change"
          ? 2
          : j.detector === "auth_failures"
            ? 3
            : 1),
  )
  .refine((j) =>
    j.state === "complete"
      ? j.score !== null && j.threshold !== null && !!j.scored_at
      : j.score === null && j.threshold === null,
  );
const alert = z.object({
  id: uuid,
  incident_id: uuid,
  created: z.string(),
  severity: z.enum(["medium", "high"]),
  job: job.refine((j) => j.state === "complete"),
});
const activity = z.object({
  id: z.number(),
  at: z.string(),
  actor: person,
  action: z.string(),
  decision: z.string(),
  note: z.string(),
  alert_id: uuid.nullable(),
});
const incident = origin.extend({
  id: uuid,
  severity: z.enum(["medium", "high"]),
  bucket: z.string(),
  status: z.enum(["open", "investigating", "resolved"]),
  owner: person,
  created: z.string(),
  updated: z.string(),
  alert_count: z.number(),
});
const pageOf = <T extends z.ZodTypeAny>(item: T) =>
  z.object({ count: z.number().int().nonnegative(), results: z.array(item) });
const incidentDetail = incident.extend({ timeline: pageOf(activity) });
const alertDetail = alert
  .extend({ evidence: eventPage.shape.results })
  .refine(
    (row) =>
      row.evidence.length === row.job.event_ids.length &&
      row.evidence.every(
        (e, i) =>
          e.event_id === row.job.event_ids[i] &&
          e.agent_id === row.job.agent_id &&
          e.workspace_id === row.job.workspace_id,
      ),
  );
export type IncidentDetail = z.infer<typeof incidentDetail>;
export type ScoreJob = z.infer<typeof job>;
export type ReviewAction = { request_id: string } & (
  | { action: "raise" | "lower" | "dismiss" | "note"; note: string }
  | { action: "claim" | "resolve" | "release" | "reopen" }
  | {
      action: "feedback";
      decision: "confirmed" | "false_positive" | "uncertain" | "expected";
      note: string;
    }
);
export const reviewApi = {
  async jobs(page: number, state: string, signal: AbortSignal) {
    const filter = state ? "&state=" + encodeURIComponent(state) : "";
    return pageOf(job)
      .extend({
        counts: z.object({
          pending: z.number(),
          running: z.number(),
          failed: z.number(),
          complete: z.number(),
        }),
      })
      .parse(
        await request("scoring-jobs/?page=" + page + filter, undefined, signal),
      );
  },
  async incidents(page: number, signal: AbortSignal) {
    return pageOf(incident).parse(
      await request("incidents/?page=" + page, undefined, signal),
    );
  },
  async incident(id: string, page: number, signal: AbortSignal) {
    return incidentDetail.parse(
      await request(
        "incidents/" + uuid.parse(id) + "/?page=" + page,
        undefined,
        signal,
      ),
    );
  },
  async alerts(page: number, signal: AbortSignal) {
    return pageOf(alert).parse(
      await request("alerts/?page=" + page, undefined, signal),
    );
  },
  async alert(id: string, signal: AbortSignal) {
    return alertDetail.parse(
      await request("alerts/" + uuid.parse(id) + "/", undefined, signal),
    );
  },
  async act(id: string, data: ReviewAction) {
    return activity.parse(
      await request("incidents/" + uuid.parse(id) + "/actions/", data),
    );
  },
};

const investigation = z
  .object({
    id: uuid,
    incident_id: uuid,
    alert_id: uuid,
    created: z.string(),
    question: z.string(),
    event_ids: z.array(uuid),
    source: origin.shape.source,
    detector: origin.shape.detector,
    score: z.number().finite(),
    threshold: z.number().finite(),
    version: z.string(),
    status: z.enum(["grounded", "abstained", "evidence_only"]),
    reason: z.string(),
    model: z.string(),
    retrieval: z.string(),
    encoder: z.string(),
    document: z
      .object({
        digest: z.string().regex(/^[a-f0-9]{64}$/),
        source: z.string(),
        section: z.number(),
        title: z.string(),
        version: z.string(),
        date: z.string(),
        text: z.string(),
        hypotheses: z.array(z.string()),
        checks: z.array(z.string()),
        url: z.string().url().startsWith("https://").optional(),
      })
      .nullable(),
    finding: z
      .object({
        summary: z.string(),
        hypothesis: z.string(),
        next_step: z.string(),
        uncertainty: z.string(),
        evidence: z.literal("E1"),
        reference: z.literal("K1"),
      })
      .nullable(),
  })
  .refine(
    (r) =>
      new Set(r.event_ids).size === r.event_ids.length &&
      r.event_ids.length ===
        (r.detector === "transformer"
          ? 8
          : r.detector === "identity_change"
            ? 2
            : 3) &&
      (r.status === "grounded"
        ? r.finding !== null &&
          r.document !== null &&
          r.document.hypotheses.includes(r.finding.hypothesis) &&
          r.document.checks.includes(r.finding.next_step) &&
          !!r.model &&
          !r.reason
        : r.finding === null && !r.model && !!r.reason),
  );
export type Investigation = z.infer<typeof investigation>;
export type Question = {
  question: string;
  request_id: string;
  alert_id?: string;
};
function analystPath(id: string) {
  return "incidents/" + uuid.parse(id) + "/investigations/";
}
export const analystApi = {
  async ask(id: string, data: Question, signal: AbortSignal) {
    return investigation
      .refine(
        (r) =>
          r.incident_id === id &&
          (!data.alert_id || r.alert_id === data.alert_id),
      )
      .parse(await request(analystPath(id), data, signal));
  },
  async history(id: string, page: number, signal: AbortSignal) {
    return pageOf(investigation.refine((r) => r.incident_id === id)).parse(
      await request(analystPath(id) + "?page=" + page, undefined, signal),
    );
  },
};

const when = z.string().datetime({ offset: true });
const egress = z.object({
  status: z.enum(["observed", "disabled", "error", "unknown"]),
  checked: when.nullable(),
  address: z.string().nullable(),
});
export function egressState(
  item: z.infer<typeof egress> | undefined,
  now = Date.now(),
) {
  if (!item) return "Unknown";
  if (item.status === "disabled") return "Disabled";
  if (item.status === "error") return "Failed";
  if (!item.checked || !item.address || Date.parse(item.checked) > now)
    return "Unknown";
  return now - Date.parse(item.checked) >= 300000 ? "Stale" : "Current";
}
const snapshot = z.object({
  vpn: z
    .object({
      state: z.enum(["connected", "disconnected", "unknown"]),
      addresses: z.array(z.string()).max(16),
    })
    .nullish(),
  ipv6_mode: z.enum(["static", "dhcp", "disabled", "unknown"]),
  id: uuid,
  observed: when,
  state: z.string(),
  ipv4_mode: z.enum(["static", "dhcp", "disabled", "unknown"]),
  mac: z.string().nullable(),
  permanent_mac: z.string().nullable(),
  addresses: z.array(
    z.object({
      family: z.enum(["IPv4", "IPv6"]),
      value: z.string(),
      scope: z.string(),
      private: z.boolean(),
    }),
  ),
  gateways: z.array(z.string()),
  public: z.object({ ipv4: egress, ipv6: egress }),
  first: z.record(egress),
  last: z.record(egress),
});
const vpnTransition = z.object({
  before_observed: when,
  before_state: z.enum(["connected", "disconnected", "unknown"]),
  before_addresses: z.array(z.string()).max(16),
  before_public: z.object({ ipv4: egress, ipv6: egress }),
  after_observed: when,
  after_state: z.enum(["connected", "disconnected", "unknown"]),
  after_addresses: z.array(z.string()).max(16),
  after_public: z.object({ ipv4: egress, ipv6: egress }),
});
const networkInterface = z.object({
  id: uuid,
  agent_id: uuid,
  agent_name: z.string(),
  workspace_id: z.number(),
  name: z.string(),
  source: z.enum(["fixture", "linux.network"]),
  can_manage: z.boolean(),
  first_mac: z.string().nullable(),
  vpn_transition: vpnTransition.nullish(),
  original: snapshot,
  baseline: snapshot,
  current: snapshot,
});
const counter = z.number().int().nonnegative();
export const maintenance = z.object({
  readings: z
    .object({
      previous: z.string().nullable(),
      previous_at: when.nullable(),
      latest: z.string().nullable(),
      latest_at: when.nullable(),
      matched_at: when.nullable(),
    })
    .nullish(),
  requested: z.string().nullish(),
  id: uuid,
  interface: uuid,
  kind: z.enum(["ip", "mac"]),
  start: when,
  end: when,
  owner: counter.nullable(),
  reason: z.string().nullable(),
});
export const observation = z.object({
  event_id: uuid,
  delivery: z.enum(["pending", "indexed", "failed"]),
  snapshot,
  change: z
    .object({
      previous: snapshot,
      fields: z.array(z.string()),
      windows: z.array(maintenance),
      status: z.enum(["unexplained", "incomplete"]),
      cause: z.string(),
      actor: z.number().nullable(),
      job: uuid.nullable(),
      restoration: z.string().nullable(),
    })
    .nullable(),
  selection: z
    .object({ at: when, actor: z.number().nullable(), previous: uuid })
    .nullable(),
  capture: z
    .object({
      id: uuid,
      started: when,
      ended: when,
      status: z.enum(["complete", "incomplete"]),
      dropped: counter,
    })
    .nullable(),
  route: z
    .object({
      id: uuid,
      at: when,
      destination: z.string(),
      status: z.enum(["reached", "incomplete", "unavailable"]),
      hops: z
        .array(
          z.object({
            ttl: counter,
            address: z.string().nullable(),
            rtt_ms: z.number().nullable(),
          }),
        )
        .max(8),
    })
    .nullable(),
});
const trend = z.object({
  at: when,
  protocol: z.enum(["tcp", "udp", "icmp", "icmpv6", "other"]),
  bytes: counter,
});
const flow = trend.extend({
  direction: z.enum(["in", "out"]),
  src: z.string(),
  dst: z.string(),
  src_port: counter.nullable(),
  dst_port: counter.nullable(),
  length: counter,
  packets: counter,
  duration_ms: counter,
});
export type Interface = z.infer<typeof networkInterface>;
export type Observation = z.infer<typeof observation>;
export type Snapshot = z.infer<typeof snapshot>;

export const networkApi = {
  async portReport(workspace: number, address: string) {
    const ws = z.number().int().positive().parse(workspace);
    const target = address.trim();
    if (!z.string().max(45).ip().safeParse(target).success)
      throw new ApiError(400, "Enter one IPv4 or IPv6 address.");
    return z
      .object({ asset: uuid, report: uuid.nullable(), fixture: z.boolean() })
      .parse(
        await request("network/workspaces/" + ws + "/assets/lookup/", {
          target,
        }),
      );
  },
  async inventory(
    page: number,
    agent: string,
    selected: string,
    signal: AbortSignal,
    workspace?: number,
  ) {
    const params = new URLSearchParams({ page: String(page) });
    if (agent) params.set("agent_id", uuid.parse(agent));
    if (workspace) params.set("workspace_id", String(workspace));
    if (selected) params.set("interface_id", uuid.parse(selected));
    return pageOf(
      networkInterface.refine(
        (i) =>
          (!workspace || i.workspace_id === workspace) &&
          (!agent || i.agent_id === agent) &&
          (!selected || i.id === selected),
      ),
    ).parse(await request("network/interfaces/?" + params, undefined, signal));
  },
  async history(id: string, page: number, event: string, signal: AbortSignal) {
    const params = new URLSearchParams({ page: String(page) });
    if (event) params.set("event_id", uuid.parse(event));
    return pageOf(observation).parse(
      await request(
        "network/interfaces/" + uuid.parse(id) + "/history/?" + params,
        undefined,
        signal,
      ),
    );
  },
  async flows(id: string, page: number, protocol: string, signal: AbortSignal) {
    const params = new URLSearchParams({ page: String(page) });
    if (protocol) params.set("protocol", protocol);
    return pageOf(flow)
      .extend({ trend: z.array(trend).max(64) })
      .parse(
        await request(
          "network/captures/" + uuid.parse(id) + "/flows/?" + params,
          undefined,
          signal,
        ),
      );
  },
  async baseline(id: string, current: string, requestId: string) {
    const result = await request(
      "network/interfaces/" + uuid.parse(id) + "/baseline/",
      { snapshot_id: uuid.parse(current), request_id: uuid.parse(requestId) },
    );
    return z.object({ snapshot_id: z.literal(current) }).parse(result);
  },
};

const feedName = z.enum(["cve", "osv", "kev", "nvd"]);
const rating = z.enum(["critical", "high", "medium", "low", "none", "unknown"]);
const assessment = z.enum([
  "affected",
  "fixed",
  "not_affected",
  "under_investigation",
]);
const cveId = z.string().regex(/^CVE-[0-9]{4}-[0-9]{4,19}$/);
const reference = z
  .object({
    source: feedName,
    url: z.string().url(),
    updated: when,
    summary: z.string(),
    action: z.string(),
  })
  .refine((r) => {
    const url = new URL(r.url);
    return (
      url.protocol === "https:" &&
      url.host ===
        {
          nvd: "nvd.nist.gov",
          cve: "www.cve.org",
          osv: "osv.dev",
          kev: "www.cisa.gov",
        }[r.source] &&
      !url.username &&
      !url.password
    );
  });
const bulletin = z.object({
  cve: cveId,
  score: z.number().min(0).max(10).nullable(),
  scale: z.string(),
  severity: rating,
  withdrawn: z.boolean(),
  kev: z.boolean(),
  sources: z.array(reference).min(1).max(4),
  statuses: z.object({
    affected: counter,
    fixed: counter,
    not_affected: counter,
    under_investigation: counter,
  }),
});
const vendorStatus = z.object({
  agent: z.string().nullable(),
  agent_id: uuid.nullable(),
  package: z.string(),
  installed: z.string().nullable(),
  fixed: z.string(),
  status: assessment,
  observed: when,
  reference: z.string(),
});
const catalogPage = pageOf(bulletin).extend({
  reviewed_agents: counter,
  feeds: z.array(
    z.object({
      source: feedName,
      checked: when.nullable(),
      published: when.nullable(),
      succeeded: when.nullable(),
      stale: z.boolean(),
      error: z.string(),
    }),
  ),
});
const readiness = z.object({
  schema: z.literal("triage-v1"),
  unit: z.literal("reviewed_incident"),
  counts: z.record(counter),
  eligible: counter,
  groups: counter,
  truncated: z.boolean(),
  limit: counter,
  sha256: z.string().regex(/^[a-f0-9]{64}$/),
});
function workspaceApi(workspace: number) {
  return "workspaces/" + z.number().int().positive().parse(workspace) + "/";
}
export type Bulletin = z.infer<typeof bulletin>;
export const advisoryApi = {
  async list(workspace: number, params: URLSearchParams, signal: AbortSignal) {
    return catalogPage.parse(
      await request(
        workspaceApi(workspace) + "advisories/?" + params,
        undefined,
        signal,
      ),
    );
  },
  async packages(
    workspace: number,
    cve: string,
    page: number,
    signal: AbortSignal,
  ) {
    return pageOf(vendorStatus).parse(
      await request(
        workspaceApi(workspace) +
          "advisories/" +
          cveId.parse(cve) +
          "/packages/?page=" +
          page,
        undefined,
        signal,
      ),
    );
  },
  async readiness(workspace: number, signal: AbortSignal) {
    return readiness.parse(
      await request(
        workspaceApi(workspace) + "training-readiness/",
        undefined,
        signal,
      ),
    );
  },
};

const healthSample = z.object({
  id: uuid,
  observed: when,
  received: when,
  cpu: z.number(),
  memory: z.number(),
  memory_bytes: counter,
  disk: z.number(),
  processes: counter,
  running: counter,
  connections: counter.nullable(),
  interface: z.string(),
  link: z.string(),
  gateways: z.array(z.string()),
  signal_dbm: z.number().nullable(),
  rx_bytes: counter,
  tx_bytes: counter,
  connectivity: z.enum(["disabled", "reached", "failed"]),
  latency_ms: counter.nullable(),
  router: z
    .object({
      observed: when,
      count: counter,
      devices: z.array(z.string()).nullable(),
    })
    .nullable(),
});
const healthPage = pageOf(healthSample).extend({
  agent,
  heartbeat: z.enum(["never", "recent", "stale", "revoked"]),
  daily: z
    .array(
      z.object({
        day: z.string(),
        events: counter,
        samples: counter,
        fixtures: counter,
      }),
    )
    .length(7),
});
export async function hostHealth(
  id: string,
  page: number,
  signal: AbortSignal,
) {
  return healthPage.parse(
    await request(
      "agents/" + uuid.parse(id) + "/health/?page=" + page,
      undefined,
      signal,
    ),
  );
}

const testSetting = z
  .object({
    address: z.string(),
    mac: z.string(),
    mode: z.literal("static"),
  })
  .nullable();
const testOptions = z.object({
  backend: z.enum(["simulator", "namespace"]),
  cycles: z.number().int().min(1).max(3),
  interval_seconds: z.number().int().min(5).max(30),
  request_id: uuid,
});
const labProposal = testOptions
  .extend({ acknowledge: z.literal(true) })
  .strict();
const labChange = testOptions.extend({
  agent_id: uuid,
  interface: z.literal("siemlab0"),
  profile: z.literal("isolated-static-v1"),
  original: testSetting,
  proposed: testSetting,
  status: z.enum([
    "requested",
    "approved",
    "running",
    "cancel_requested",
    "cancelled",
    "expired",
    "failed",
    "restore_required",
    "restored",
  ]),
  created: when,
  expires: when,
  approved: when.nullable(),
  finished: when.nullable(),
  cancelled: when.nullable(),
  requester: counter.nullable(),
  operator: z.string(),
  cancelled_by: counter.nullable(),
  runs: z
    .array(
      z.object({
        number: z.number().int().min(1).max(3),
        started: when,
        finished: when.nullable(),
        status: z.enum(["running", "restored", "failed", "restore_required"]),
        rollback: z.enum(["pending", "verified", "not_started", "unverified"]),
        result: z
          .object({
            before: testSetting,
            observed: testSetting,
            after: testSetting,
            error: z.enum([
              "",
              "preflight",
              "verification",
              "interrupted",
              "restore",
              "timeout",
            ]),
            elapsed_ms: counter.max(60000),
          })
          .nullable(),
      }),
    )
    .max(3),
});
export type LabChange = z.infer<typeof labChange>;
const labPath = (id: string) =>
  "network/agents/" + uuid.parse(id) + "/changes/";
export const labApi = {
  async list(id: string, page: number, signal: AbortSignal) {
    return pageOf(labChange.refine((row) => row.agent_id === id))
      .extend({
        name: z.string(),
        admin: z.boolean(),
        active: z.boolean(),
        original: testSetting,
        proposed: testSetting,
      })
      .parse(
        await request(
          labPath(id) + "?page=" + z.number().int().positive().parse(page),
          undefined,
          signal,
        ),
      );
  },
  async propose(id: string, data: z.infer<typeof labProposal>) {
    return labChange
      .refine(
        (row) => row.agent_id === id && row.request_id === data.request_id,
      )
      .parse(await request(labPath(id), labProposal.parse(data)));
  },
  async cancel(id: string, key: string) {
    return labChange
      .refine((row) => row.agent_id === id && row.request_id === key)
      .parse(
        await request("network/changes/" + uuid.parse(key) + "/cancel/", {}),
      );
  },
};

export const families = [
  "logistic",
  "mlp",
  "autoencoder",
  "lstm",
  "transformer",
] as const;
const family = z.enum(families);
export type Family = z.infer<typeof family>;
const pin = z.string().regex(/^[a-f0-9]{64}$/);
const ratio = z.number().min(0).max(1);
const real = z.number().finite().nonnegative();
const stats = z.object({
  precision: ratio,
  recall: ratio,
  f1: ratio,
  support: counter,
});
const evaluation = z.object({
  n: counter,
  macro_f1: ratio,
  majority_f1: ratio,
  rule_f1: ratio.optional(),
  rule_false_alerts: counter.optional(),
  predicted_alerts: counter.optional(),
  detection_delay_seconds: real.nullable().optional(),
  eval_cpu_ms: real.optional(),
  max_rss_kib: counter.optional(),
  recall: ratio,
  fpr: ratio,
  average_precision: ratio,
  false_alerts: counter,
  p95_ms: real,
  confirmed: stats,
  false_positive: stats,
  hosts: z.record(
    z.object({ n: counter, macro_f1: ratio, false_per_observed_day: real }),
  ),
});
const pair = z.object({ fresh: evaluation, holdout: evaluation });
const dataSource = z.enum(["synthetic", "local"]);
const release = z.object({
  version: pin,
  verdict: z.enum(["passed", "rejected"]),
  compared: z.union([pin, z.literal("")]),
  candidate: pair,
  champion: pair.nullable(),
  reasons: z.array(z.string()),
  card: z.object({
    family,
    source: dataSource,
    features: z.literal("incident-window-v1"),
    objective: z.string(),
    loss: z.array(real).min(1),
    threshold: real,
    seconds: real,
    cpu_seconds: real,
    peak_mb: real,
    fit_rows: counter,
    seed: counter,
    torch: z.string(),
    sklearn: z.string(),
  }),
});
const splitStats = z.object({
  n: counter,
  positive: counter,
  hosts: counter,
  start: counter,
  end: counter,
  digest: pin,
});
const trainRun = z.object({
  id: uuid,
  status: z.enum([
    "queued",
    "running",
    "cancelled",
    "completed",
    "failed",
    "skipped",
  ]),
  created: when,
  started: when.nullable(),
  finished: when.nullable(),
  reason: z.string(),
  attempts: counter,
  scheduled: z.boolean(),
  cancel_requested: z.boolean(),
  generation: counter,
  drift: z
    .object({
      eligible: counter,
      fresh: counter,
      excluded: z.record(counter),
      status: z.enum(["stable", "shift", "insufficient"]),
      shift: real.nullable(),
      features: z.array(real),
      threshold: real,
    })
    .nullable(),
  snapshot: pin.nullable(),
  manifest: z
    .object({
      workspace: counter,
      family,
      source: dataSource,
      rows: counter,
      features: z.string(),
      labels: z.string(),
      split: z.string(),
      license: z.string(),
      provenance: z.string(),
      splits: z.object({
        train: splitStats,
        tune: splitStats,
        fresh: splitStats,
        holdout: splitStats,
      }),
    })
    .nullable(),
  model: release.nullable(),
});
const deployment = z.object({
  action: z.enum(["approve", "rollback"]),
  at: when,
  actor: counter,
  previous: pin.nullable(),
  current: pin.nullable(),
  generation: counter,
});
const trainingPage = pageOf(trainRun).extend({
  workspace: counter,
  family,
  admin: z.boolean(),
  source: dataSource,
  enabled: z.boolean(),
  hours: counter,
  due: when.nullable(),
  active: pin.nullable(),
  latest: pin.nullable(),
  generation: counter,
  deployments: z.array(deployment),
  deployment_count: counter,
  checks: z.array(
    z.object({
      at: when,
      score: real.nullable(),
      latency_ms: real,
      probe: z.boolean(),
    }),
  ),
  config: z.object({
    version: z.string(),
    min_rows: counter,
    min_fresh: counter,
    min_f1: ratio,
    min_recall: ratio,
    max_fpr: ratio,
    max_regression: ratio,
    max_latency_ms: real,
    max_rss_mb: real,
  }),
});
export type TrainingPage = z.infer<typeof trainingPage>;
const ack = z.literal(true);
const learningAction = z.union([
  z.object({ action: z.literal("queue") }).strict(),
  z.object({ action: z.enum(["cancel", "retry"]), run: uuid }).strict(),
  z
    .object({
      action: z.enum(["approve", "rollback"]),
      version: pin,
      generation: counter,
      acknowledge: ack,
    })
    .strict(),
  z
    .object({
      action: z.literal("configure"),
      enabled: z.boolean(),
      hours: counter.max(720),
      acknowledge: ack,
    })
    .strict(),
  z
    .object({
      action: z.literal("curate"),
      incident: uuid,
      enabled: z.boolean(),
      acknowledge: ack,
    })
    .strict(),
]);
export type LearningAction = z.infer<typeof learningAction>;
const learningPath = (workspace: number, model: Family) =>
  workspaceApi(workspace) + "learning/" + family.parse(model) + "/";
export const learningApi = {
  async history(
    workspace: number,
    model: Family,
    page: number,
    history: number,
    signal: AbortSignal,
  ) {
    const paging = z.number().int().min(1).max(10000);
    const response = await request(
      learningPath(workspace, model) +
        "?page=" +
        paging.parse(page) +
        "&history_page=" +
        paging.parse(history),
      undefined,
      signal,
    );
    return trainingPage
      .refine(
        (d) =>
          d.family === model &&
          d.workspace === workspace &&
          d.results.every(
            (r) =>
              (!r.model ||
                (r.model.card.family === model &&
                  r.model.card.source === d.source)) &&
              (!r.manifest ||
                (r.manifest.family === model &&
                  r.manifest.workspace === workspace &&
                  r.manifest.source === d.source)),
          ),
      )
      .parse(response);
  },
  async action(workspace: number, model: Family, data: LearningAction) {
    const value = await request(
      learningPath(workspace, model) + "actions/",
      learningAction.parse(data),
    );
    if (data.action === "configure" || data.action === "curate")
      return z.undefined().parse(value);
    if (data.action === "approve" || data.action === "rollback")
      return deployment
        .refine(
          (d) =>
            d.action === data.action &&
            d.generation === data.generation + 1 &&
            (data.action === "approve" ? d.current : d.previous) ===
              data.version,
        )
        .parse(value);
    return z.object({ id: uuid, status: trainRun.shape.status }).parse(value);
  },
  async score(workspace: number, model: Family, incident?: string) {
    const value = await request(
      learningPath(workspace, model) + "score/",
      incident === undefined ? {} : { incident: uuid.parse(incident) },
    );
    return z
      .object({
        version: pin,
        score: real,
        threshold: real,
        probe: z.literal(incident === undefined),
        features: z.literal("incident-window-v1"),
      })
      .parse(value);
  },
};

const period = z.enum(["day", "week"]);
export type Period = z.infer<typeof period>;
const instant = z.string().datetime({ offset: true });
const bucket = z
  .object({ at: instant, events: counter, fixtures: counter, alerts: counter })
  .refine((b) => b.fixtures <= b.events);
const overview = z
  .object({
    workspace: counter,
    period,
    as_of: instant,
    includes_fixtures: z.boolean(),
    series: z.array(bucket),
    agents: z
      .object({ enrolled: counter, recent: counter, never: counter })
      .refine((a) => a.recent + a.never <= a.enrolled),
    incidents: z.object({ total: counter, high: counter, fixtures: counter }),
    scoring: z.object({
      complete: counter,
      pending: counter,
      failed: counter,
      fixtures: counter,
    }),
    champions: counter,
    recent: z
      .array(
        z.object({
          id: uuid,
          incident: uuid,
          created: instant,
          severity: z.enum(["medium", "high"]),
          detector: origin.shape.detector,
          source: origin.shape.source,
          agent: z.string(),
        }),
      )
      .max(5),
  })
  .refine((o) => o.series.length === (o.period === "week" ? 7 : 24));
export type OverviewData = z.infer<typeof overview>;
const auditPage = z.object({
  workspace: counter,
  count: counter,
  results: z
    .array(
      z.object({
        id: counter,
        at: instant,
        actor: z.string().nullable(),
        action: z.string(),
      }),
    )
    .max(25),
});
export const workspaceReports = {
  async overview(workspace: number, range: Period, signal: AbortSignal) {
    const body = await request(
      workspaceApi(workspace) + "overview/?period=" + period.parse(range),
      undefined,
      signal,
    );
    return overview
      .refine((o) => o.workspace === workspace && o.period === range)
      .parse(body);
  },
  async audit(workspace: number, page: number, signal: AbortSignal) {
    const body = await request(
      workspaceApi(workspace) +
        "audit/?page=" +
        z.number().int().min(1).max(10000).parse(page),
      undefined,
      signal,
    );
    return auditPage.refine((o) => o.workspace === workspace).parse(body);
  },
};
