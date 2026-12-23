import { useQuery } from "@tanstack/react-query";
import { detail, get, id, reports } from "@/lib/visibility";

export function useReportHistory(ws: number, asset: string, page: number) {
  return useQuery({
    queryKey: ["reports", ws, asset, page],
    enabled: Boolean(asset),
    queryFn: ({ signal }) =>
      get(
        ws,
        "assets/" + id.parse(asset) + "/reports/?page=" + page,
        reports.refine((history) =>
          history.results.every((r) => r.asset === asset),
        ),
        signal,
      ),
  });
}

export function useServiceReport(
  ws: number,
  asset: string,
  pk: string,
  page: number,
  filters: URLSearchParams,
) {
  const q = new URLSearchParams({ page: String(page) });
  for (const key of ["protocol", "change", "before", "state"])
    if (filters.get(key)) q.set(key, filters.get(key)!);
  return useQuery({
    queryKey: ["detail", ws, asset, pk, q.toString()],
    enabled: Boolean(asset && pk),
    queryFn: ({ signal }) =>
      get(
        ws,
        "reports/" + id.parse(pk) + "/?" + q,
        detail.refine(
          (d) =>
            d.report.id === pk &&
            d.report.asset === asset &&
            d.asset.id === asset &&
            (!d.before || d.before.asset === asset),
        ),
        signal,
      ),
  });
}
