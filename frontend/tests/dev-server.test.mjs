import assert from "node:assert/strict";
import { test } from "node:test";
import config from "../vite.config.ts";

test("the dashboard uses a fixed loopback port and same-origin Django proxy", (t) => {
  const previous = process.env;
  process.env = { ...previous };
  t.after(() => { process.env = previous; });
  delete process.env.SIEM_UI_PORT;
  delete process.env.SIEM_DJANGO_PORT;
  const { server } = config();
  assert.equal(server.host, "127.0.0.1");
  assert.equal(server.strictPort, true);
  assert.equal(server.port, 5187);
  assert.deepEqual(server.proxy["/api"], {
    target: "http://127.0.0.1:18014",
    changeOrigin: false,
  });

  process.env.SIEM_UI_PORT = "5190";
  process.env.SIEM_DJANGO_PORT = "8000";
  const custom = config().server;
  assert.equal(custom.port, 5190);
  assert.equal(custom.proxy["/api"].target, "http://127.0.0.1:8000");
  process.env.SIEM_UI_PORT = "65536";
  assert.throws(() => config(), /Invalid SIEM_UI_PORT/);
  delete process.env.SIEM_UI_PORT;
  process.env.SIEM_DJANGO_PORT = "other-host:80";
  assert.throws(() => config(), /Invalid SIEM_DJANGO_PORT/);
});
