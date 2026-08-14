import { API_BASE } from "../../lib/api";

export default async function StrategiesPage() {
  let body: unknown = null;
  try {
    const res = await fetch(`${API_BASE}/v1/strategies`, { cache: "no-store" });
    body = await res.json();
  } catch {
    body = { hint: "API offline" };
  }
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Strategies</h1>
      <p className="text-zinc-400 text-sm">
        Mandate, version, target, holdings, backtest vs shadow, turnover, drawdown, signals, theses.
      </p>
      <pre className="rounded-lg bg-zinc-900 p-4 text-xs overflow-auto">{JSON.stringify(body, null, 2)}</pre>
    </div>
  );
}
