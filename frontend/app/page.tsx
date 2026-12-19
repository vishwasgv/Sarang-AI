"use client";
import { useState } from "react";
import { api, Answer } from "@/lib/api";

type Turn = { question: string; answer?: Answer; error?: string };

export default function Assistant() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);

  async function send() {
    const question = text.trim();
    if (question.length < 3 || busy) return;
    setText("");
    setBusy(true);
    setTurns((t) => [...t, { question }]);
    try {
      const answer = await api<Answer>("/ask", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ question, history: turns.filter((x) => x.answer).slice(-3).map((x) => ({ question: x.question, answer: x.answer!.answer })) }) });
      setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, answer } : x)));
    } catch (e) {
      setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, error: String(e) } : x)));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      {turns.length === 0 && <p className="text-slate-500">Ask about your documents or stock, e.g. “Based on the inventory policy, is WID-100 below minimum stock and how much should be reordered?”</p>}
      {turns.map((t, i) => (
        <div key={i} className="space-y-3">
          <div className="ml-auto max-w-xl rounded-lg bg-slate-900 p-3 text-sm text-white">{t.question}</div>
          {!t.answer && !t.error && <p className="text-sm text-slate-500">Working… a local model can take a minute.</p>}
          {t.error && <p className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-700">{t.error}</p>}
          {t.answer && <AnswerCard a={t.answer} />}
        </div>
      ))}
      <div className="sticky bottom-0 flex gap-2 bg-slate-50 pt-2">
        <input value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === "Enter" && send()}
          placeholder="Ask a question…" className="flex-1 rounded border px-3 py-2" />
        <button onClick={send} disabled={busy} className="rounded bg-slate-900 px-4 py-2 text-white disabled:opacity-50">{busy ? "…" : "Ask"}</button>
      </div>
    </div>
  );
}

function AnswerCard({ a }: { a: Answer }) {
  return (
    <div className="space-y-3 rounded-lg border bg-white p-4">
      <p className="whitespace-pre-wrap text-sm">{a.answer || "No answer was produced."}</p>
      {a.plan.length > 0 && <p className="text-xs text-slate-500">Plan: {a.plan.join(" → ")}</p>}
      {a.verification.checked > 0 && (
        <p className={`text-xs ${a.verification.all_verified ? "text-emerald-700" : "text-amber-700"}`}>
          {a.verification.all_verified ? `✓ All ${a.verification.checked} numbers trace to the evidence` : `⚠ Numbers not found in the evidence: ${a.verification.unverified.join(", ")}`}
        </p>
      )}
      <p className="text-xs text-slate-400">route: {a.route} · {a.total_ms} ms · request {a.request_id.slice(0, 8)}</p>
      {a.invalid_citation_labels.length > 0 && <p className="text-xs text-red-600">Rejected unverifiable citation labels: {a.invalid_citation_labels.join(", ")}</p>}
      {a.citations.length > 0 && (
        <section>
          <h3 className="mb-1 text-xs font-semibold uppercase text-blue-700">Document evidence</h3>
          {a.citations.map((c) => (
            <details key={c.chunk_id} className="rounded border border-blue-100 bg-blue-50 p-2 text-sm">
              <summary className="cursor-pointer">{c.document_name}{c.page ? ` p.${c.page}` : ""} · chunk {c.chunk_id} · similarity {c.similarity.toFixed(2)}</summary>
              <p className="mt-2 whitespace-pre-wrap text-slate-700">{c.excerpt}</p>
            </details>
          ))}
        </section>
      )}
      {a.citations.length === 0 && a.retrieved_sources.length > 0 && (
        <section>
          <h3 className="mb-1 text-xs font-semibold uppercase text-slate-600">Retrieved context (the model did not cite these)</h3>
          {a.retrieved_sources.map((c) => (
            <details key={c.chunk_id} className="rounded border bg-slate-50 p-2 text-sm">
              <summary className="cursor-pointer">{c.document_name} · chunk {c.chunk_id} · similarity {c.similarity.toFixed(2)}</summary>
              <p className="mt-2 whitespace-pre-wrap text-slate-700">{c.excerpt}</p>
            </details>
          ))}
        </section>
      )}
      {a.tool_runs.length > 0 && (
        <section>
          <h3 className="mb-1 text-xs font-semibold uppercase text-emerald-700">Database / tool evidence</h3>
          {a.tool_runs.map((t, i) => (
            <details key={i} className="rounded border border-emerald-100 bg-emerald-50 p-2 text-sm">
              <summary className="cursor-pointer">{t.name} · {t.ok ? "ok" : "failed"} · {t.duration_ms.toFixed(0)} ms</summary>
              <pre className="mt-2 overflow-x-auto text-xs">{JSON.stringify({ arguments: t.arguments, result: t.result }, null, 2)}</pre>
            </details>
          ))}
        </section>
      )}
    </div>
  );
}
