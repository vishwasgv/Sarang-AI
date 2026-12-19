"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, Doc } from "@/lib/api";

const badge: Record<string, string> = {
  indexed: "bg-emerald-100 text-emerald-800", processing: "bg-blue-100 text-blue-800", pending: "bg-slate-100 text-slate-700", failed: "bg-red-100 text-red-800",
};

export default function Knowledge() {
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [msg, setMsg] = useState<{ kind: "ok" | "err"; text: string } | null>(null);
  const [confirm, setConfirm] = useState<number | null>(null);
  const [drag, setDrag] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const load = useCallback(() => api<Doc[]>("/documents").then(setDocs).catch((e) => { setDocs([]); setMsg({ kind: "err", text: String(e) }); }), []);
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
      catch (e) { setMsg({ kind: "err", text: `${file.name}: ${String(e)}` }); }
    }
    if (input.current) input.current.value = "";
    load();
  }
  async function act(id: number, kind: "reindex" | "delete") {
    setConfirm(null);
    try { await api(kind === "delete" ? `/documents/${id}` : `/documents/${id}/reindex`, { method: kind === "delete" ? "DELETE" : "POST" }); setMsg({ kind: "ok", text: kind === "delete" ? "Document deleted." : "Re-indexing…" }); }
    catch (e) { setMsg({ kind: "err", text: String(e) }); }
    load();
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Knowledge Base</h1>
        <p className="text-sm text-slate-600">Upload PDF, Markdown or text files. They are split into chunks, embedded and searchable within seconds.</p>
      </div>
      <label onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files); }}
        className={`flex cursor-pointer flex-col items-center gap-1 rounded-lg border-2 border-dashed p-8 text-center focus-within:outline focus-within:outline-2 focus-within:outline-blue-600 ${drag ? "border-blue-500 bg-blue-50" : "border-slate-300 bg-white hover:border-slate-400"}`}>
        <span className="text-sm font-medium">Drop files here or click to choose</span>
        <span className="text-xs text-slate-500">.pdf, .md, .txt · up to 10 MB</span>
        <input ref={input} type="file" multiple accept=".pdf,.txt,.md" className="sr-only" onChange={(e) => upload(e.target.files)} aria-label="Upload documents" />
      </label>
      <div role="status" aria-live="polite">
        {msg && <p className={`rounded-md p-3 text-sm ${msg.kind === "ok" ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-800"}`}>{msg.text}</p>}
      </div>
      {docs === null ? <p className="text-sm text-slate-500">Loading documents…</p> : docs.length === 0 ? (
        <p className="rounded-lg border bg-white p-6 text-center text-sm text-slate-600">No documents yet. Upload one above to start asking questions about it.</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border bg-white">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-600"><tr><th className="p-3">Name</th><th>Status</th><th>Chunks</th><th>Details</th><th /></tr></thead>
            <tbody>
              {docs.map((d) => (
                <tr key={d.id} className="border-t">
                  <td className="p-3 font-medium">{d.name}</td>
                  <td><span className={`rounded-full px-2 py-0.5 text-xs font-medium ${badge[d.status] ?? badge.pending}`}>{d.status}</span></td>
                  <td>{d.chunks}</td>
                  <td className="max-w-xs text-xs text-red-700">{d.error}</td>
                  <td className="space-x-2 whitespace-nowrap p-3 text-right">
                    <button className="rounded px-2 py-1 text-blue-700 hover:bg-blue-50" onClick={() => act(d.id, "reindex")}>Re-index</button>
                    {confirm === d.id ? (
                      <>
                        <button className="rounded bg-red-700 px-2 py-1 text-white" onClick={() => act(d.id, "delete")}>Confirm delete</button>
                        <button className="rounded px-2 py-1 text-slate-600 hover:bg-slate-100" onClick={() => setConfirm(null)}>Cancel</button>
                      </>
                    ) : <button className="rounded px-2 py-1 text-red-700 hover:bg-red-50" onClick={() => setConfirm(d.id)}>Delete</button>}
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
