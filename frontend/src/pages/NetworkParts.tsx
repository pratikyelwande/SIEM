import { message } from "@/lib/api";
export const date = (t: string) => new Date(t).toLocaleString();
export type Scope = { ws: number; admin: boolean };
export function Result({ error }: { error: unknown }) {
  return error ? (
    <p role="alert">{message(error)}</p>
  ) : (
    <p role="status">Loading evidence…</p>
  );
}
export function Pages({
  n,
  total,
  go,
}: {
  n: number;
  total: number;
  go: (n: number) => void;
}) {
  return n === 1 && total <= 25 ? null : (
    <div className="row">
      <button className="act" disabled={n <= 1} onClick={() => go(n - 1)}>
        Previous
      </button>
      Page {n} · {total} records
      <button
        className="act"
        disabled={n * 25 >= total}
        onClick={() => go(n + 1)}
      >
        Next
      </button>
    </div>
  );
}
