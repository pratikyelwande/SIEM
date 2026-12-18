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
