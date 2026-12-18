import { useQueries, useQuery } from "@tanstack/react-query";
import {
  Activity,
  Bot,
  ArrowUpRight,
  BrainCircuit,
  Cable,
  MessagesSquare,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Link } from "react-router-dom";

import { PageHeader } from "../components/ui/PageHeader";
import { useOrganizationId } from "../hooks/useOrganizationId";
import { formatDateTime } from "../lib/format";
import { connectionService } from "../services/connectionService";
import { conversationService } from "../services/conversationService";
import { knowledgeService } from "../services/knowledgeService";

export function DashboardPage() {
  const organizationId = useOrganizationId();

  const connectionsQuery = useQuery({
    queryKey: ["connections", organizationId],
    queryFn: () => connectionService.listConnections(organizationId!, { limit: 100, active_only: false }),
    enabled: Boolean(organizationId),
  });

  const conversationsQuery = useQuery({
    queryKey: ["conversations", organizationId, "dashboard"],
    queryFn: () => conversationService.listOrganizationConversations(organizationId!, { limit: 100 }),
    enabled: Boolean(organizationId),
  });

  const knowledgeQuery = useQuery({
    queryKey: ["knowledge-documents", organizationId, "dashboard"],
    queryFn: () => knowledgeService.listDocuments(organizationId!, { limit: 100, include_archived: false }),
    enabled: Boolean(organizationId),
  });

  const activeConnections = (connectionsQuery.data?.items ?? []).filter((connection) => connection.is_active);
  const capabilityQueries = useQueries({
    queries: activeConnections.map((connection) => ({
      queryKey: ["connection-capabilities", connection.id],
      queryFn: () => connectionService.listCapabilityPolicies(connection.id),
      enabled: Boolean(connection.id),
      staleTime: 30_000,
    })),
  });

  const enabledCapabilities = capabilityQueries.reduce(
    (total, query) => total + (query.data?.items ?? []).filter((policy) => policy.is_enabled).length,
    0,
  );
  const readyKnowledge = (knowledgeQuery.data ?? []).filter((document) => document.status === "ready").length;
  const recentConversations = [...(conversationsQuery.data ?? [])]
    .sort((a, b) => new Date(b.last_message_at).getTime() - new Date(a.last_message_at).getTime())
    .slice(0, 5);

  const metrics = [
    { label: "Connected systems", value: activeConnections.filter((connection) => connection.status === "connected").length, description: `${activeConnections.length} active connections`, icon: Cable, href: "/connections" },
    { label: "Enabled capabilities", value: enabledCapabilities, description: "Across active connected systems", icon: ShieldCheck, href: "/capabilities" },
    { label: "Ready knowledge", value: readyKnowledge, description: `${knowledgeQuery.data?.length ?? 0} loaded documents`, icon: BrainCircuit, href: "/knowledge" },
    { label: "Recent conversations", value: conversationsQuery.data?.length ?? 0, description: "Up to the latest 100 sessions", icon: MessagesSquare, href: "/conversations" },
  ];

  return (
    <div>
      <PageHeader eyebrow="Command center" title="Business operations overview" description="Live visibility into connected systems, agent permissions, knowledge readiness and customer conversations." />

      <div className="mt-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {metrics.map(({ label, value, description, icon: Icon, href }) => (
          <Link key={label} to={href} className="group rounded-3xl border border-slate-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-lg hover:shadow-slate-200/60">
            <div className="flex items-start justify-between"><div className="flex size-11 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600"><Icon className="size-5" /></div><ArrowUpRight className="size-4 text-slate-300 transition group-hover:text-indigo-500" /></div>
            <p className="mt-6 text-3xl font-semibold tracking-tight text-slate-950">{value}</p>
            <h2 className="mt-2 text-sm font-semibold text-slate-900">{label}</h2>
            <p className="mt-1 text-xs leading-5 text-slate-500">{description}</p>
          </Link>
        ))}
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
        <section className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
          <div className="flex items-center justify-between"><div className="flex items-center gap-3"><span className="flex size-10 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600"><MessagesSquare className="size-5" /></span><div><h2 className="text-sm font-semibold text-slate-950">Recent conversations</h2><p className="text-xs text-slate-500">Latest customer and owner activity</p></div></div><Link to="/conversations" className="text-xs font-semibold text-indigo-600">View all</Link></div>
          <div className="mt-5 divide-y divide-slate-100">
            {conversationsQuery.isLoading ? <p className="py-6 text-sm text-slate-500">Loading conversations…</p> : recentConversations.length === 0 ? <p className="py-6 text-sm text-slate-500">No conversations yet.</p> : recentConversations.map((conversation) => <Link key={conversation.id} to={`/conversations/${conversation.id}`} className="flex items-center justify-between gap-4 py-4"><div className="min-w-0"><p className="truncate text-sm font-semibold text-slate-800">{conversation.title || conversation.external_customer_id || "Untitled conversation"}</p><p className="mt-1 text-xs text-slate-400">{conversation.external_customer_id || "Owner / internal"}</p></div><div className="shrink-0 text-right"><span className={`rounded-full px-2 py-1 text-[11px] font-semibold ${conversation.status === "active" ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-600"}`}>{conversation.status}</span><p className="mt-1 text-[11px] text-slate-400">{formatDateTime(conversation.last_message_at)}</p></div></Link>)}
          </div>
        </section>

        <section className="rounded-3xl border border-slate-200 bg-slate-950 p-6 text-white shadow-xl shadow-slate-200/60">
          <div className="flex items-center gap-3"><span className="flex size-11 items-center justify-center rounded-2xl bg-white/10 text-indigo-300"><Sparkles className="size-5" /></span><div><p className="text-sm font-semibold">EngagePilot agent engine</p><p className="text-xs text-slate-400">RAG + tools + controlled execution</p></div></div>
          <h2 className="mt-8 text-2xl font-semibold leading-tight">Core backend is live. The owner workspace now reads real operational data.</h2>
          <p className="mt-4 text-sm leading-6 text-slate-300">Connections, capabilities, knowledge and conversations are wired through the authenticated API client. Owner actions are handled from a single Agent Chat workspace.</p>
          <div className="mt-8 grid grid-cols-2 gap-3 text-xs"><div className="rounded-2xl bg-white/5 p-4"><Activity className="size-4 text-emerald-300" /><p className="mt-3 font-semibold">Live APIs</p><p className="mt-1 text-slate-400">JWT-protected data</p></div><div className="rounded-2xl bg-white/5 p-4"><BrainCircuit className="size-4 text-indigo-300" /><p className="mt-3 font-semibold">RAG ready</p><p className="mt-1 text-slate-400">Knowledge status visible</p></div></div>
          <Link to="/agent-chat" className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-white px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-indigo-50"><Bot className="size-4" /> Open Agent Chat</Link>
        </section>
      </div>
    </div>
  );
}
