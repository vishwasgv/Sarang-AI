"use client";
import { useCallback, useEffect, useState } from "react";
import { api, Doc } from "@/lib/api";

export default function Knowledge() {
  const [docs, setDocs] = useState<Doc[]>([]);
  const [msg, setMsg] = useState("");
  const load = useCallback(() => api<Doc[]>("/documents").then(setDocs).catch((e) => setMsg(String(e))), []);
  useEffect(() => { load(); }, [load]);

  async function upload(file: File | undefined) {
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    try { await api("/documents", { method: "POST", body: form }); setMsg(`Uploaded ${file.name}`); } catch (e) { setMsg(String(e)); }
    load();
  }
  async function act(id: number, kind: "reindex" | "delete") {
    try {
      await api(kind === "delete" ? `/documents/${id}` : `/documents/${id}/reindex`, { method: kind === "delete" ? "DELETE" : "POST" });
      setMsg("");
    } catch (e) { setMsg(String(e)); }
    load();
  }

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold">Knowledge Base</h1>
      <input type="file" accept=".pdf,.txt,.md" onChange={(e) => upload(e.target.files?.[0])} />
      {msg && <p className="rounded bg-amber-50 p-2 text-sm text-amber-800">{msg}</p>}
      <table className="w-full text-left text-sm">
        <thead><tr className="border-b text-slate-500"><th>Name</th><th>Status</th><th>Chunks</th><th>Error</th><th /></tr></thead>
        <tbody>
          {docs.map((d) => (
            <tr key={d.id} className="border-b">
              <td className="py-2">{d.name}</td>
              <td className={d.status === "failed" ? "text-red-600" : ""}>{d.status}</td>
              <td>{d.chunks}</td><td className="text-red-600">{d.error}</td>
              <td className="space-x-3 text-right">
                <button className="text-blue-700" onClick={() => act(d.id, "reindex")}>Re-index</button>
                <button className="text-red-700" onClick={() => act(d.id, "delete")}>Delete</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {docs.length === 0 && <p className="text-sm text-slate-500">No documents yet.</p>}
    </div>
  );
}
