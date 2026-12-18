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

async function request(path: string, data?: object, signal?: AbortSignal) {
  const headers = new Headers({ Accept: "application/json" });
  if (data) {
    const csrf = await request("auth/csrf/");
    headers.set("X-CSRFToken", z.string().min(1).parse(csrf.csrfToken));
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch("/api/v1/" + path, {
    headers,
    credentials: "same-origin",
    method: data ? "POST" : "GET",
    body: JSON.stringify(data),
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
  async register(workspace_id: number, name: string, id?: string) {
    return issued.parse(
      await request("agents/register/", { workspace_id, name, id }),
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
      source: z.enum(["fixture", "linux.auth"]),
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
  source: z.enum(["fixture", "linux.auth"]),
  detector: z.enum(["auth_failures", "transformer"]),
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
    event_ids: z.array(uuid).min(3).max(8),
  })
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
  | { action: "claim" | "resolve" | "release" | "reopen" }
  | {
      action: "feedback";
      decision: "confirmed" | "false_positive" | "uncertain";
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
      r.event_ids.length === (r.detector === "transformer" ? 8 : 3) &&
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
