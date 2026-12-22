import { test } from "node:test";
import assert from "node:assert/strict";
import { learningApi } from "../src/lib/api.ts";
test("learning actions pin workspace, generation and approved version and require CSRF", async (t) => {
  const version = "a".repeat(64);
  const body = { action: "approve", version, generation: 0, acknowledge: true };
  const mock = t.mock.method(globalThis, "fetch", async (url, options) => {
    if (url.endsWith("/auth/csrf/"))
      return Response.json({ csrfToken: "nonce" });
    assert.equal(url, "/api/v1/workspaces/1/learning/logistic/actions/");
    assert.equal(options.headers.get("X-CSRFToken"), "nonce");
    assert.deepEqual(JSON.parse(options.body), body);
    return Response.json({
      action: "approve",
      generation: 1,
      current: version,
      previous: null,
      actor: 1,
      at: new Date().toISOString(),
    });
  });
  for (const change of [
    { acknowledge: false },
    { version: "../" },
    { generation: -1 },
    { path: "x" },
  ])
    await assert.rejects(
      learningApi.action(1, "logistic", { ...body, ...change }),
    );
  await assert.rejects(learningApi.history(1, "bad", 1, 1));
  await assert.rejects(learningApi.score(1, "logistic", "bad"));
  assert.equal(mock.mock.callCount(), 0);
  assert.equal(
    (await learningApi.action(1, "logistic", body)).current,
    version,
  );
  await assert.rejects(
    learningApi.action(1, "logistic", { ...body, generation: 1 }),
  );
});
test("training separates empty history, denied requests and wrong workspaces", async (t) => {
  const response = {
    count: 0,
    results: [],
    deployments: [],
    checks: [],
    deployment_count: 0,
    workspace: 2,
    family: "mlp",
    admin: false,
    source: "local",
    enabled: false,
    hours: 0,
    due: null,
    active: null,
    latest: null,
    generation: 0,
    config: {
      version: "test",
      min_rows: 80,
      min_fresh: 16,
      min_f1: 0.65,
      min_recall: 0.6,
      max_fpr: 0.25,
      max_regression: 0.03,
      max_latency_ms: 100,
      max_rss_mb: 1536,
    },
  };
  const mock = t.mock.method(globalThis, "fetch", async () =>
    Response.json(response),
  );
  assert.equal((await learningApi.history(2, "mlp", 1, 1)).count, 0);
  await assert.rejects(learningApi.history(1, "mlp", 1, 1));
  mock.mock.mockImplementation(async () =>
    Response.json({ detail: "denied" }, { status: 403 }),
  );
  await assert.rejects(
    learningApi.history(2, "mlp", 1, 1),
    (e) => e.status === 403,
  );
});
