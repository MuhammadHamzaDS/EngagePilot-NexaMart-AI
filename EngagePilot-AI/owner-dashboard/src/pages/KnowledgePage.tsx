import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  Archive,
  ArrowUpRight,
  BrainCircuit,
  FileText,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
} from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { PageHeader } from "../components/ui/PageHeader";
import { useOrganizationId } from "../hooks/useOrganizationId";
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

export function KnowledgePage() {
  const organizationId = useOrganizationId();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | KnowledgeStatus>("all");
  const [includeArchived, setIncludeArchived] = useState(false);

  const documentsQuery = useQuery({
    queryKey: ["knowledge-documents", organizationId, statusFilter, includeArchived],
    queryFn: () => knowledgeService.listDocuments(organizationId!, {
      status: statusFilter === "all" ? undefined : statusFilter,
      include_archived: includeArchived,
      limit: 100,
    }),
    enabled: Boolean(organizationId),
  });

  const processMutation = useMutation({
    mutationFn: (documentId: string) => knowledgeService.processDocument(documentId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["knowledge-documents"] });
    },
  });

  const archiveMutation = useMutation({
    mutationFn: (documentId: string) => knowledgeService.archiveDocument(documentId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["knowledge-documents"] });
    },
  });

  const filteredDocuments = useMemo(() => {
    const normalizedSearch = search.trim().toLowerCase();
    if (!normalizedSearch) return documentsQuery.data ?? [];

    return (documentsQuery.data ?? []).filter((document) =>
      [document.title, document.source_type, document.original_filename ?? "", document.id].some((value) =>
        value.toLowerCase().includes(normalizedSearch),
      ),
    );
  }, [documentsQuery.data, search]);

  const readyCount = (documentsQuery.data ?? []).filter((document) => document.status === "ready").length;
  const processingCount = (documentsQuery.data ?? []).filter((document) => ["pending", "processing"].includes(document.status)).length;
  const failedCount = (documentsQuery.data ?? []).filter((document) => document.status === "failed").length;

  return (
    <div>
      <PageHeader
        eyebrow="Grounded AI answers"
        title="Knowledge base"
        description="Manage manuals, FAQs and uploaded documents processed by Celery, Cohere embeddings and pgvector."
        action={
          <Link to="/knowledge/new" className="inline-flex items-center gap-2 rounded-2xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-lg shadow-indigo-200 transition hover:bg-indigo-700">
            <Plus className="size-4" /> Add knowledge
          </Link>
        }
      />

      <div className="mt-6 grid gap-4 sm:grid-cols-3">
        {[
          ["Ready", readyCount, "text-emerald-700 bg-emerald-50"],
          ["Processing", processingCount, "text-indigo-700 bg-indigo-50"],
          ["Failed", failedCount, "text-rose-700 bg-rose-50"],
        ].map(([label, value, style]) => (
          <div key={String(label)} className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
            <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${style}`}>{label}</span>
            <p className="mt-4 text-3xl font-semibold text-slate-950">{value}</p>
          </div>
        ))}
      </div>

      <div className="mt-6 flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-4 shadow-sm xl:flex-row xl:items-center xl:justify-between">
        <div className="flex flex-wrap gap-2">
          {(["all", "ready", "processing", "pending", "failed"] as const).map((value) => (
            <button
              key={value}
              type="button"
              onClick={() => setStatusFilter(value)}
              className={`rounded-xl px-3 py-2 text-sm font-semibold transition ${statusFilter === value ? "bg-slate-950 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}
            >
              {humanizeKey(value)}
            </button>
          ))}
          <label className="ml-1 inline-flex items-center gap-2 rounded-xl bg-slate-50 px-3 py-2 text-sm font-medium text-slate-600">
            <input type="checkbox" checked={includeArchived} onChange={(event) => setIncludeArchived(event.target.checked)} />
            Archived
          </label>
        </div>

        <div className="flex w-full gap-2 xl:max-w-md">
          <label className="relative block flex-1">
            <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400" />
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search knowledge" className="w-full rounded-2xl border border-slate-200 bg-slate-50 py-2.5 pl-10 pr-3 text-sm outline-none focus:border-indigo-300 focus:bg-white focus:ring-4 focus:ring-indigo-50" />
          </label>
          <button type="button" onClick={() => void documentsQuery.refetch()} className="rounded-2xl border border-slate-200 bg-white p-3 text-slate-600 hover:bg-slate-50" aria-label="Refresh knowledge">
            <RefreshCw className="size-4" />
          </button>
        </div>
      </div>

      {documentsQuery.isLoading ? (
        <div className="mt-6 rounded-3xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">Loading knowledge documents…</div>
      ) : documentsQuery.isError ? (
        <div className="mt-6 flex items-center gap-3 rounded-3xl border border-rose-200 bg-rose-50 p-5 text-sm text-rose-700"><AlertCircle className="size-5" /> Knowledge documents could not be loaded.</div>
      ) : filteredDocuments.length === 0 ? (
        <div className="mt-6 rounded-3xl border border-dashed border-slate-300 bg-white p-10 text-center"><BrainCircuit className="mx-auto size-9 text-slate-300" /><h2 className="mt-4 font-semibold text-slate-900">No knowledge documents found</h2><p className="mt-1 text-sm text-slate-500">Add an FAQ, manual text or upload a business document.</p></div>
      ) : (
        <div className="mt-6 overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
          <div className="divide-y divide-slate-100">
            {filteredDocuments.map((document) => (
              <div key={document.id} className="flex flex-col gap-4 p-5 lg:flex-row lg:items-center lg:justify-between">
                <div className="flex min-w-0 items-start gap-3">
                  <span className="flex size-11 shrink-0 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600"><FileText className="size-5" /></span>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link to={`/knowledge/${document.id}`} className="truncate text-sm font-semibold text-slate-950 hover:text-indigo-600">{document.title}</Link>
                      <span className={`rounded-full border px-2.5 py-1 text-[11px] font-semibold ${statusStyles[document.status]}`}>{humanizeKey(document.status)}</span>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">{humanizeKey(document.source_type)} · {document.chunk_count} chunks · Updated {formatDateTime(document.updated_at)}</p>
                    {document.processing_error ? <p className="mt-2 text-xs font-medium text-rose-600">{document.processing_error}</p> : null}
                  </div>
                </div>

                <div className="flex items-center gap-2 self-end lg:self-auto">
                  {document.status === "failed" ? (
                    <button type="button" disabled={processMutation.isPending} onClick={() => processMutation.mutate(document.id)} className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"><RotateCcw className="size-3.5" /> Reprocess</button>
                  ) : null}
                  {document.status !== "archived" ? (
                    <button
                      type="button"
                      disabled={archiveMutation.isPending}
                      onClick={() => {
                        if (window.confirm(`Archive “${document.title}”?`)) archiveMutation.mutate(document.id);
                      }}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-700"
                    >
                      <Archive className="size-3.5" /> Archive
                    </button>
                  ) : null}
                  <Link to={`/knowledge/${document.id}`} className="inline-flex items-center gap-1.5 rounded-xl bg-slate-950 px-3 py-2 text-xs font-semibold text-white">Open <ArrowUpRight className="size-3.5" /></Link>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
