export const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

export type NavPoint = { t: string; v: number };

export async function fetchJson<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`${path} ${res.status}`);
  }
  return res.json() as Promise<T>;
}
