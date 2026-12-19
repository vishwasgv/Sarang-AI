"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Ev = { request_id: string; created_at: string; route: string; retrieved_chunks: number; tools: string; tool_ms: number; llm_ms: number; total_ms: number; success: boolean; error: string | null };

export default function Observability() {
  const [rows, setRows] = useState<Ev[]>([]);
  const [err, setErr] = useState("");
  const load = () => api<Ev[]>("/observability/events").then((r) => { setRows(r); setErr(""); }).catch((e) => setErr(e instanceof Error ? e.message : String(e)));
  useEffect(() => { load(); }, []);
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between"><div><h1 className="text-3xl font-bold tracking-tight text-brand-950">Observability</h1><p className="mt-1 text-lg text-slate-700">The latest requests, with real timings from the server.</p></div><button onClick={load} className="rounded-xl bg-brand-700 px-4 py-2 text-base font-semibold text-white hover:bg-brand-800">Refresh</button></div>
      {err && <p className="text-sm text-red-700" role="alert">{err}</p>}
      <div className="overflow-x-auto rounded-2xl border border-brand-200 bg-white shadow-card"><table className="w-full text-left text-sm">
        <thead><tr className="bg-brand-50 text-xs font-bold uppercase tracking-wider text-brand-900"><th>Time</th><th>Request</th><th>Route</th><th>Chunks</th><th>Tools</th><th>Tool ms</th><th>LLM+other ms</th><th>Total ms</th><th>Status</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.request_id} className="border-t border-brand-100 hover:bg-brand-50/50">
            <td className="py-1">{new Date(r.created_at).toLocaleTimeString()}</td><td>{r.request_id.slice(0, 8)}</td><td>{r.route}</td>
            <td>{r.retrieved_chunks}</td><td>{r.tools || "-"}</td><td>{Math.round(r.tool_ms).toLocaleString()}</td><td>{Math.round(r.llm_ms).toLocaleString()}</td><td>{Math.round(r.total_ms).toLocaleString()}</td>
            <td className={`font-semibold ${r.success ? "text-emerald-800" : "text-red-800"}`}>{r.success ? "ok" : `failed: ${r.error ?? ""}`}</td>
          </tr>))}</tbody>
      </table></div>
      {rows.length === 0 && !err && <p className="rounded-2xl border border-brand-200 bg-white p-8 text-center text-base text-slate-700 shadow-card">No requests recorded yet. Ask a question on the Assistant page and it will appear here.</p>}
    </div>
  );
}
