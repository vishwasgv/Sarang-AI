"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, Doc } from "@/lib/api";

const badge: Record<string, string> = {
  indexed: "bg-emerald-100 text-emerald-900", processing: "bg-brand-100 text-brand-900", pending: "bg-slate-100 text-slate-700", failed: "bg-red-100 text-red-900",
};

export default function Knowledge() {
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ kind: "ok" | "err"; text: string } | null>(null);
  const [confirm, setConfirm] = useState<number | null>(null);
  const [drag, setDrag] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const load = useCallback(() => api<Doc[]>("/documents").then((d) => { setDocs(d); setLoadError(null); }).catch((e) => setLoadError(e instanceof Error ? e.message : String(e))), []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!docs?.some((d) => d.status === "processing" || d.status === "pending")) return;
    const t = setInterval(load, 2000);
    return () => clearInterval(t);
  }, [docs, load]);

  async function upload(files: FileList | null) {
    if (!files?.length) return;
    for (const file of Array.from(files)) {
      const form = new FormData();
      form.append("file", file);
      try { await api("/documents", { method: "POST", body: form }); setMsg({ kind: "ok", text: `Uploaded ${file.name}. Indexing…` }); }
      catch (e) { setMsg({ kind: "err", text: `${file.name}: ${e instanceof Error ? e.message : String(e)}` }); }
    }
    if (input.current) input.current.value = "";
    load();
  }
  async function act(id: number, kind: "reindex" | "delete") {
    setConfirm(null);
    try { await api(kind === "delete" ? `/documents/${id}` : `/documents/${id}/reindex`, { method: kind === "delete" ? "DELETE" : "POST" }); setMsg({ kind: "ok", text: kind === "delete" ? "Document deleted." : "Re-indexing…" }); }
    catch (e) { setMsg({ kind: "err", text: e instanceof Error ? e.message : String(e) }); }
    load();
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight text-brand-950">Knowledge Base</h1>
        <p className="mt-1 text-lg text-slate-700">Upload PDF, Markdown or text files. They are split into chunks, embedded and searchable within seconds.</p>
      </div>
      <label onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files); }}
        className={`flex cursor-pointer flex-col items-center gap-2 rounded-2xl border-2 border-dashed p-10 text-center transition focus-within:outline focus-within:outline-[3px] focus-within:outline-brand-500 ${drag ? "border-brand-500 bg-brand-100" : "border-brand-300 bg-brand-50 hover:border-brand-500 hover:bg-brand-100"}`}>
        <span className="flex h-12 w-12 items-center justify-center rounded-full bg-brand-500 text-brand-950" aria-hidden><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M12 16V4M6 10l6-6 6 6M5 20h14" /></svg></span>
        <span className="text-lg font-semibold text-brand-950">Drop files here or click to choose</span>
        <span className="text-sm text-slate-700">PDF, Markdown or text · up to 10 MB each</span>
        <input ref={input} type="file" multiple accept=".pdf,.txt,.md" className="sr-only" onChange={(e) => upload(e.target.files)} aria-label="Upload documents" />
      </label>
      <div role="status" aria-live="polite">
        {msg && <p className={`rounded-lg p-4 text-base font-medium ${msg.kind === "ok" ? "bg-emerald-50 text-emerald-900" : "bg-red-50 text-red-900"}`}>{msg.text}</p>}
      </div>
      {loadError ? (
        <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-6 text-base text-red-900">
          <p className="text-lg font-semibold">Could not load your documents.</p>
          <p className="mt-1">{loadError}</p>
          <button onClick={load} className="mt-3 rounded-md bg-red-700 px-3 py-1.5 text-white">Retry</button>
        </div>
      ) : docs === null ? <p className="text-base text-slate-700">Loading documents…</p> : docs.length === 0 ? (
        <p className="rounded-2xl border border-brand-200 bg-white p-8 text-center text-base text-slate-700 shadow-card">No documents yet. Upload one above to start asking questions about it.</p>
      ) : (
        <div className="overflow-x-auto rounded-2xl border border-brand-200 bg-white shadow-card">
          <table className="w-full text-left text-base">
            <thead className="bg-brand-50 text-xs font-bold uppercase tracking-wider text-brand-900"><tr><th className="p-3">Name</th><th>Status</th><th>Chunks</th><th>Details</th><th /></tr></thead>
            <tbody>
              {docs.map((d) => (
                <tr key={d.id} className="border-t border-brand-100 hover:bg-brand-50/50">
                  <td className="p-3 font-medium">{d.name}</td>
                  <td><span className={`rounded-full px-2.5 py-1 text-xs font-bold ${badge[d.status] ?? badge.pending}`}>{d.status}</span></td>
                  <td>{d.chunks}</td>
                  <td className="max-w-xs text-sm text-red-800">{d.error}</td>
                  <td className="space-x-2 whitespace-nowrap p-3 text-right">
                    <button className="rounded-md px-3 py-1.5 text-sm font-semibold text-brand-800 hover:bg-brand-100" onClick={() => act(d.id, "reindex")}>Re-index</button>
                    {confirm === d.id ? (
                      <>
                        <button className="rounded-md bg-red-700 px-3 py-1.5 text-sm font-semibold text-white" onClick={() => act(d.id, "delete")}>Confirm delete</button>
                        <button className="rounded-md px-3 py-1.5 text-sm font-semibold text-slate-700 hover:bg-slate-100" onClick={() => setConfirm(null)}>Cancel</button>
                      </>
                    ) : <button className="rounded-md px-3 py-1.5 text-sm font-semibold text-red-800 hover:bg-red-50" onClick={() => setConfirm(d.id)}>Delete</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
