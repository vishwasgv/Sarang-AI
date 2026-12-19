"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

/* eslint-disable @typescript-eslint/no-explicit-any */
export default function Evaluation() {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api<any>("/evaluation/latest").then(setData).catch((e) => setErr(String(e))); }, []);
  if (err) return <p className="text-sm text-slate-600">{err}</p>;
  if (!data) return <p className="text-sm text-slate-500">Loading…</p>;
  const pct = (v: number | null | undefined) => (v == null ? "n/a" : `${(v * 100).toFixed(0)}%`);
  const r = data.retrieval, a = data.agent;
  return (
    <div className="space-y-6">
      <h1 className="text-lg font-semibold">Evaluation (latest recorded run)</h1>
      {r && <Tiles items={[["Retrieval cases", r.cases], [`Recall@${r.k}`, r.recall_at_k.toFixed(3)], ["MRR", r.mrr.toFixed(3)], ["Mean retrieval ms", r.mean_latency_ms]]} />}
      {a ? <Tiles items={[["Agent cases", a.cases], ["Tool selection", pct(a.tool_selection_accuracy)], ["Unnecessary tool calls", pct(a.unnecessary_tool_call_rate)], ["Tool success", pct(a.tool_execution_success)], ["Citation validity", pct(a.citation_validity_rate)], ["Mean latency ms", a.mean_latency_ms]]} />
        : <p className="text-sm text-slate-500">No agent run recorded yet.</p>}
      {data.llm && <p className="text-xs text-slate-500">Model: {data.llm.provider} / {data.llm.model}. {a?.note}</p>}
      <Table title="Retrieval results" rows={r?.results} cols={["id", "category", "rank", "hit", "latency_ms"]} />
      <Table title="Agent results" rows={a?.results} cols={["id", "category", "route", "tool_selection_correct", "citations_valid", "latency_ms", "error"]} />
    </div>
  );
}
function Tiles({ items }: { items: [string, unknown][] }) {
  return <div className="grid grid-cols-2 gap-3 md:grid-cols-3">{items.map(([k, v]) => <div key={k} className="rounded border bg-white p-3"><div className="text-xs text-slate-500">{k}</div><div className="text-xl font-semibold">{String(v)}</div></div>)}</div>;
}
function Table({ title, rows, cols }: { title: string; rows?: any[]; cols: string[] }) {
  if (!rows) return null;
  return (
    <section><h2 className="mb-1 text-sm font-semibold">{title}</h2>
      <table className="w-full text-left text-xs"><thead><tr className="border-b text-slate-500">{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{rows.map((r) => <tr key={r.id} className="border-b">{cols.map((c) => <td key={c} className="py-1">{String(r[c] ?? "")}</td>)}</tr>)}</tbody></table>
    </section>
  );
}
