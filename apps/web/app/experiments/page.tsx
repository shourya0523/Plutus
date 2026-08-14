import { API_BASE } from "../../lib/api";

export default async function ExperimentsPage() {
  let body: unknown = null;
  try {
    const res = await fetch(`${API_BASE}/v1/experiments`, { cache: "no-store" });
    body = await res.json();
  } catch {
    body = { hint: "API offline" };
  }
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Experiments</h1>
      <p className="text-zinc-400 text-sm">
        Strategy version, dataset snapshot, parameters, in/out-of-sample, metrics, rejection notes. Failed
        experiments are retained. Max Sharpe is not auto-selected.
      </p>
      <pre className="rounded-lg bg-zinc-900 p-4 text-xs overflow-auto">{JSON.stringify(body, null, 2)}</pre>
    </div>
  );
}
