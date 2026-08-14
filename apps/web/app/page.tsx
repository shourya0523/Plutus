import { API_BASE } from "../lib/api";

async function loadPortfolio() {
  try {
    const res = await fetch(`${API_BASE}/v1/portfolio`, { cache: "no-store" });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export default async function PortfolioPage() {
  const portfolio = await loadPortfolio();
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Portfolio</h1>
      <p className="text-zinc-400 text-sm">
        NAV, positions, strategy attribution, risk, and recent decisions. Data from the domain API — no
        execution logic in the UI.
      </p>
      <pre className="rounded-lg bg-zinc-900 p-4 text-xs overflow-auto">
        {JSON.stringify(portfolio ?? { hint: "start the API on :8000" }, null, 2)}
      </pre>
    </div>
  );
}
