import { test } from "node:test";
import assert from "node:assert/strict";
import { labApi } from "../src/lib/api.ts";

const agent = crypto.randomUUID(),
  key = crypto.randomUUID();
const body = {
  request_id: key,
  backend: "simulator",
  cycles: 1,
  interval_seconds: 5,
  acknowledge: true,
};
test("lab bounds, acknowledgement and fixed target are enforced before posting", async (t) => {
  const mock = t.mock.method(globalThis, "fetch", async () =>
    Response.json({}),
  );
  for (const change of [
    { cycles: 0 },
    { cycles: 4 },
    { interval_seconds: 31 },
    { interface: "wlan0" },
    { backend: "host" },
    { acknowledge: false },
  ])
    await assert.rejects(labApi.propose(agent, { ...body, ...change }));
  await assert.rejects(labApi.list("../", 1));
  await assert.rejects(labApi.cancel(agent, ".."));
  assert.equal(mock.mock.callCount(), 0);
});
test("session posts include CSRF and only return the requested agent and request", async (t) => {
  const stamp = new Date().toISOString();
  const row = {
    ...body,
    agent_id: agent,
    interface: "siemlab0",
    profile: "isolated-static-v1",
    original: null,
    proposed: null,
    created: stamp,
    expires: stamp,
    approved: null,
    finished: null,
    cancelled: null,
    requester: null,
    operator: "",
    cancelled_by: null,
    status: "requested",
    runs: [],
  };
  const path = "/api/v1/network/agents/" + agent + "/changes/";
  const mock = t.mock.method(globalThis, "fetch", async (url, options) => {
    if (url === "/api/v1/auth/csrf/")
      return Response.json({ csrfToken: "test" });
    assert.equal(options.method, "POST");
    assert.equal(options.headers.get("X-CSRFToken"), "test");
    if (url === path) {
      assert.deepEqual(JSON.parse(options.body), body);
      return Response.json(row);
    }
    assert.equal(url, "/api/v1/network/changes/" + key + "/cancel/");
    assert.deepEqual(JSON.parse(options.body), {});
    return Response.json({ ...row, status: "cancelled" });
  });
  assert.equal((await labApi.propose(agent, body)).status, "requested");
  assert.equal((await labApi.cancel(agent, key)).status, "cancelled");
  mock.mock.mockImplementation(async () =>
    Response.json({
      count: 1,
      results: [{ ...row, agent_id: crypto.randomUUID() }],
      name: "Test",
      admin: false,
      active: true,
      original: null,
      proposed: null,
    }),
  );
  await assert.rejects(labApi.list(agent, 1));
});
