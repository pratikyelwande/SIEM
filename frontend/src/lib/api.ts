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
