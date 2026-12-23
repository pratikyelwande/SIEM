import { test } from "node:test";
import assert from "node:assert/strict";
import { networkApi } from "../src/lib/api.ts";

const id = "86423497-8d29-4ce8-b208-149909ccad01";
const signal = new AbortController().signal;
test("port review uses a CSRF-protected lookup and accepts only one address", async (t) => {
  const mock = t.mock.method(globalThis, "fetch", async (url, init) => {
    if (url.endsWith("/csrf/")) return Response.json({ csrfToken: "nonce" });
    assert.equal(url, "/api/v1/network/workspaces/7/assets/lookup/");
    assert.equal(init.headers.get("X-CSRFToken"), "nonce");
    assert.equal(init.method, "POST");
    assert.deepEqual(JSON.parse(init.body), { target: "2001:db8::5" });
    return Response.json({ asset: id, report: null, fixture: true });
  });
  for (const value of [
    "",
    "192.0.2.0/24",
    "example.invalid",
    "192.0.2.5 192.0.2.8",
  ])
    await assert.rejects(networkApi.portReport(7, value), /one IPv4/);
  await assert.rejects(networkApi.portReport(0, "192.0.2.5"));
  assert.equal(mock.mock.callCount(), 0);
  const result = await networkApi.portReport(7, " 2001:db8::5 ");
  assert.equal(result.report, null);
  assert.equal(result.asset, id);
  mock.mock.mockImplementation(async (url) =>
    Response.json(
      url.endsWith("/csrf/")
        ? { csrfToken: "nonce" }
        : { asset: id, report: "../", fixture: true },
    ),
  );
  await assert.rejects(networkApi.portReport(7, "192.0.2.5"));
});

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

test("randomMac and randomPrivateIp generate valid unicast LAN planning values", async () => {
  const { randomMac, randomPrivateIp } = await import(
    "../src/lib/randomizer.ts"
  );
  for (let i = 0; i < 20; i++) {
    const mac = randomMac();
    assert.match(mac, /^[0-9a-f]{2}(:[0-9a-f]{2}){5}$/);
    const firstByte = parseInt(mac.slice(0, 2), 16);
    assert.equal(firstByte & 0x01, 0, "must be unicast");
    assert.equal(firstByte & 0x02, 0x02, "must be locally administered");
    assert.notEqual(mac, "00:00:00:00:00:00");
    const ip = randomPrivateIp();
    assert.match(
      ip,
      /^(10\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[01])\.\d{1,3}|192\.168\.\d{1,3})\.([2-9]|[1-9]\d|1\d\d|2[0-4]\d|25[0-4])\/24$/,
    );
  }
  const zeroMac = randomMac((b) => b.fill(0));
  assert.equal(zeroMac, "02:00:00:00:00:01");
});

test("a MAC plan distinguishes missing, unmatched and verified observations", async () => {
  const { planState, macError } = await import("../src/lib/macPlan.ts");
  const start = "2026-01-01T01:00:00Z", end = "2026-01-01T02:00:00Z";
  const within = Date.parse(start) + 500;
  const state = { latest: null, latest_at: null, matched_at: null };
  assert.match(planState(start, end, state, within), /Waiting/);
  assert.match(planState(start, end, state, Date.parse(end)), /no reading/);
  state.latest = "02:00:00:aa:11:22";
  state.latest_at = start;
  assert.match(planState(start, end, state, Date.parse(end)), /no matching/);
  state.matched_at = start;
  assert.match(planState(start, end, state, Date.parse(end)), /observed/);
  assert.match(macError("02-00-00-AA-11-22", state.latest), /already/);
  assert.equal(macError("02-00-00-AA-11-23", state.latest), "");
  for (const input of ["ff:ff:ff:ff:ff:ff", "01:00:00:00:00:01", "00:00:00:00:00:00", "bogus"])
    assert.ok(macError(input));
});
