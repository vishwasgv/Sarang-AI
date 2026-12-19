"use client";
import { useEffect, useRef, useState } from "react";
import { api, Answer } from "@/lib/api";

type Turn = { question: string; answer?: Answer; error?: string };

const EXAMPLES = [
  { icon: "📦", tag: "Documents + records", q: "Based on the inventory policy document, is WID-100 below the minimum stock level and how many units must be reordered?" },
  { icon: "🔎", tag: "Reconciliation", q: "Is there an inventory discrepancy for PAD-400?" },
  { icon: "💰", tag: "Valuation", q: "What is the inventory value of BOL-200?" },
  { icon: "↩️", tag: "Policy lookup", q: "How many days do customers have to return products according to the returns policy document?" },
];

const FEATURES = ["Documents + live records", "Every claim shows its evidence", "Numbers are verified"];

export default function Assistant() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState<"single" | "multi" | "langchain">("single");
  const [elapsed, setElapsed] = useState(0);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [turns]);
  useEffect(() => {
    if (!busy) return;
    setElapsed(0);
    const t = setInterval(() => setElapsed((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [busy]);

  async function send(q?: string) {
    const question = (q ?? text).trim();
    if (question.length < 3 || busy) return;
    const history = turns.filter((x) => x.answer).slice(-3).map((x) => ({ question: x.question, answer: x.answer!.answer }));
    setText("");
    setBusy(true);
    setTurns((t) => [...t, { question }]);
    try {
      const answer = await api<Answer>("/ask", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ question, history, mode }) });
      setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, answer } : x)));
    } catch (e) {
      setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, error: e instanceof Error ? e.message : String(e) } : x)));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-[72vh] flex-col">
      <div className="flex-1 space-y-8">
        {turns.length === 0 && (
          <section className="space-y-6">
            <div className="rounded-2xl bg-gradient-to-br from-brand-500 to-brand-300 p-7 shadow-card">
              <h1 className="text-3xl font-bold tracking-tight text-brand-950">Ask about your business</h1>
              <p className="mt-2 max-w-xl text-lg leading-7 text-brand-950">Get answers that combine your policy documents with live inventory, purchase and sales records.</p>
              <ul className="mt-4 flex flex-wrap gap-2">
                {FEATURES.map((f) => <li key={f} className="rounded-full bg-white/80 px-3 py-1 text-sm font-semibold text-brand-900">✓ {f}</li>)}
              </ul>
            </div>
            <div>
              <h2 className="mb-3 text-sm font-bold uppercase tracking-wide text-brand-800">Try one of these</h2>
              <div className="grid gap-3 sm:grid-cols-2">
                {EXAMPLES.map((e) => (
                  <button key={e.q} onClick={() => send(e.q)} className="group rounded-xl border border-brand-200 bg-white p-4 text-left shadow-card transition hover:-translate-y-0.5 hover:border-brand-500">
                    <span className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-brand-700"><span className="text-lg" aria-hidden>{e.icon}</span>{e.tag}</span>
                    <span className="mt-1.5 block text-base leading-6 text-slate-800">{e.q}</span>
                  </button>
                ))}
              </div>
            </div>
          </section>
        )}
        {turns.map((t, i) => (
          <div key={i} className="space-y-4">
            <div className="ml-auto w-fit max-w-2xl rounded-2xl rounded-br-sm bg-brand-700 px-4 py-3 text-base leading-7 text-white shadow-card">{t.question}</div>
            <div className="flex gap-3">
              <div className="mt-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-brand-500 text-sm font-bold text-brand-950" aria-hidden>S</div>
              <div className="min-w-0 flex-1">
                {!t.answer && !t.error && (
                  <p className="flex items-center gap-3 rounded-2xl border border-brand-200 bg-white p-4 text-base text-slate-700 shadow-card" role="status">
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-brand-200 border-t-brand-600" />
                    Gathering evidence… {elapsed}s <span className="text-sm text-slate-600">(a local model can take up to a minute)</span>
                  </p>
                )}
                {t.error && <p role="alert" className="rounded-2xl border border-red-300 bg-red-50 p-4 text-base text-red-900">Could not get an answer. {t.error}</p>}
                {t.answer && <AnswerCard a={t.answer} />}
              </div>
            </div>
          </div>
        ))}
        <div ref={end} />
      </div>
      <form onSubmit={(e) => { e.preventDefault(); send(); }} className="sticky bottom-0 mt-6 flex gap-2 bg-gradient-to-t from-[#F5FBFE] via-[#F5FBFE] to-transparent pb-3 pt-6">
        <label htmlFor="q" className="sr-only">Your question</label>
        <select aria-label="Agent mode" value={mode} onChange={(e) => setMode(e.target.value as typeof mode)} disabled={busy}
          className="rounded-xl border-2 border-brand-200 bg-white px-3 text-sm font-semibold text-brand-900"
          title="Single: one tool-using agent. Multi-agent: separate document, data and writer agents. LangChain: the same tools on a LangChain/LangGraph agent.">
          <option value="single">Single agent</option>
          <option value="multi">Multi-agent</option>
          <option value="langchain">LangChain agent</option>
        </select>
        <input id="q" value={text} onChange={(e) => setText(e.target.value)} maxLength={2000} placeholder="Ask a question about your documents or stock…" autoComplete="off"
          className="flex-1 rounded-xl border-2 border-brand-200 bg-white px-4 py-3 text-base shadow-card placeholder:text-slate-500 focus:border-brand-500" />
        <button type="submit" disabled={busy || text.trim().length < 3} className="rounded-xl bg-brand-700 px-6 py-3 text-base font-bold text-white shadow-card hover:bg-brand-800 disabled:cursor-not-allowed disabled:opacity-40">{busy ? "Working…" : "Ask"}</button>
        {turns.length > 0 && <button type="button" onClick={() => setTurns([])} disabled={busy} className="rounded-xl border-2 border-brand-200 bg-white px-4 text-base font-semibold text-brand-800 hover:bg-brand-50 disabled:opacity-40">Clear</button>}
      </form>
    </div>
  );
}

function Section({ title, tone, children }: { title: string; tone: "brand" | "green" | "gray"; children: React.ReactNode }) {
  const color = { brand: "text-brand-800", green: "text-emerald-800", gray: "text-slate-700" }[tone];
  return (
    <section>
      <h3 className={`mb-1.5 text-xs font-bold uppercase tracking-wider ${color}`}>{title}</h3>
      <div className="space-y-2">{children}</div>
    </section>
  );
}

function AnswerCard({ a }: { a: Answer }) {
  return (
    <div className="space-y-4 rounded-2xl border border-brand-200 bg-white p-5 shadow-card" aria-live="polite">
      <p className="whitespace-pre-wrap text-[17px] leading-8 text-slate-900">{a.answer || "The assistant returned no answer text."}</p>
      {a.verification.checked > 0 && (
        <p className={`inline-block rounded-full px-3 py-1 text-sm font-semibold ${a.verification.all_verified ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-900"}`}>
          {a.verification.all_verified ? `✓ All ${a.verification.checked} numbers trace to the evidence` : `⚠ Numbers not found in the evidence: ${a.verification.unverified.join(", ")}`}
        </p>
      )}
      {a.invalid_citation_labels.length > 0 && <p className="text-sm font-medium text-red-800">Rejected unverifiable citation labels: {a.invalid_citation_labels.join(", ")}</p>}
      {a.agents && a.agents.length > 0 && (
        <Section title="Agents that worked on this" tone="brand">
          {a.agents.map((g, i) => (
            <details key={i} className="rounded-lg border border-brand-200 bg-white p-3 text-base">
              <summary className="cursor-pointer font-medium">{g.agent} <span className="font-normal text-slate-700">· tools: {g.tools_offered.length ? g.tools_offered.join(", ") : "none"}</span></summary>
              <p className="mt-2 whitespace-pre-wrap leading-7 text-slate-800">{g.findings}</p>
            </details>
          ))}
        </Section>
      )}
      {a.plan.length > 0 && (
        <ol className="flex flex-wrap items-center gap-x-1 gap-y-1 text-sm text-slate-700" aria-label="Plan">
          {a.plan.map((s, i) => <li key={i} className="flex items-center gap-1"><span className="rounded-md bg-brand-50 px-2 py-0.5 text-brand-900">{s}</span>{i < a.plan.length - 1 && <span aria-hidden className="text-brand-500">→</span>}</li>)}
        </ol>
      )}
      {a.citations.length > 0 && (
        <Section title="Document evidence" tone="brand">
          {a.citations.map((c) => (
            <details key={c.chunk_id} className="rounded-lg border border-brand-200 border-l-4 border-l-brand-500 bg-brand-50 p-3 text-base">
              <summary className="cursor-pointer font-medium text-brand-950">{c.document_name}{c.page ? ` · page ${c.page}` : ""} <span className="font-normal text-slate-700">· chunk {c.chunk_id} · similarity {c.similarity.toFixed(2)}</span>{!c.supported && <span className="ml-2 rounded bg-amber-100 px-1.5 py-0.5 text-xs font-semibold text-amber-900">⚠ weak match to the claim</span>}</summary>
              <p className="mt-2 whitespace-pre-wrap leading-7 text-slate-800">{c.excerpt}</p>
            </details>
          ))}
        </Section>
      )}
      {a.citations.length === 0 && a.retrieved_sources.length > 0 && (
        <Section title="Retrieved context (the model did not cite these)" tone="gray">
          {a.retrieved_sources.map((c) => (
            <details key={c.chunk_id} className="rounded-lg border border-slate-200 border-l-4 border-l-slate-400 bg-slate-50 p-3 text-base">
              <summary className="cursor-pointer font-medium">{c.document_name} <span className="font-normal text-slate-700">· chunk {c.chunk_id} · similarity {c.similarity.toFixed(2)}</span></summary>
              <p className="mt-2 whitespace-pre-wrap leading-7 text-slate-800">{c.excerpt}</p>
            </details>
          ))}
        </Section>
      )}
      {a.tool_runs.length > 0 && (
        <Section title="Tool calls (search & database)" tone="green">
          {a.tool_runs.map((t, i) => (
            <details key={i} className={`rounded-lg border border-l-4 p-3 text-base ${t.ok ? "border-emerald-200 border-l-emerald-600 bg-emerald-50" : "border-red-200 border-l-red-600 bg-red-50"}`}>
              <summary className="cursor-pointer font-medium">{t.name} <span className="font-normal text-slate-700">· {t.ok ? "ok" : "failed"} · {t.duration_ms.toFixed(0)} ms</span></summary>
              <pre className="mt-2 overflow-x-auto rounded bg-white/70 p-2 text-sm leading-6">{JSON.stringify({ arguments: t.arguments, result: t.result }, null, 2)}</pre>
            </details>
          ))}
        </Section>
      )}
      <p className="text-sm text-slate-600">route: {a.route} · {(a.total_ms / 1000).toFixed(1)} s · request {a.request_id.slice(0, 8)}</p>
    </div>
  );
}
