import { test } from "node:test";
import assert from "node:assert/strict";
import { hostHealth } from "../src/lib/api.ts";
test("health requires the correct route, a full daily series and a valid response", async (t) => {
  const id = crypto.randomUUID(),
    signal = new AbortController().signal;
  const mock = t.mock.method(globalThis, "fetch", async (url) => {
    assert.equal(url, "/api/v1/agents/" + id + "/health/?page=1");
    return Response.json({ count: 0, results: [], daily: [] });
  });
  await assert.rejects(hostHealth("../", 1, signal));
  assert.equal(mock.mock.callCount(), 0);
  await assert.rejects(hostHealth(id, 1, signal));
  mock.mock.mockImplementation(async () =>
    Response.json({ detail: "Unavailable" }, { status: 404 }),
  );
  await assert.rejects(hostHealth(id, 1, signal), (e) => e.status === 404);
});
