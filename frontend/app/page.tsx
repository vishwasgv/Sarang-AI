"use client";
import { useEffect, useRef, useState } from "react";
import { api, Answer } from "@/lib/api";

type Turn = { question: string; answer?: Answer; error?: string };

const EXAMPLES = [
  "Based on the inventory policy document, is WID-100 below the minimum stock level and how many units must be reordered?",
  "Is there an inventory discrepancy for PAD-400?",
  "What is the inventory value of BOL-200?",
  "How many days do customers have to return products according to the returns policy document?",
];

export default function Assistant() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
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
      const answer = await api<Answer>("/ask", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ question, history }) });
      setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, answer } : x)));
    } catch (e) {
      setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, error: String(e) } : x)));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-[70vh] flex-col">
      <div className="flex-1 space-y-6">
        {turns.length === 0 && (
          <section className="space-y-4">
            <div>
              <h1 className="text-xl font-semibold">Ask about your business</h1>
              <p className="text-sm text-slate-600">Answers combine your documents with live records, and show the evidence behind every claim.</p>
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              {EXAMPLES.map((e) => (
                <button key={e} onClick={() => send(e)} className="rounded-lg border bg-white p-3 text-left text-sm text-slate-700 hover:border-blue-400 hover:bg-blue-50">{e}</button>
              ))}
            </div>
          </section>
        )}
        {turns.map((t, i) => (
          <div key={i} className="space-y-3">
            <div className="ml-auto w-fit max-w-xl rounded-lg bg-slate-900 p-3 text-sm text-white">{t.question}</div>
            {!t.answer && !t.error && (
              <p className="flex items-center gap-2 text-sm text-slate-600" role="status">
                <span className="h-3 w-3 animate-spin rounded-full border-2 border-slate-300 border-t-slate-700" />
                Gathering evidence… {elapsed}s (a local model can take up to a minute)
              </p>
            )}
            {t.error && <p role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">Could not get an answer. {t.error}</p>}
            {t.answer && <AnswerCard a={t.answer} />}
          </div>
        ))}
        <div ref={end} />
      </div>
      <form onSubmit={(e) => { e.preventDefault(); send(); }} className="sticky bottom-0 mt-6 flex gap-2 bg-slate-50 pb-2 pt-3">
        <label htmlFor="q" className="sr-only">Your question</label>
        <input id="q" value={text} onChange={(e) => setText(e.target.value)} maxLength={2000} placeholder="Ask a question…" autoComplete="off"
          className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600" />
        <button type="submit" disabled={busy || text.trim().length < 3} className="rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-medium text-white disabled:opacity-40">{busy ? "Working…" : "Ask"}</button>
        {turns.length > 0 && <button type="button" onClick={() => setTurns([])} disabled={busy} className="rounded-lg border px-3 text-sm text-slate-700 hover:bg-white disabled:opacity-40">Clear</button>}
      </form>
    </div>
  );
}

function AnswerCard({ a }: { a: Answer }) {
  return (
    <div className="space-y-3 rounded-lg border bg-white p-4 shadow-sm" aria-live="polite">
      <p className="whitespace-pre-wrap text-sm leading-relaxed">{a.answer || "The assistant returned no answer text."}</p>
      {a.verification.checked > 0 && (
        <p className={`text-xs font-medium ${a.verification.all_verified ? "text-emerald-700" : "text-amber-800"}`}>
          {a.verification.all_verified ? `✓ All ${a.verification.checked} numbers trace to the evidence` : `⚠ Numbers not found in the evidence: ${a.verification.unverified.join(", ")}`}
        </p>
      )}
      {a.invalid_citation_labels.length > 0 && <p className="text-xs text-red-700">Rejected unverifiable citation labels: {a.invalid_citation_labels.join(", ")}</p>}
      {a.plan.length > 0 && <p className="text-xs text-slate-600">Plan: {a.plan.join(" → ")}</p>}
      {a.citations.length > 0 && (
        <section>
          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-blue-800">Document evidence</h3>
          <div className="space-y-1">{a.citations.map((c) => (
            <details key={c.chunk_id} className="rounded border border-blue-100 bg-blue-50 p-2 text-sm">
              <summary className="cursor-pointer">{c.document_name}{c.page ? ` · page ${c.page}` : ""} · chunk {c.chunk_id} · similarity {c.similarity.toFixed(2)}</summary>
              <p className="mt-2 whitespace-pre-wrap text-slate-700">{c.excerpt}</p>
            </details>))}
          </div>
        </section>
      )}
      {a.citations.length === 0 && a.retrieved_sources.length > 0 && (
        <section>
          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-700">Retrieved context (the model did not cite these)</h3>
          <div className="space-y-1">{a.retrieved_sources.map((c) => (
            <details key={c.chunk_id} className="rounded border bg-slate-50 p-2 text-sm">
              <summary className="cursor-pointer">{c.document_name} · chunk {c.chunk_id} · similarity {c.similarity.toFixed(2)}</summary>
              <p className="mt-2 whitespace-pre-wrap text-slate-700">{c.excerpt}</p>
            </details>))}
          </div>
        </section>
      )}
      {a.tool_runs.length > 0 && (
        <section>
          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-emerald-800">Database evidence</h3>
          <div className="space-y-1">{a.tool_runs.map((t, i) => (
            <details key={i} className={`rounded border p-2 text-sm ${t.ok ? "border-emerald-100 bg-emerald-50" : "border-red-200 bg-red-50"}`}>
              <summary className="cursor-pointer">{t.name} · {t.ok ? "ok" : "failed"} · {t.duration_ms.toFixed(0)} ms</summary>
              <pre className="mt-2 overflow-x-auto text-xs">{JSON.stringify({ arguments: t.arguments, result: t.result }, null, 2)}</pre>
            </details>))}
          </div>
        </section>
      )}
      <p className="text-xs text-slate-500">route: {a.route} · {(a.total_ms / 1000).toFixed(1)} s · request {a.request_id.slice(0, 8)}</p>
    </div>
  );
}
