import { z } from "zod";
import { request } from "./api";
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
const asset = z.object({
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
  source: z.string(),
  count: number,
});
const value = z
  .object({ state: z.string(), service: z.string().nullable() })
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
  operator: number.nullable(),
  digest: z.string().nullable(),
});
export const approve = async (ws: number, data: object) =>
  asset.parse(await request(root(ws) + "assets/", data));
export const upload = async (ws: number, file: File) => {
  if (file.size > 262144 || !file.size) throw new Error("Invalid report size");
  return z
    .object({
      reports: z
        .array(z.object({ id, asset: id, duplicate: z.boolean() }))
        .min(1)
        .max(64),
    })
    .parse(await request(root(ws) + "reports/", file));
};
