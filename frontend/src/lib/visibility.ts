import { z } from "zod";
import { request, observation as reading } from "./api";
export const id = z.string().uuid(),
  time = z.string().datetime({ offset: true }),
  number = z.number().int().nonnegative();
export const page = <T extends z.ZodTypeAny>(row: T) =>
  z.object({ count: number, results: z.array(row).max(25) });
export const root = (ws: number) =>
  "network/workspaces/" + number.positive().parse(ws) + "/";
export const get = async <T extends z.ZodTypeAny>(
  ws: number,
  path: string,
  type: T,
  signal: AbortSignal,
): Promise<z.output<T>> =>
  type.parse(
    await request(
      root(ws) + path,
      undefined,
      AbortSignal.any([signal, AbortSignal.timeout(15000)]),
    ),
  );
const context = {
  role: z.string(),
  exposure: z.string(),
  reachability: z.string(),
};
const asset = z.object({
  ...context,
  id,
  target: z.string(),
  agent_id: id.nullable(),
  approved: time,
  retired: time.nullable(),
  fixture: z.boolean(),
});
const report = z.object({
  id,
  asset: id,
  reported: time,
  imported: time,
  coverage: z.string(),
  states: z.record(number),
  source: z.string(),
  count: number,
});
const value = z
  .object({
    state: z.string(),
    service: z.string().nullable(),
    product: z.string().nullable(),
    version: z.string().nullable(),
    cpes: z.array(z.string()).max(4).optional(),
  })
  .nullable();
const observation = z.object({
  protocol: z.string(),
  port: number.nullable(),
  change: z.string(),
  before: value,
  after: value,
});
export const assets = page(asset),
  reports = page(report);
export const detail = page(observation).extend({
  asset,
  report,
  before: report.nullable(),
  os_guess: z.string().nullable(),
  os_confidence: number.nullable(),
  operator: number.nullable(),
  digest: z.string().nullable(),
});
export const approve = async (ws: number, data: object) =>
  asset.parse(await request(root(ws) + "assets/", data));
export const upload = async (ws: number, file: File, selected: string) => {
  if (file.size > 262144 || !file.size) throw new Error("Invalid report size");
  return z
    .object({
      reports: z
        .array(z.object({ id, asset: id, duplicate: z.boolean() }))
        .min(1)
        .max(64),
    })
    .parse(
      await request(root(ws) + "reports/?asset=" + id.parse(selected), file),
    );
};
export const runs = page(
  z.object({
    agent: z.string(),
    interface: z.string(),
    id,
    source: z.enum(["linux.network", "fixture"]),
    reading,
  }),
);
export const graph = z.object({
  agents: z.array(z.object({ id, name: z.string() })).max(32),
  assets: z
    .array(
      z.object({
        id,
        fixture: z.boolean(),
        report: id,
        target: z.string(),
        at: time,
        counts: z.record(number),
        changes: z
          .array(
            observation
              .omit({ before: true, after: true })
              .extend({ service: z.string().nullable() }),
          )
          .max(8),
      }),
    )
    .max(12),
  edges: z
    .array(
      z.object({
        agent: id,
        kind: z.string(),
        at: time,
        fixture: z.boolean(),
        endpoint: z.string(),
        interface: id.optional(),
        event: id.optional(),
        asset: id.optional(),
        report: id.optional(),
      }),
    )
    .max(116),
  truncated: z.boolean(),
});
const simulation = z
  .object({ address: z.string(), mac: z.string() })
  .nullable()
  .optional();
export const scheduled = z.object({
  id,
  interface: id,
  name: z.string(),
  agent: id,
  source: z.string(),
  owner: number.nullable(),
  operator: z.string().nullable(),
  kind: z.enum(["inventory", "simulation"]),
  approved: time.nullable(),
  cancelled: time.nullable(),
  runs: z
    .array(
      z.object({
        id,
        due: time,
        started: time.nullable(),
        finished: time.nullable(),
        status: z.string(),
        rollback: z.string(),
        event: id.nullable(),
        result: z
          .object({
            before: simulation,
            observed: simulation,
            after: simulation,
            error: z.string().optional(),
          })
          .nullable(),
      }),
    )
    .max(24),
});
export const finding = z
  .object({
    id,
    ...context,
    rule: z.string(),
    incident: id.nullable(),
    review: z.enum(["alert", "pending", "unlinked", "expected"]),
    created: time,
    asset: id,
    fixture: z.boolean(),
    target: z.string(),
    protocol: z.string(),
    port: number.nullable(),
    service: z.string().nullable(),
    before: report,
    after: report,
  })
  .refine(
    (r) =>
      r.before.asset === r.asset &&
      r.after.asset === r.asset &&
      r.before.id !== r.after.id,
  );
export const findings = page(finding);
export const review = z
  .object({
    status: z.enum(["grounded", "abstained", "evidence_only"]),
    fixture: z.boolean(),
    observation: z.string().nullable(),
    inference: z.string().nullable(),
    limit: z.string(),
    citations: z.array(z.object({ id, at: time, owner: id })).max(2),
  })
  .strict()
  .refine((r) => {
    if ((r.status === "grounded") !== Boolean(r.inference)) return false;
    if (!r.observation) return r.status === "abstained" && !r.citations.length;
    const [a, b] = r.citations;
    return (
      !!a &&
      !!b &&
      a.id !== b.id &&
      a.owner === b.owner &&
      Date.parse(a.at) <= Date.parse(b.at)
    );
  });

export const date = (t: string) => new Date(t).toLocaleString();
