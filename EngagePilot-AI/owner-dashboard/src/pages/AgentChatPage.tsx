import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  Bot,
  Check,
  LoaderCircle,
  MessageCircleMore,
  Plus,
  RefreshCw,
  Send,
  ShieldCheck,
  Store,
  X,
} from "lucide-react";
import { useMemo, useState } from "react";
import type { FormEvent } from "react";

import { PageHeader } from "../components/ui/PageHeader";
import { useOrganizationId } from "../hooks/useOrganizationId";
import { getApiErrorMessage } from "../lib/errors";
import { formatDateTime, humanizeKey } from "../lib/format";
import { queryClient } from "../lib/queryClient";
import { connectionService } from "../services/connectionService";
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
        className={`max-w-[90%] rounded-3xl px-4 py-3 shadow-sm sm:max-w-[78%] ${
          isOwner
            ? "bg-slate-950 text-white"
            : isAssistant
              ? "border border-indigo-100 bg-indigo-50 text-slate-800"
              : "border border-slate-200 bg-white text-slate-800"
        }`}
      >
        <div className="flex items-center gap-2 text-xs font-semibold opacity-70">
          <Bot className="size-3.5" />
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

export function AgentChatPage() {
  const organizationId = useOrganizationId();
  const [selectedConnectionId, setSelectedConnectionId] = useState("");
  const [selectedConversationId, setSelectedConversationId] = useState("");
  const [message, setMessage] = useState("");
  const [actionError, setActionError] = useState("");

  const connectionsQuery = useQuery({
    queryKey: ["connections", organizationId, "agent-chat"],
    queryFn: () =>
      connectionService.listConnections(organizationId!, {
        limit: 100,
        active_only: true,
      }),
    enabled: Boolean(organizationId),
  });

  const conversationsQuery = useQuery({
    queryKey: ["conversations", organizationId, "owner-agent-chat"],
    queryFn: () =>
      conversationService.listOrganizationConversations(organizationId!, {
        status: "active",
        limit: 100,
      }),
    enabled: Boolean(organizationId),
  });

  const connections = useMemo(
    () =>
      (connectionsQuery.data?.items ?? []).filter(
        (connection) => connection.is_active && connection.status === "connected",
      ),
    [connectionsQuery.data?.items],
  );

  const effectiveConnectionId =
    selectedConnectionId &&
    connections.some((connection) => connection.id === selectedConnectionId)
      ? selectedConnectionId
      : connections[0]?.id ?? "";

  const ownerConversations = useMemo(
    () =>
      (conversationsQuery.data ?? [])
        .filter(
          (conversation) =>
            conversation.connected_system_id === effectiveConnectionId &&
            !conversation.external_customer_id,
        )
        .sort(
          (a, b) =>
            new Date(b.last_message_at).getTime() - new Date(a.last_message_at).getTime(),
        ),
    [conversationsQuery.data, effectiveConnectionId],
  );

  const effectiveConversationId =
    selectedConversationId &&
    ownerConversations.some((conversation) => conversation.id === selectedConversationId)
      ? selectedConversationId
      : ownerConversations[0]?.id ?? "";

  const selectedConnection = connections.find(
    (connection) => connection.id === effectiveConnectionId,
  );

  const messagesQuery = useQuery({
    queryKey: ["conversation-messages", effectiveConversationId],
    queryFn: () => conversationService.listMessages(effectiveConversationId),
    enabled: Boolean(effectiveConversationId),
  });

  const createConversationMutation = useMutation({
    mutationFn: () =>
      conversationService.createOwnerConversation({
        organization_id: organizationId!,
        connected_system_id: effectiveConnectionId,
        external_customer_id: null,
        title: selectedConnection
          ? `Agent Chat · ${selectedConnection.name}`
          : "Owner Agent Chat",
        channel: "dashboard",
        preferred_language: "en",
        conversation_metadata: {
          purpose: "owner_agent_chat",
        },
      }),
    onSuccess: async (conversation) => {
      setSelectedConversationId(conversation.id);
      setActionError("");
      await queryClient.invalidateQueries({ queryKey: ["conversations"] });
    },
    onError: (error) => {
      setActionError(
        getApiErrorMessage(error, "A new owner agent session could not be created."),
      );
    },
  });

  const sendMutation = useMutation({
    mutationFn: (content: string) =>
      conversationService.sendOwnerChat(effectiveConversationId, content),
    onSuccess: async () => {
      setMessage("");
      setActionError("");
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ["conversation-messages", effectiveConversationId],
        }),
        queryClient.invalidateQueries({ queryKey: ["conversations"] }),
      ]);
    },
    onError: (error) => {
      setActionError(getApiErrorMessage(error, "The agent could not process this message."));
    },
  });

  const messages = messagesQuery.data ?? [];
  const latestMessage = messages.at(-1);
  const requiresOwnerConfirmation =
    latestMessage?.sender_type === "assistant" &&
    (latestMessage.message_type === "confirmation_request" ||
      latestMessage.message_type === "approval_request");

  const submitMessage = (event: FormEvent) => {
    event.preventDefault();
    const content = message.trim();

    if (!content || !effectiveConversationId || sendMutation.isPending) {
      return;
    }

    sendMutation.mutate(content);
  };

  const sendDecision = (decision: "confirm" | "cancel") => {
    if (!effectiveConversationId || sendMutation.isPending) {
      return;
    }

    sendMutation.mutate(decision === "confirm" ? "Yes, confirm" : "Cancel");
  };

  const refresh = () => {
    void Promise.all([
      connectionsQuery.refetch(),
      conversationsQuery.refetch(),
      effectiveConversationId ? messagesQuery.refetch() : Promise.resolve(),
    ]);
  };

  const pageError = connectionsQuery.error ?? conversationsQuery.error;

  return (
    <div>
      <PageHeader
        eyebrow="Owner command center"
        title="Agent Chat"
        description="Ask EngagePilot to inspect or operate a connected store. Safe actions run directly; sensitive changes are confirmed here before execution."
        action={
          <button
            type="button"
            onClick={refresh}
            className="inline-flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50"
          >
            <RefreshCw className="size-4" />
            Refresh
          </button>
        }
      />

      <div className="mt-6 grid gap-6 xl:grid-cols-[300px_minmax(0,1fr)]">
        <aside className="space-y-4">
          <section className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center gap-3">
              <span className="flex size-10 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
                <Store className="size-5" />
              </span>
              <div>
                <h2 className="text-sm font-semibold text-slate-950">Connected store</h2>
                <p className="text-xs text-slate-500">Choose where the agent should act.</p>
              </div>
            </div>

            <select
              value={effectiveConnectionId}
              onChange={(event) => {
                setSelectedConnectionId(event.target.value);
                setSelectedConversationId("");
              }}
              className="mt-4 w-full rounded-2xl border border-slate-200 bg-slate-50 px-3 py-3 text-sm font-medium text-slate-800 outline-none focus:border-indigo-300 focus:bg-white focus:ring-4 focus:ring-indigo-50"
            >
              {connections.length === 0 ? (
                <option value="">No connected stores</option>
              ) : null}
              {connections.map((connection) => (
                <option key={connection.id} value={connection.id}>
                  {connection.name}
                </option>
              ))}
            </select>
          </section>

          <section className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-950">Owner sessions</h2>
                <p className="mt-1 text-xs text-slate-500">Keep tasks separated by session.</p>
              </div>
              <button
                type="button"
                disabled={!effectiveConnectionId || createConversationMutation.isPending}
                onClick={() => createConversationMutation.mutate()}
                className="flex size-9 items-center justify-center rounded-xl bg-slate-950 text-white transition hover:bg-indigo-600 disabled:cursor-not-allowed disabled:opacity-40"
                aria-label="Start new agent session"
              >
                {createConversationMutation.isPending ? (
                  <LoaderCircle className="size-4 animate-spin" />
                ) : (
                  <Plus className="size-4" />
                )}
              </button>
            </div>

            <div className="mt-4 space-y-2">
              {ownerConversations.length === 0 ? (
                <p className="rounded-2xl bg-slate-50 p-4 text-xs leading-5 text-slate-500">
                  No owner session for this store yet. Start one to chat with the agent.
                </p>
              ) : (
                ownerConversations.map((conversation) => (
                  <button
                    key={conversation.id}
                    type="button"
                    onClick={() => setSelectedConversationId(conversation.id)}
                    className={`w-full rounded-2xl border p-3 text-left transition ${
                      effectiveConversationId === conversation.id
                        ? "border-indigo-200 bg-indigo-50"
                        : "border-slate-200 bg-white hover:bg-slate-50"
                    }`}
                  >
                    <p className="truncate text-sm font-semibold text-slate-800">
                      {conversation.title || "Owner Agent Chat"}
                    </p>
                    <p className="mt-1 text-[11px] text-slate-400">
                      {formatDateTime(conversation.last_message_at)}
                    </p>
                  </button>
                ))
              )}
            </div>
          </section>

          <section className="rounded-3xl border border-emerald-200 bg-emerald-50 p-5">
            <div className="flex items-start gap-3">
              <ShieldCheck className="mt-0.5 size-5 shrink-0 text-emerald-600" />
              <div>
                <h2 className="text-sm font-semibold text-emerald-900">Single-owner mode</h2>
                <p className="mt-1 text-xs leading-5 text-emerald-700">
                  Your dashboard JWT identifies the owner. There is no separate approval queue or team workflow.
                </p>
              </div>
            </div>
          </section>
        </aside>

        <section className="overflow-hidden rounded-3xl border border-slate-200 bg-slate-50 shadow-sm">
          {pageError ? (
            <div className="m-5 flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
              <AlertCircle className="mt-0.5 size-5 shrink-0" />
              {getApiErrorMessage(pageError, "Agent chat data could not be loaded.")}
            </div>
          ) : null}

          {!effectiveConversationId ? (
            <div className="flex min-h-[620px] flex-col items-center justify-center px-6 text-center">
              <span className="flex size-14 items-center justify-center rounded-3xl bg-indigo-50 text-indigo-600">
                <MessageCircleMore className="size-7" />
              </span>
              <h2 className="mt-5 text-xl font-semibold text-slate-950">Start an owner agent session</h2>
              <p className="mt-2 max-w-md text-sm leading-6 text-slate-500">
                Select a connected store and start a session. Ask for stock checks, product searches, inventory changes or other enabled capabilities.
              </p>
              <button
                type="button"
                disabled={!effectiveConnectionId || createConversationMutation.isPending}
                onClick={() => createConversationMutation.mutate()}
                className="mt-6 inline-flex items-center gap-2 rounded-2xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {createConversationMutation.isPending ? (
                  <LoaderCircle className="size-4 animate-spin" />
                ) : (
                  <Plus className="size-4" />
                )}
                Start agent chat
              </button>
            </div>
          ) : (
            <>
              <div className="border-b border-slate-200 bg-white px-5 py-4">
                <p className="text-sm font-semibold text-slate-950">
                  {selectedConnection?.name ?? "Connected store"}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Authenticated owner session · sensitive writes confirm in chat
                </p>
              </div>

              <div className="max-h-[62vh] min-h-[500px] space-y-4 overflow-y-auto p-4 sm:p-6">
                {messagesQuery.isLoading ? (
                  <div className="flex min-h-48 items-center justify-center gap-2 text-sm text-slate-500">
                    <LoaderCircle className="size-5 animate-spin" />
                    Loading messages…
                  </div>
                ) : messages.length === 0 ? (
                  <div className="flex min-h-48 items-center justify-center text-center text-sm text-slate-500">
                    Ask EngagePilot what you want to do on this store.
                  </div>
                ) : (
                  messages.map((item) => <MessageBubble key={item.id} message={item} />)
                )}
              </div>

              <div className="border-t border-slate-200 bg-white p-4 sm:p-5">
                {requiresOwnerConfirmation ? (
                  <div className="mb-4 rounded-2xl border border-amber-200 bg-amber-50 p-4">
                    <p className="text-sm font-semibold text-amber-900">Confirm this sensitive action?</p>
                    <p className="mt-1 text-xs leading-5 text-amber-700">
                      The agent has prepared the action shown above. Nothing changes until you confirm.
                    </p>
                    <div className="mt-3 flex flex-wrap gap-2">
                      <button
                        type="button"
                        disabled={sendMutation.isPending}
                        onClick={() => sendDecision("confirm")}
                        className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-700 disabled:opacity-50"
                      >
                        <Check className="size-4" /> Confirm
                      </button>
                      <button
                        type="button"
                        disabled={sendMutation.isPending}
                        onClick={() => sendDecision("cancel")}
                        className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
                      >
                        <X className="size-4" /> Cancel
                      </button>
                    </div>
                  </div>
                ) : null}

                {actionError ? (
                  <div className="mb-3 flex items-center gap-2 rounded-2xl bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
                    <AlertCircle className="size-4 shrink-0" /> {actionError}
                  </div>
                ) : null}

                <form onSubmit={submitMessage} className="flex gap-3">
                  <textarea
                    value={message}
                    onChange={(event) => setMessage(event.target.value)}
                    placeholder="Ask EngagePilot to work on this store…"
                    rows={2}
                    className="min-h-14 flex-1 resize-none rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none transition focus:border-indigo-300 focus:bg-white focus:ring-4 focus:ring-indigo-50"
                  />
                  <button
                    type="submit"
                    disabled={!message.trim() || sendMutation.isPending}
                    className="inline-flex min-w-14 items-center justify-center rounded-2xl bg-indigo-600 px-4 text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {sendMutation.isPending ? (
                      <LoaderCircle className="size-5 animate-spin" />
                    ) : (
                      <Send className="size-5" />
                    )}
                  </button>
                </form>
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
