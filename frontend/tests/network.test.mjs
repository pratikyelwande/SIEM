import { test } from "node:test";
import assert from "node:assert/strict";
import { networkApi } from "../src/lib/api.ts";

const id = "86423497-8d29-4ce8-b208-149909ccad01";
const signal = new AbortController().signal;
test("network pages validate routes and distinguish empty results from unavailable detail", async (t) => {
  const mock = t.mock.method(globalThis, "fetch", async (url) => {
    assert.equal(
      url,
      "/api/v1/network/captures/" + id + "/flows/?page=2&protocol=tcp",
    );
    return Response.json({ count: 0, results: [], trend: [] });
  });
  assert.equal((await networkApi.flows(id, 2, "tcp", signal)).count, 0);
  await assert.rejects(networkApi.history("../", 1, "", signal));
  assert.equal(mock.mock.callCount(), 1);
  mock.mock.mockImplementation(async () =>
    Response.json({ count: 1, results: [{ name: "lab0" }] }),
  );
  await assert.rejects(networkApi.inventory(1, "", "", signal));
  mock.mock.mockImplementation(async () =>
    Response.json({ detail: "Capture indexing pending." }, { status: 503 }),
  );
  await assert.rejects(
    networkApi.flows(id, 1, "", signal),
    (e) => e.status === 503,
  );
});
test("baseline requires CSRF and the reviewed snapshot receipt", async (t) => {
  t.mock.method(globalThis, "fetch", async (url, init) => {
    if (url.endsWith("/csrf/")) return Response.json({ csrfToken: "nonce" });
    assert.equal(init.headers.get("X-CSRFToken"), "nonce");
    assert.equal(init.method, "POST");
    assert.equal(JSON.parse(init.body).snapshot_id, id);
    return Response.json({ snapshot_id: crypto.randomUUID() });
  });
  await assert.rejects(networkApi.baseline(id, id, crypto.randomUUID()));
});

test("last successes never stand in for a current egress address", async () => {
  const { egressState } = await import("../src/lib/api.ts");
  const item = {
    status: "observed",
    checked: "2025-01-01T00:00:00Z",
    address: "192.0.2.10",
  };
  const now = Date.parse(item.checked);
  assert.equal(egressState(item, now + 299999), "Current");
  assert.equal(egressState(item, now + 300000), "Stale");
  assert.equal(egressState(undefined), "Unknown");
  assert.equal(egressState({ ...item, status: "error" }), "Failed");
  assert.equal(egressState({ ...item, status: "disabled" }), "Disabled");
});

test("offline import keeps the XML file intact and enforces session CSRF", async (t) => {
  const { request } = await import("../src/lib/api.ts");
  const input = new File(["<nmaprun/>"], "synthetic.xml");
  t.mock.method(globalThis, "fetch", async (url, init) => {
    if (url.endsWith("/csrf/")) return Response.json({ csrfToken: "nonce" });
    assert.equal(init.headers.get("Content-Type"), "application/xml");
    assert.equal(init.headers.get("X-CSRFToken"), "nonce");
    assert.equal(init.body, input);
    return Response.json({ reports: [] });
  });
  await request("network/workspaces/1/reports/", input);
});

test("host binding never guesses an enrollment", async (t) => {
  const { api } = await import("../src/lib/api.ts");
  const f = t.mock.method(globalThis, "fetch", async () =>
    Response.json({ agent: null }),
  );
  assert.equal(await api.host(), null);
  f.mock.mockImplementation(async () =>
    Response.json({ agent: { name: "device" } }),
  );
  await assert.rejects(api.host());
});
