import { test } from "node:test";
import assert from "node:assert/strict";
import { api, ApiError } from "../src/lib/api.ts";

const user = {
  id: 1,
  name: "Analyst",
  email: "a@example.org",
  memberships: [],
};

test("login, refresh and logout use one cookie session and fresh CSRF", async (t) => {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, init) => {
    const action = url.split("/").at(-2);
    calls.push(action);
    assert.equal(init.credentials, "same-origin");
    if (action === "csrf") return Response.json({ csrfToken: "nonce" });
    if (init.method === "POST")
      assert.equal(init.headers.get("X-CSRFToken"), "nonce");
    if (action === "logout") return new Response(null, { status: 204 });
    if (action === "signup")
      return Response.json({ detail: "created" }, { status: 201 });
    return Response.json({ user });
  });
  await api.signup(user.name, user.email, "fixture");
  assert.deepEqual(await api.login(user.email, "fixture"), user);
  assert.deepEqual(await api.me(), user);
  await api.logout();
  assert.deepEqual(calls, [
    "csrf",
    "signup",
    "csrf",
    "login",
    "me",
    "csrf",
    "logout",
  ]);
});

test("expired sessions and old token envelopes fail closed", async (t) => {
  const mock = t.mock.method(globalThis, "fetch", async () =>
    Response.json({}, { status: 401 }),
  );
  await assert.rejects(
    api.me(),
    (e) => e instanceof ApiError && e.status === 401,
  );
  mock.mock.mockImplementation(async () => Response.json({ token: "old" }));
  await assert.rejects(api.me());
});

test("event search encodes untrusted input and surfaces downtime", async (t) => {
  const { searchEvents } = await import("../src/lib/api.ts");
  const signal = new AbortController().signal;
  const params = new URLSearchParams({ q: "user & status" });
  const mock = t.mock.method(globalThis, "fetch", async (url) => {
    assert.equal(url, "/api/v1/events/?q=user+%26+status");
    return Response.json({
      count: 0,
      results: [],
      queue: { pending: 1, failed: 0 },
    });
  });
  assert.equal((await searchEvents(params, signal)).queue.pending, 1);
  mock.mock.mockImplementation(async () =>
    Response.json({ detail: "Search unavailable" }, { status: 503 }),
  );
  await assert.rejects(searchEvents(params, signal), (e) => e.status === 503);
});

test("incident review uses scoped paths, CSRF and the supplied request ID", async (t) => {
  const { reviewApi } = await import("../src/lib/api.ts");
  const signal = new AbortController().signal;
  const id = crypto.randomUUID();
  const body = {
    action: "feedback",
    decision: "confirmed",
    request_id: crypto.randomUUID(),
  };
  const empty = { count: 0, results: [] };
  const mock = t.mock.method(globalThis, "fetch", async (url, init) => {
    if (url === "/api/v1/auth/csrf/")
      return Response.json({ csrfToken: "nonce" });
    if (url === "/api/v1/incidents/?page=2" || url === "/api/v1/alerts/?page=1")
      return Response.json(empty);
    if (url === "/api/v1/scoring-jobs/?page=1&state=failed")
      return Response.json({
        ...empty,
        counts: { pending: 1, running: 0, failed: 0, complete: 4 },
      });
    assert.equal(url, `/api/v1/incidents/${id}/actions/`);
    assert.equal(init.headers.get("X-CSRFToken"), "nonce");
    assert.deepEqual(JSON.parse(init.body), body);
    return Response.json({
      id: 1,
      at: "2025-01-01T00:00:00Z",
      actor: { id: 1, name: "Test" },
      action: "feedback",
      decision: "confirmed",
      note: "",
      alert_id: null,
    });
  });
  assert.deepEqual(await reviewApi.incidents(2, signal), empty);
  assert.deepEqual(await reviewApi.alerts(1, signal), empty);
  assert.equal((await reviewApi.jobs(1, "failed", signal)).counts.pending, 1);
  assert.equal((await reviewApi.act(id, body)).decision, "confirmed");
  mock.mock.mockImplementation(async () =>
    Response.json({ detail: "Hidden" }, { status: 404 }),
  );
  await assert.rejects(reviewApi.alert(id, signal), (e) => e.status === 404);
  mock.mock.mockImplementation(async () => Response.json({ timeline: empty }));
  await assert.rejects(reviewApi.incident(id, 1, signal));
  await assert.rejects(reviewApi.incident("../agents", 1, signal));
});

test("analyst binds a scoped window, verifies citations and preserves abstention", async (t) => {
  const { analystApi } = await import("../src/lib/api.ts");
  const id = crypto.randomUUID(),
    alert = crypto.randomUUID(),
    signal = new AbortController().signal;
  const data = {
    question: "Why did the SSH rule fire?",
    request_id: crypto.randomUUID(),
    alert_id: alert,
  };
  const result = {
    ...data,
    incident_id: id,
    id: crypto.randomUUID(),
    created: new Date().toISOString(),
    event_ids: [1, 2, 3].map(() => crypto.randomUUID()),
    detector: "auth_failures",
    source: "fixture",
    version: "rule-v1",
    score: 3,
    threshold: 3,
    status: "abstained",
    reason: "no_knowledge",
    model: "",
    document: null,
    finding: null,
    retrieval: "v1",
    encoder: "v1",
  };
  const url = `/api/v1/incidents/${id}/investigations/`;
  const mock = t.mock.method(globalThis, "fetch", async (path, init) => {
    if (path === "/api/v1/auth/csrf/")
      return Response.json({ csrfToken: "csrf" });
    if (path === url + "?page=1")
      return Response.json({ count: 1, results: [result] });
    assert.equal(path, url);
    assert.deepEqual(JSON.parse(init.body), data);
    assert.equal(init.headers.get("X-CSRFToken"), "csrf");
    return Response.json(result);
  });
  assert.equal((await analystApi.ask(id, data, signal)).status, "abstained");
  assert.equal((await analystApi.history(id, 1, signal)).count, 1);
  mock.mock.mockImplementation(async (path) =>
    path.endsWith("/csrf/")
      ? Response.json({ csrfToken: "csrf" })
      : Response.json({ ...result, status: "grounded" }),
  );
  await assert.rejects(analystApi.ask(id, data, signal));
  await assert.rejects(analystApi.ask("../auth", data, signal));
});
