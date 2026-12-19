import { test } from "node:test";
import assert from "node:assert/strict";
import { advisoryApi } from "../src/lib/api.ts";

const signal = new AbortController().signal;
test("advisory status distinguishes empty catalogs and outages, checks workspace paths", async (t) => {
  const mock = t.mock.method(globalThis, "fetch", async (url) => {
    assert.equal(url, "/api/v1/workspaces/5/advisories/?q=one+%26+two");
    return Response.json({
      count: 0,
      results: [],
      feeds: [],
      reviewed_agents: 0,
    });
  });
  assert.equal(
    (await advisoryApi.list(5, new URLSearchParams({ q: "one & two" }), signal))
      .feeds.length,
    0,
  );
  await assert.rejects(advisoryApi.packages(5, "../", 1, signal));
  await assert.rejects(advisoryApi.readiness(0, signal));
  assert.equal(mock.mock.callCount(), 1);
  mock.mock.mockImplementation(async () =>
    Response.json({ detail: "Unavailable" }, { status: 503 }),
  );
  await assert.rejects(
    advisoryApi.readiness(5, signal),
    (e) => e.status === 503,
  );
});
test("only official citation hosts are accepted", async (t) => {
  const ref = {
    source: "kev",
    url: "https://www.cisa.gov/kev",
    updated: "2025-02-01T00:00:00Z",
    summary: "Fixture",
    action: "Review",
  };
  const row = {
    cve: "CVE-2099-1000",
    score: null,
    scale: "",
    severity: "unknown",
    withdrawn: false,
    kev: true,
    sources: [ref],
    statuses: {
      affected: 0,
      fixed: 0,
      not_affected: 0,
      under_investigation: 0,
    },
  };
  t.mock.method(globalThis, "fetch", async () =>
    Response.json({ count: 1, results: [row], feeds: [], reviewed_agents: 0 }),
  );
  const list = () => advisoryApi.list(5, new URLSearchParams(), signal);
  assert.equal((await list()).results[0].score, null);
  ref.url = "https://www.cisa.gov.example.org";
  await assert.rejects(list());
});
