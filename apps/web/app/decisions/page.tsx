import { API_BASE } from "../../lib/api";

export default async function DecisionsPage() {
  let body: unknown = null;
  try {
    const res = await fetch(`${API_BASE}/v1/decision-log`, { cache: "no-store" });
    body = await res.json();
  } catch {
    body = { hint: "API offline" };
  }
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Decision log</h1>
      <p className="text-zinc-400 text-sm">
        What changed, what was known, which strategy/version, evidence/theses, target change, risk rules,
        simulated execution. LIVE writes are not possible.
      </p>
      <pre className="rounded-lg bg-zinc-900 p-4 text-xs overflow-auto">{JSON.stringify(body, null, 2)}</pre>
    </div>
  );
}
