import { test } from "node:test";
import assert from "node:assert/strict";
import { workspaceReports } from "../src/lib/api.ts";

const signal = new AbortController().signal;
test("overview validates scope, interval, completeness and heartbeat totals", async (t) => {
  const now = new Date().toISOString();
  const body = {
    workspace: 7,
    period: "week",
    as_of: now,
    includes_fixtures: false,
    series: Array.from({ length: 7 }, (_, i) => ({
      at: new Date(Date.now() - (6 - i) * 86400000).toISOString(),
      events: 0,
      alerts: 0,
      fixtures: 0,
    })),
    agents: { enrolled: 1, recent: 1, never: 0 },
    incidents: { total: 0, high: 0, fixtures: 0 },
    scoring: { complete: 0, pending: 0, failed: 0, fixtures: 0 },
    champions: 0,
    recent: [],
  };
  t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.equal(url, "/api/v1/workspaces/7/overview/?period=week");
    assert.equal(options.signal, signal);
    return Response.json(body);
  });
  const load = () => workspaceReports.overview(7, "week", signal);
  assert.deepEqual(await load(), body);
  body.workspace = 8;
  await assert.rejects(load);
  body.workspace = 7;
  body.period = "day";
  await assert.rejects(load);
  body.period = "week";
  body.agents.never = 1;
  await assert.rejects(load);
  body.agents.never = 0;
  body.series.pop();
  await assert.rejects(load);
});
test("audit history rejects unscoped results, invalid pages and denied access", async (t) => {
  const mock = t.mock.method(globalThis, "fetch", async () =>
    Response.json({ workspace: 4, count: 0, results: [] }),
  );
  await assert.rejects(workspaceReports.audit(0, 1, signal));
  await assert.rejects(workspaceReports.audit(3, 0, signal));
  assert.equal(mock.mock.callCount(), 0);
  await assert.rejects(workspaceReports.audit(3, 1, signal));
  mock.mock.mockImplementation(async () =>
    Response.json({ detail: "Access denied" }, { status: 404 }),
  );
  await assert.rejects(
    workspaceReports.audit(3, 1, signal),
    (e) => e.status === 404,
  );
});
