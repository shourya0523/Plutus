import { API_BASE } from "../../../lib/api";

export default async function SecurityResearchPage({
  params,
}: {
  params: Promise<{ securityId: string }>;
}) {
  const { securityId } = await params;
  let security: unknown = null;
  let theses: unknown = null;
  try {
    security = await (await fetch(`${API_BASE}/v1/securities/${securityId}`, { cache: "no-store" })).json();
    theses = await (await fetch(`${API_BASE}/v1/theses`, { cache: "no-store" })).json();
  } catch {
    security = { hint: "API offline" };
  }
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Research · {securityId}</h1>
      <p className="text-zinc-400 text-sm">
        Current thesis, revisions, evidence, strongest counter-thesis, catalysts, falsifiers, model/prompt
        provenance, related strategies.
      </p>
      <pre className="rounded-lg bg-zinc-900 p-4 text-xs overflow-auto">
        {JSON.stringify({ security, theses }, null, 2)}
      </pre>
    </div>
  );
}
