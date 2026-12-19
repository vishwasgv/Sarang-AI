"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

/* eslint-disable @typescript-eslint/no-explicit-any */
export default function Evaluation() {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api<any>("/evaluation/latest").then(setData).catch((e) => setErr(e instanceof Error ? e.message : String(e))); }, []);
  if (err) return <div className="rounded-lg border bg-white p-6 text-sm text-slate-700"><p className="font-medium">No evaluation data available.</p><p className="mt-1 text-slate-600">{err}</p></div>;
  if (!data) return <p className="text-sm text-slate-700">Loading…</p>;
  const pct = (v: number | null | undefined) => (v == null ? "n/a" : `${(v * 100).toFixed(0)}%`);
  const r = data.retrieval, a = data.agent, m = data.agent_multi;
  return (
    <div className="space-y-6">
      <div><h1 className="text-3xl font-bold tracking-tight text-brand-950">Evaluation</h1><p className="mt-1 text-lg text-slate-700">Latest recorded run. Content checks are string heuristics, not answer-quality scores.</p></div>
      {r && <Tiles cols="md:grid-cols-4" items={[["Retrieval cases", r.cases], [`Recall@${r.k}`, r.recall_at_k.toFixed(3)], ["MRR", r.mrr.toFixed(3)], ["Mean retrieval ms", r.mean_latency_ms]]} />}
      {a ? <Tiles cols="md:grid-cols-3" items={[["Agent cases", a.cases], ["Tool selection", pct(a.tool_selection_accuracy)], ["Unnecessary tool calls", pct(a.unnecessary_tool_call_rate)], ["Tool success", pct(a.tool_execution_success)], ["Citation validity", pct(a.citation_validity_rate)], ["Cited when docs used", pct(a.citation_rate_when_kb_used)], ["Content check (heuristic)", pct(a.content_check_pass_rate_heuristic)], ["Answers with unverified numbers", pct(a.answers_with_unverified_numbers_rate)], ["Mean latency", a.mean_latency_ms ? `${(a.mean_latency_ms / 1000).toFixed(1)} s` : "n/a"]]} />
        : <p className="text-sm text-slate-600">No agent run recorded yet.</p>}
      {m && <><h2 className="text-lg font-bold text-brand-950">Multi-agent mode</h2><Tiles cols="md:grid-cols-3" items={[["Cases", m.cases], ["Tool selection", pct(m.tool_selection_accuracy)], ["Unnecessary tool calls", pct(m.unnecessary_tool_call_rate)], ["Cited when docs used", pct(m.citation_rate_when_kb_used)], ["Content check (heuristic)", pct(m.content_check_pass_rate_heuristic)], ["Mean latency", m.mean_latency_ms ? `${(m.mean_latency_ms / 1000).toFixed(1)} s` : "n/a"]]} /></>}
      {data.llm && <p className="text-sm text-slate-700">Model: {data.llm.provider} / {data.llm.model}. {a?.note}</p>}
      <Table title="Retrieval results" rows={r?.results} cols={["id", "category", "rank", "hit", "latency_ms"]} />
      <Table title="Agent results" rows={a?.results} cols={["id", "category", "route", "tool_selection_correct", "citations_valid", "latency_ms", "error"]} />
    </div>
  );
}
function Tiles({ items, cols = "md:grid-cols-4" }: { items: [string, unknown][]; cols?: string }) {
  return <div className={`grid grid-cols-2 gap-3 ${cols}`}>{items.map(([k, v]) => <div key={k} className="rounded-xl border border-brand-200 border-t-4 border-t-brand-500 bg-white p-4 shadow-card"><div className="text-sm font-medium text-slate-700">{k}</div><div className="mt-1 text-3xl font-bold text-brand-950">{String(v)}</div></div>)}</div>;
}
function Table({ title, rows, cols }: { title: string; rows?: any[]; cols: string[] }) {
  if (!rows) return null;
  return (
    <section><h2 className="mb-2 text-lg font-bold text-brand-950">{title}</h2>
      <div className="overflow-x-auto rounded-2xl border border-brand-200 bg-white shadow-card"><table className="w-full text-left text-sm"><thead><tr className="bg-brand-50 text-xs font-bold uppercase tracking-wider text-brand-900">{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{rows.map((r) => <tr key={r.id} className="border-t border-brand-100">{cols.map((c) => <td key={c} className="py-1">{String(r[c] ?? "")}</td>)}</tr>)}</tbody></table></div>
    </section>
  );
}
