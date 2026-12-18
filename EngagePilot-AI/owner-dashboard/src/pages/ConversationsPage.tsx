import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowUpRight,
  MessageCircleMore,
  RefreshCw,
  Search,
  UserRound,
} from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { PageHeader } from "../components/ui/PageHeader";
import { useOrganizationId } from "../hooks/useOrganizationId";
import { formatDateTime, humanizeKey } from "../lib/format";
import { conversationService } from "../services/conversationService";
import type { ConversationStatus } from "../types/conversations";

const statusFilters: Array<{ label: string; value: "all" | ConversationStatus }> = [
  { label: "All", value: "all" },
  { label: "Active", value: "active" },
  { label: "Closed", value: "closed" },
  { label: "Archived", value: "archived" },
];

const statusStyles: Record<ConversationStatus, string> = {
  active: "border-emerald-200 bg-emerald-50 text-emerald-700",
  closed: "border-slate-200 bg-slate-100 text-slate-600",
  archived: "border-amber-200 bg-amber-50 text-amber-700",
};

export function ConversationsPage() {
  const organizationId = useOrganizationId();
  const [statusFilter, setStatusFilter] = useState<"all" | ConversationStatus>("all");
  const [search, setSearch] = useState("");

  const conversationsQuery = useQuery({
    queryKey: ["conversations", organizationId, statusFilter],
    queryFn: () =>
      conversationService.listOrganizationConversations(organizationId!, {
        status: statusFilter === "all" ? undefined : statusFilter,
        limit: 100,
      }),
    enabled: Boolean(organizationId),
  });

  const filteredConversations = useMemo(() => {
    const normalizedSearch = search.trim().toLowerCase();

    if (!normalizedSearch) {
      return conversationsQuery.data ?? [];
    }

    return (conversationsQuery.data ?? []).filter((conversation) =>
      [
        conversation.title ?? "",
        conversation.external_customer_id ?? "",
        conversation.id,
        conversation.channel,
      ].some((value) => value.toLowerCase().includes(normalizedSearch)),
    );
  }, [conversationsQuery.data, search]);

  return (
    <div>
      <PageHeader
        eyebrow="Customer activity"
        title="Conversations"
        description="Review customer and owner conversations routed through general, RAG and tool workflows."
        action={
          <button
            type="button"
            onClick={() => void conversationsQuery.refetch()}
            className="inline-flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 shadow-sm transition hover:border-slate-300 hover:bg-slate-50"
          >
            <RefreshCw className="size-4" />
            Refresh
          </button>
        }
      />

      <div className="mt-6 flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-4 shadow-sm lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap gap-2">
          {statusFilters.map((filter) => (
            <button
              key={filter.value}
              type="button"
              onClick={() => setStatusFilter(filter.value)}
              className={`rounded-xl px-3.5 py-2 text-sm font-semibold transition ${
                statusFilter === filter.value
                  ? "bg-slate-950 text-white"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              {filter.label}
            </button>
          ))}
        </div>

        <label className="relative block w-full lg:max-w-sm">
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400" />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search title, customer or ID"
            className="w-full rounded-2xl border border-slate-200 bg-slate-50 py-2.5 pl-10 pr-3 text-sm outline-none transition focus:border-indigo-300 focus:bg-white focus:ring-4 focus:ring-indigo-50"
          />
        </label>
      </div>

      {conversationsQuery.isLoading ? (
        <div className="mt-6 rounded-3xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading conversations…
        </div>
      ) : conversationsQuery.isError ? (
        <div className="mt-6 flex items-center gap-3 rounded-3xl border border-rose-200 bg-rose-50 p-5 text-sm text-rose-700">
          <AlertCircle className="size-5 shrink-0" />
          Conversations could not be loaded. Refresh and try again.
        </div>
      ) : filteredConversations.length === 0 ? (
        <div className="mt-6 rounded-3xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <MessageCircleMore className="mx-auto size-9 text-slate-300" />
          <h2 className="mt-4 text-base font-semibold text-slate-900">No conversations found</h2>
          <p className="mt-1 text-sm text-slate-500">New customer and owner sessions will appear here.</p>
        </div>
      ) : (
        <div className="mt-6 grid gap-4 xl:grid-cols-2">
          {filteredConversations.map((conversation) => (
            <Link
              key={conversation.id}
              to={`/conversations/${conversation.id}`}
              className="group rounded-3xl border border-slate-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-lg hover:shadow-slate-200/60"
            >
              <div className="flex items-start justify-between gap-4">
                <div className="flex min-w-0 items-start gap-3">
                  <span className="flex size-11 shrink-0 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
                    <UserRound className="size-5" />
                  </span>
                  <div className="min-w-0">
                    <h2 className="truncate text-sm font-semibold text-slate-950">
                      {conversation.title || conversation.external_customer_id || "Untitled conversation"}
                    </h2>
                    <p className="mt-1 truncate text-xs text-slate-500">
                      {conversation.external_customer_id || "Owner / internal session"}
                    </p>
                  </div>
                </div>
                <span className={`rounded-full border px-2.5 py-1 text-xs font-semibold ${statusStyles[conversation.status]}`}>
                  {humanizeKey(conversation.status)}
                </span>
              </div>

              <div className="mt-5 grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-2xl bg-slate-50 p-3">
                  <p className="font-medium uppercase tracking-wide text-slate-400">Channel</p>
                  <p className="mt-1 font-semibold text-slate-700">{humanizeKey(conversation.channel)}</p>
                </div>
                <div className="rounded-2xl bg-slate-50 p-3">
                  <p className="font-medium uppercase tracking-wide text-slate-400">Language</p>
                  <p className="mt-1 font-semibold text-slate-700">{conversation.preferred_language}</p>
                </div>
              </div>

              <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-4">
                <p className="text-xs text-slate-400">Last activity {formatDateTime(conversation.last_message_at)}</p>
                <span className="inline-flex items-center gap-1 text-sm font-semibold text-indigo-600">
                  Open
                  <ArrowUpRight className="size-4 transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
