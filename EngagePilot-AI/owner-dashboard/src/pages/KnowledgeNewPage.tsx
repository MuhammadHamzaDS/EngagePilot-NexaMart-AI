import { useQuery } from "@tanstack/react-query";
import { AlertCircle, ArrowLeft, FileUp, LoaderCircle, Save } from "lucide-react";
import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { PageHeader } from "../components/ui/PageHeader";
import { useOrganizationId } from "../hooks/useOrganizationId";
import { getApiErrorMessage } from "../lib/errors";
import { connectionService } from "../services/connectionService";
import { knowledgeService } from "../services/knowledgeService";

type Mode = "faq" | "manual_text" | "upload";

export function KnowledgeNewPage() {
  const organizationId = useOrganizationId();
  const navigate = useNavigate();
  const [mode, setMode] = useState<Mode>("faq");
  const [title, setTitle] = useState("");
  const [connectionId, setConnectionId] = useState("");
  const [languageCode, setLanguageCode] = useState("en");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [content, setContent] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const connectionsQuery = useQuery({
    queryKey: ["connections", organizationId],
    queryFn: () => connectionService.listConnections(organizationId!, { limit: 100, active_only: true }),
    enabled: Boolean(organizationId),
  });

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!organizationId || isSubmitting) return;

    setError("");
    setIsSubmitting(true);

    try {
      if (mode === "upload") {
        if (!file) throw new Error("Choose a file to upload.");
        const result = await knowledgeService.uploadDocument(organizationId, {
          file,
          connectedSystemId: connectionId || null,
          title: title || undefined,
          languageCode,
          metadata: { created_via: "owner_dashboard" },
        });
        navigate(`/knowledge/${result.document.id}`);
        return;
      }

      if (!title.trim()) throw new Error("Title is required.");

      const result = mode === "faq"
        ? await knowledgeService.createDocument(organizationId, {
            connected_system_id: connectionId || null,
            title: title.trim(),
            source_type: "faq",
            question: question.trim(),
            answer: answer.trim(),
            language_code: languageCode,
            document_metadata: { created_via: "owner_dashboard" },
          })
        : await knowledgeService.createDocument(organizationId, {
            connected_system_id: connectionId || null,
            title: title.trim(),
            source_type: "manual_text",
            content: content.trim(),
            language_code: languageCode,
            document_metadata: { created_via: "owner_dashboard" },
          });

      navigate(`/knowledge/${result.document.id}`);
    } catch (submitError) {
      setError(getApiErrorMessage(submitError, submitError instanceof Error ? submitError.message : "Knowledge could not be created."));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div>
      <Link to="/knowledge" className="mb-5 inline-flex items-center gap-2 text-sm font-semibold text-slate-500 hover:text-slate-900"><ArrowLeft className="size-4" /> Back to knowledge</Link>
      <PageHeader eyebrow="Knowledge ingestion" title="Add knowledge" description="Create an FAQ, add manual business text or upload a supported document for RAG processing." />

      <form onSubmit={submit} className="mt-6 grid gap-6 xl:grid-cols-[1fr_320px]">
        <section className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
          <div className="flex flex-wrap gap-2">
            {([
              ["faq", "FAQ"],
              ["manual_text", "Manual text"],
              ["upload", "Upload file"],
            ] as const).map(([value, label]) => (
              <button key={value} type="button" onClick={() => setMode(value)} className={`rounded-xl px-4 py-2 text-sm font-semibold ${mode === value ? "bg-slate-950 text-white" : "bg-slate-100 text-slate-600"}`}>{label}</button>
            ))}
          </div>

          <div className="mt-6 space-y-5">
            <label className="block"><span className="text-sm font-semibold text-slate-700">Title {mode === "upload" ? "(optional)" : ""}</span><input value={title} onChange={(e) => setTitle(e.target.value)} className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none focus:border-indigo-300 focus:bg-white focus:ring-4 focus:ring-indigo-50" placeholder={mode === "faq" ? "Return policy" : "Document title"} /></label>

            {mode === "faq" ? (
              <>
                <label className="block"><span className="text-sm font-semibold text-slate-700">Question</span><textarea value={question} onChange={(e) => setQuestion(e.target.value)} rows={3} required className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none focus:border-indigo-300 focus:bg-white focus:ring-4 focus:ring-indigo-50" placeholder="What is your return policy?" /></label>
                <label className="block"><span className="text-sm font-semibold text-slate-700">Answer</span><textarea value={answer} onChange={(e) => setAnswer(e.target.value)} rows={7} required className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none focus:border-indigo-300 focus:bg-white focus:ring-4 focus:ring-indigo-50" placeholder="Enter the approved business answer…" /></label>
              </>
            ) : mode === "manual_text" ? (
              <label className="block"><span className="text-sm font-semibold text-slate-700">Content</span><textarea value={content} onChange={(e) => setContent(e.target.value)} rows={12} required className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none focus:border-indigo-300 focus:bg-white focus:ring-4 focus:ring-indigo-50" placeholder="Paste business policies, product guidance or operational information…" /></label>
            ) : (
              <label className="block rounded-3xl border-2 border-dashed border-slate-200 bg-slate-50 p-8 text-center transition hover:border-indigo-300">
                <FileUp className="mx-auto size-9 text-indigo-500" />
                <span className="mt-3 block text-sm font-semibold text-slate-800">Choose TXT, Markdown, PDF or DOCX</span>
                <span className="mt-1 block text-xs text-slate-500">The backend extracts, chunks and embeds it asynchronously.</span>
                <input type="file" required accept=".txt,.md,.markdown,.pdf,.docx" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="mt-4 block w-full text-sm text-slate-500" />
                {file ? <span className="mt-3 block text-xs font-semibold text-indigo-600">{file.name}</span> : null}
              </label>
            )}
          </div>

          {error ? <div className="mt-5 flex items-center gap-2 rounded-2xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700"><AlertCircle className="size-4" /> {error}</div> : null}

          <button type="submit" disabled={isSubmitting || !organizationId} className="mt-6 inline-flex items-center gap-2 rounded-2xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-200 disabled:opacity-50">
            {isSubmitting ? <LoaderCircle className="size-4 animate-spin" /> : <Save className="size-4" />}
            {mode === "upload" ? "Upload & process" : "Create & process"}
          </button>
        </section>

        <aside className="space-y-4">
          <section className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold text-slate-950">Scope</h2>
            <label className="mt-4 block"><span className="text-xs font-medium uppercase tracking-wide text-slate-400">Connected system</span><select value={connectionId} onChange={(e) => setConnectionId(e.target.value)} className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"><option value="">Organization-wide</option>{(connectionsQuery.data?.items ?? []).map((connection) => <option key={connection.id} value={connection.id}>{connection.name}</option>)}</select></label>
            <label className="mt-4 block"><span className="text-xs font-medium uppercase tracking-wide text-slate-400">Language</span><input value={languageCode} onChange={(e) => setLanguageCode(e.target.value)} className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm" /></label>
          </section>
          <section className="rounded-3xl border border-indigo-100 bg-indigo-50 p-5 text-sm text-indigo-800"><p className="font-semibold">Background processing</p><p className="mt-2 text-xs leading-5 text-indigo-700">After creation, Celery chunks the document, Cohere creates embeddings and pgvector makes it available to the agent.</p></section>
        </aside>
      </form>
    </div>
  );
}
