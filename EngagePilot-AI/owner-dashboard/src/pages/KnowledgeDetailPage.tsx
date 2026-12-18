import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  Archive,
  ArrowLeft,
  BrainCircuit,
  FileText,
  RefreshCw,
  RotateCcw,
} from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { PageHeader } from "../components/ui/PageHeader";
import { formatDateTime, humanizeKey } from "../lib/format";
import { queryClient } from "../lib/queryClient";
import { knowledgeService } from "../services/knowledgeService";
import type { KnowledgeStatus } from "../types/knowledge";

const statusStyles: Record<KnowledgeStatus, string> = {
  pending: "border-amber-200 bg-amber-50 text-amber-700",
  processing: "border-indigo-200 bg-indigo-50 text-indigo-700",
  ready: "border-emerald-200 bg-emerald-50 text-emerald-700",
  failed: "border-rose-200 bg-rose-50 text-rose-700",
  archived: "border-slate-200 bg-slate-100 text-slate-600",
};

export function KnowledgeDetailPage() {
  const { documentId = "" } = useParams();
  const navigate = useNavigate();

  const documentQuery = useQuery({
    queryKey: ["knowledge-document", documentId],
    queryFn: () => knowledgeService.getDocument(documentId),
    enabled: Boolean(documentId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "pending" || status === "processing" ? 2500 : false;
    },
  });

  const chunksQuery = useQuery({
    queryKey: ["knowledge-chunks", documentId],
    queryFn: () => knowledgeService.listChunks(documentId),
    enabled: Boolean(documentId) && documentQuery.data?.status === "ready",
  });

  const processMutation = useMutation({
    mutationFn: () => knowledgeService.processDocument(documentId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["knowledge-document", documentId] });
    },
  });

  const archiveMutation = useMutation({
    mutationFn: () => knowledgeService.archiveDocument(documentId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["knowledge-documents"] });
      navigate("/knowledge");
    },
  });

  if (documentQuery.isLoading) {
    return <div className="rounded-3xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">Loading knowledge document…</div>;
  }

  if (documentQuery.isError || !documentQuery.data) {
    return <div className="rounded-3xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700"><AlertCircle className="mb-3 size-5" /> Knowledge document could not be loaded.</div>;
  }

  const document = documentQuery.data;
  const metadataEntries = Object.entries(document.document_metadata ?? {});

  return (
    <div>
      <Link to="/knowledge" className="mb-5 inline-flex items-center gap-2 text-sm font-semibold text-slate-500 hover:text-slate-900"><ArrowLeft className="size-4" /> Back to knowledge</Link>
      <PageHeader
        eyebrow="Knowledge document"
        title={document.title}
        description={`${humanizeKey(document.source_type)} · Version ${document.version} · Updated ${formatDateTime(document.updated_at)}`}
        action={<span className={`inline-flex rounded-full border px-3 py-1.5 text-xs font-semibold ${statusStyles[document.status]}`}>{humanizeKey(document.status)}</span>}
      />

      <div className="mt-6 grid gap-6 xl:grid-cols-[1fr_340px]">
        <div className="space-y-6">
          <section className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
            <div className="flex items-start justify-between gap-4">
              <div className="flex items-start gap-3">
                <span className="flex size-11 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600"><BrainCircuit className="size-5" /></span>
                <div><h2 className="text-sm font-semibold text-slate-950">Processing state</h2><p className="mt-1 text-xs text-slate-500">{document.chunk_count} chunks · {document.content_type}</p></div>
              </div>
              <button type="button" onClick={() => void documentQuery.refetch()} className="rounded-xl border border-slate-200 p-2 text-slate-500 hover:bg-slate-50"><RefreshCw className="size-4" /></button>
            </div>

            {document.processing_error ? <div className="mt-5 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700"><p className="font-semibold">Processing error</p><p className="mt-1 text-xs leading-5">{document.processing_error}</p></div> : null}

            <dl className="mt-6 grid gap-4 sm:grid-cols-2">
              <div className="rounded-2xl bg-slate-50 p-4"><dt className="text-xs uppercase tracking-wide text-slate-400">Processed</dt><dd className="mt-1 text-sm font-semibold text-slate-700">{formatDateTime(document.processed_at)}</dd></div>
              <div className="rounded-2xl bg-slate-50 p-4"><dt className="text-xs uppercase tracking-wide text-slate-400">Connected system</dt><dd className="mt-1 break-all text-sm font-semibold text-slate-700">{document.connected_system_id || "Organization-wide"}</dd></div>
              <div className="rounded-2xl bg-slate-50 p-4"><dt className="text-xs uppercase tracking-wide text-slate-400">Language</dt><dd className="mt-1 text-sm font-semibold text-slate-700">{document.language_code}</dd></div>
              <div className="rounded-2xl bg-slate-50 p-4"><dt className="text-xs uppercase tracking-wide text-slate-400">Original file</dt><dd className="mt-1 truncate text-sm font-semibold text-slate-700">{document.original_filename || "Not applicable"}</dd></div>
            </dl>
          </section>

          <section className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
            <div className="flex items-center gap-3"><FileText className="size-5 text-indigo-600" /><div><h2 className="text-sm font-semibold text-slate-950">Knowledge chunks</h2><p className="text-xs text-slate-500">Text available to semantic retrieval.</p></div></div>
            {document.status !== "ready" ? <p className="mt-5 rounded-2xl bg-slate-50 p-4 text-sm text-slate-500">Chunks become available when processing reaches Ready.</p> : chunksQuery.isLoading ? <p className="mt-5 text-sm text-slate-500">Loading chunks…</p> : chunksQuery.isError ? <p className="mt-5 text-sm text-rose-600">Chunks could not be loaded.</p> : (chunksQuery.data ?? []).length === 0 ? <p className="mt-5 text-sm text-slate-500">No chunks returned.</p> : <div className="mt-5 space-y-3">{(chunksQuery.data ?? []).map((chunk) => <article key={chunk.id} className="rounded-2xl border border-slate-200 bg-slate-50 p-4"><div className="flex items-center justify-between text-xs text-slate-400"><span>Chunk {chunk.chunk_index + 1}</span><span>{chunk.character_count} chars</span></div><p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-slate-700">{chunk.content}</p><div className="mt-3 text-[11px] text-slate-400">{chunk.embedding_provider || "No provider"} · {chunk.embedding_model || "No model"}</div></article>)}</div>}
          </section>
        </div>

        <aside className="space-y-4">
          <section className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm"><h2 className="text-sm font-semibold text-slate-950">Actions</h2><div className="mt-4 space-y-2"><button type="button" onClick={() => processMutation.mutate()} disabled={processMutation.isPending || document.status === "archived"} className="flex w-full items-center gap-2 rounded-2xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"><RotateCcw className="size-4" /> Reprocess embeddings</button><button type="button" onClick={() => { if (window.confirm(`Archive “${document.title}”?`)) archiveMutation.mutate(); }} disabled={archiveMutation.isPending || document.status === "archived"} className="flex w-full items-center gap-2 rounded-2xl border border-rose-200 px-4 py-3 text-sm font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-50"><Archive className="size-4" /> Archive document</button></div></section>
          <section className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm"><h2 className="text-sm font-semibold text-slate-950">Metadata</h2>{metadataEntries.length === 0 ? <p className="mt-3 text-xs text-slate-500">No metadata.</p> : <dl className="mt-4 space-y-3">{metadataEntries.map(([key, value]) => <div key={key}><dt className="text-[11px] font-medium uppercase tracking-wide text-slate-400">{humanizeKey(key)}</dt><dd className="mt-1 break-words text-xs text-slate-700">{typeof value === "string" ? value : JSON.stringify(value)}</dd></div>)}</dl>}</section>
        </aside>
      </div>
    </div>
  );
}
