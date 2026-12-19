"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Ev = { request_id: string; created_at: string; route: string; retrieved_chunks: number; tools: string; tool_ms: number; llm_ms: number; total_ms: number; success: boolean; error: string | null };

export default function Observability() {
  const [rows, setRows] = useState<Ev[]>([]);
  const [err, setErr] = useState("");
  const load = () => api<Ev[]>("/observability/events").then((r) => { setRows(r); setErr(""); }).catch((e) => setErr(String(e)));
  useEffect(() => { load(); }, []);
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between"><h1 className="text-xl font-semibold">Recent requests</h1><button onClick={load} className="rounded-md border bg-white px-3 py-1 text-sm hover:bg-slate-50">Refresh</button></div>
      {err && <p className="text-sm text-red-700" role="alert">{err}</p>}
      <div className="overflow-x-auto rounded-lg border bg-white"><table className="w-full text-left text-xs">
        <thead><tr className="bg-slate-50 text-slate-600"><th>Time</th><th>Request</th><th>Route</th><th>Chunks</th><th>Tools</th><th>Tool ms</th><th>LLM+other ms</th><th>Total ms</th><th>Status</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.request_id} className="border-b">
            <td className="py-1">{new Date(r.created_at).toLocaleTimeString()}</td><td>{r.request_id.slice(0, 8)}</td><td>{r.route}</td>
            <td>{r.retrieved_chunks}</td><td>{r.tools || "-"}</td><td>{r.tool_ms}</td><td>{r.llm_ms}</td><td>{r.total_ms}</td>
            <td className={r.success ? "text-emerald-700" : "text-red-700"}>{r.success ? "ok" : `failed: ${r.error ?? ""}`}</td>
          </tr>))}</tbody>
      </table></div>
      {rows.length === 0 && !err && <p className="text-sm text-slate-600">No requests recorded yet.</p>}
    </div>
  );
}
