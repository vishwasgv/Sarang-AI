const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const KEY = process.env.NEXT_PUBLIC_API_KEY ?? "";

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { "x-api-key": KEY, ...(init.headers as Record<string, string>) };
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, { ...init, headers });
  } catch {
    throw new Error("Cannot reach the Sarang AI server. Check that the backend is running, then try again.");
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? body);
    } catch {}
    if (res.status === 401) throw new Error("The API key was rejected. Check NEXT_PUBLIC_API_KEY.");
    if (res.status === 503) throw new Error(`The service is temporarily unavailable (${detail}).`);
    throw new Error(detail);
  }
  return res.json();
}

export type Citation = { supported: boolean; chunk_id: number; document_name: string; page: number | null; excerpt: string; similarity: number };
export type ToolRun = { name: string; arguments: Record<string, unknown>; ok: boolean; result: unknown; duration_ms: number };
export type Source = { chunk_id: number; document_name: string; page: number | null; excerpt: string; similarity: number };
export type Answer = { agents?: { agent: string; tools_offered: string[]; findings: string }[]; mode?: string; plan: string[]; verification: { checked: number; unverified: number[]; all_verified: boolean }; request_id: string; retrieved_sources: Source[]; route: string; answer: string; citations: Citation[]; invalid_citation_labels: number[]; tool_runs: ToolRun[]; total_ms: number };
export type Doc = { id: number; name: string; status: string; error: string | null; chunks: number; created_at: string };
