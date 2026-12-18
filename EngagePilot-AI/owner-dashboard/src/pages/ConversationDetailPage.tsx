import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowLeft,
  Bot,
  Check,
  CheckCircle2,
  LoaderCircle,
  RefreshCw,
  Send,
  UserRound,
  X,
} from "lucide-react";
import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useParams } from "react-router-dom";

import { PageHeader } from "../components/ui/PageHeader";
import { getApiErrorMessage } from "../lib/errors";
import { formatDateTime, humanizeKey } from "../lib/format";
import { queryClient } from "../lib/queryClient";
import { conversationService } from "../services/conversationService";
import type { ConversationMessage } from "../types/conversations";

function messageTypeLabel(message: ConversationMessage): string {
  if (
    message.message_type === "confirmation_request" ||
    message.message_type === "approval_request"
  ) {
    return "Confirmation request";
  }

  return humanizeKey(message.message_type);
}

function MessageBubble({ message }: { message: ConversationMessage }) {
  const isOwner = message.sender_type === "owner";
  const isAssistant = message.sender_type === "assistant";
  const route = typeof message.message_metadata.agent_route === "string"
    ? message.message_metadata.agent_route
    : null;
  const capability = typeof message.message_metadata.capability_key === "string"
    ? message.message_metadata.capability_key
    : null;

  return (
    <div className={`flex ${isOwner ? "justify-end" : "justify-start"}`}>
      <article
        className={`max-w-[88%] rounded-3xl px-4 py-3 shadow-sm sm:max-w-[76%] ${
          isOwner
            ? "bg-slate-950 text-white"
            : isAssistant
              ? "border border-indigo-100 bg-indigo-50 text-slate-800"
              : "border border-slate-200 bg-white text-slate-800"
        }`}
      >
        <div className="flex items-center gap-2 text-xs font-semibold opacity-70">
          {isAssistant ? <Bot className="size-3.5" /> : <UserRound className="size-3.5" />}
          {humanizeKey(message.sender_type)} · {messageTypeLabel(message)}
        </div>
        <p className="mt-2 whitespace-pre-wrap text-sm leading-6">{message.content}</p>
        {(route || capability) && (
          <div className="mt-3 flex flex-wrap gap-2 text-[11px]">
            {route ? <span className="rounded-full bg-black/5 px-2 py-1">route: {route}</span> : null}
            {capability ? <span className="rounded-full bg-black/5 px-2 py-1">tool: {capability}</span> : null}
          </div>
        )}
        <p className="mt-2 text-[11px] opacity-55">{formatDateTime(message.created_at)}</p>
      </article>
    </div>
  );
}

export function ConversationDetailPage() {
  const { conversationId = "" } = useParams();
  const [message, setMessage] = useState("");
  const [sendError, setSendError] = useState("");

  const conversationQuery = useQuery({
    queryKey: ["conversation", conversationId],
    queryFn: () => conversationService.getConversation(conversationId),
    enabled: Boolean(conversationId),
  });

  const messagesQuery = useQuery({
    queryKey: ["conversation-messages", conversationId],
    queryFn: () => conversationService.listMessages(conversationId),
    enabled: Boolean(conversationId),
  });

  const sendMutation = useMutation({
    mutationFn: (content: string) => conversationService.sendOwnerChat(conversationId, content),
    onSuccess: async () => {
      setMessage("");
      setSendError("");
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["conversation-messages", conversationId] }),
        queryClient.invalidateQueries({ queryKey: ["conversation", conversationId] }),
        queryClient.invalidateQueries({ queryKey: ["conversations"] }),
      ]);
    },
    onError: (error) => {
      setSendError(getApiErrorMessage(error, "The message could not be processed."));
    },
  });

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    const content = message.trim();
    if (!content || sendMutation.isPending) return;
    sendMutation.mutate(content);
  };

  if (conversationQuery.isLoading) {
    return <div className="rounded-3xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">Loading conversation…</div>;
  }

  if (conversationQuery.isError || !conversationQuery.data) {
    return (
      <div className="rounded-3xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
        <AlertCircle className="mb-3 size-5" />
        Conversation could not be loaded.
      </div>
    );
  }

  const conversation = conversationQuery.data;
  const messages = messagesQuery.data ?? [];
  const latestMessage = messages.at(-1);
  const requiresOwnerConfirmation =
    latestMessage?.sender_type === "assistant" &&
    (latestMessage.message_type === "confirmation_request" ||
      latestMessage.message_type === "approval_request");

  const sendDecision = (decision: "confirm" | "cancel") => {
    if (sendMutation.isPending) return;
    sendMutation.mutate(decision === "confirm" ? "Yes, confirm" : "Cancel");
  };

  return (
    <div>
      <Link to="/conversations" className="mb-5 inline-flex items-center gap-2 text-sm font-semibold text-slate-500 hover:text-slate-900">
        <ArrowLeft className="size-4" /> Back to conversations
      </Link>

      <PageHeader
        eyebrow="Agent timeline"
        title={conversation.title || conversation.external_customer_id || "Conversation detail"}
        description={`Channel: ${humanizeKey(conversation.channel)} · Status: ${humanizeKey(conversation.status)} · Last activity ${formatDateTime(conversation.last_message_at)}`}
        action={
          <button
            type="button"
            onClick={() => void messagesQuery.refetch()}
            className="inline-flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 shadow-sm"
          >
            <RefreshCw className="size-4" /> Refresh
          </button>
        }
      />

      <div className="mt-6 grid gap-6 xl:grid-cols-[1fr_320px]">
        <section className="overflow-hidden rounded-3xl border border-slate-200 bg-slate-50 shadow-sm">
          <div className="max-h-[62vh] min-h-[420px] space-y-4 overflow-y-auto p-4 sm:p-6">
            {messagesQuery.isLoading ? (
              <p className="text-center text-sm text-slate-500">Loading messages…</p>
            ) : messagesQuery.isError ? (
              <p className="text-center text-sm text-rose-600">Messages could not be loaded.</p>
            ) : messages.length === 0 ? (
              <p className="text-center text-sm text-slate-500">No messages yet.</p>
            ) : (
              messages.map((item) => <MessageBubble key={item.id} message={item} />)
            )}
          </div>

          <form onSubmit={handleSubmit} className="border-t border-slate-200 bg-white p-4 sm:p-5">
            {requiresOwnerConfirmation ? (
              <div className="mb-4 rounded-2xl border border-amber-200 bg-amber-50 p-4">
                <p className="text-sm font-semibold text-amber-900">Confirm this sensitive action?</p>
                <p className="mt-1 text-xs leading-5 text-amber-700">The action above is prepared but will not change the store until you confirm.</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button type="button" disabled={sendMutation.isPending} onClick={() => sendDecision("confirm")} className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"><Check className="size-4" /> Confirm</button>
                  <button type="button" disabled={sendMutation.isPending} onClick={() => sendDecision("cancel")} className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"><X className="size-4" /> Cancel</button>
                </div>
              </div>
            ) : null}
            {sendError ? (
              <div className="mb-3 flex items-center gap-2 rounded-2xl bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
                <AlertCircle className="size-4 shrink-0" /> {sendError}
              </div>
            ) : null}
            <div className="flex gap-3">
              <textarea
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                placeholder="Ask the agent to inspect or change this store…"
                rows={2}
                className="min-h-14 flex-1 resize-none rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none transition focus:border-indigo-300 focus:bg-white focus:ring-4 focus:ring-indigo-50"
              />
              <button
                type="submit"
                disabled={!message.trim() || sendMutation.isPending}
                className="inline-flex min-w-14 items-center justify-center rounded-2xl bg-indigo-600 px-4 text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {sendMutation.isPending ? <LoaderCircle className="size-5 animate-spin" /> : <Send className="size-5" />}
              </button>
            </div>
          </form>
        </section>

        <aside className="space-y-4">
          <section className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold text-slate-950">Conversation context</h2>
            <dl className="mt-4 space-y-4 text-sm">
              <div><dt className="text-xs uppercase tracking-wide text-slate-400">Customer</dt><dd className="mt-1 break-all font-medium text-slate-700">{conversation.external_customer_id || "Owner / internal"}</dd></div>
              <div><dt className="text-xs uppercase tracking-wide text-slate-400">Connection</dt><dd className="mt-1 break-all font-medium text-slate-700">{conversation.connected_system_id}</dd></div>
              <div><dt className="text-xs uppercase tracking-wide text-slate-400">Language</dt><dd className="mt-1 font-medium text-slate-700">{conversation.preferred_language}</dd></div>
            </dl>
          </section>

          <section className="rounded-3xl border border-emerald-200 bg-emerald-50 p-5">
            <div className="flex items-start gap-3">
              <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-emerald-600" />
              <div>
                <h2 className="text-sm font-semibold text-emerald-900">Authenticated owner chat</h2>
                <p className="mt-1 text-xs leading-5 text-emerald-700">Messages from this composer use your dashboard JWT. Owner identity is derived by the backend, not from browser metadata.</p>
              </div>
            </div>
          </section>
        </aside>
      </div>
    </div>
  );
}
