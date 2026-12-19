"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Ev = { request_id: string; created_at: string; route: string; retrieved_chunks: number; tools: string; tool_ms: number; llm_ms: number; total_ms: number; success: boolean; error: string | null };

export default function Observability() {
  const [rows, setRows] = useState<Ev[]>([]);
  const [err, setErr] = useState("");
  useEffect(() => { api<Ev[]>("/observability/events").then(setRows).catch((e) => setErr(String(e))); }, []);
  return (
    <div className="space-y-3">
      <h1 className="text-lg font-semibold">Recent requests</h1>
      {err && <p className="text-sm text-red-600">{err}</p>}
      <table className="w-full text-left text-xs">
        <thead><tr className="border-b text-slate-500"><th>Time</th><th>Request</th><th>Route</th><th>Chunks</th><th>Tools</th><th>Tool ms</th><th>LLM+other ms</th><th>Total ms</th><th>Status</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.request_id} className="border-b">
            <td className="py-1">{new Date(r.created_at).toLocaleTimeString()}</td><td>{r.request_id.slice(0, 8)}</td><td>{r.route}</td>
            <td>{r.retrieved_chunks}</td><td>{r.tools || "-"}</td><td>{r.tool_ms}</td><td>{r.llm_ms}</td><td>{r.total_ms}</td>
            <td className={r.success ? "text-emerald-700" : "text-red-700"}>{r.success ? "ok" : `failed: ${r.error ?? ""}`}</td>
          </tr>))}</tbody>
      </table>
      {rows.length === 0 && !err && <p className="text-sm text-slate-500">No requests recorded yet.</p>}
    </div>
  );
}
