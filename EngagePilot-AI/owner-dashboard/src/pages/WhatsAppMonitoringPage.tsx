import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  Clock3,
  MessageCircle,
  RefreshCw,
} from "lucide-react";

import { PageHeader } from "../components/ui/PageHeader";
import { useOrganizationId } from "../hooks/useOrganizationId";
import { connectionService } from "../services/connectionService";
import { whatsappRecoveryService } from "../services/whatsappRecoveryService";

export function WhatsAppMonitoringPage() {
  const organizationId = useOrganizationId();
  const [selectedConnection, setSelectedConnection] = useState("");

  const connectionsQuery = useQuery({
    queryKey: ["connections", organizationId],
    queryFn: () =>
      connectionService.listConnections(organizationId!, {
        limit: 100,
        active_only: false,
      }),
    enabled: Boolean(organizationId),
  });

  const connections = connectionsQuery.data?.items ?? [];

  const recoveryQuery = useQuery({
    queryKey: ["whatsapp-recovery", selectedConnection],
    queryFn: () =>
      whatsappRecoveryService.getReport(selectedConnection),
    enabled: Boolean(selectedConnection),
    refetchInterval: 30000,
  });

  const report = recoveryQuery.data;

  return (
    <div>
      <PageHeader
        eyebrow="WhatsApp operations"
        title="WhatsApp Monitoring"
        description="Review failed and stuck WhatsApp messages without automatically resending them."
      />

      <section className="mt-8 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Connected Store
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Select the store you want to monitor.
            </p>
          </div>

          <button
            type="button"
            onClick={() => void recoveryQuery.refetch()}
            disabled={!selectedConnection || recoveryQuery.isFetching}
            className="flex items-center gap-2 rounded-xl bg-slate-950 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            <RefreshCw className="size-4" />
            Refresh
          </button>
        </div>

        <select
          value={selectedConnection}
          onChange={(event) =>
            setSelectedConnection(event.target.value)
          }
          disabled={connectionsQuery.isLoading}
          className="mt-5 w-full rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-800"
        >
          <option value="">Select a store</option>
          {connections.map((connection) => (
            <option key={connection.id} value={connection.id}>
              {connection.name}
            </option>
          ))}
        </select>

        {connectionsQuery.isError && (
          <p className="mt-3 text-sm text-red-600">
            Could not load connected stores.
          </p>
        )}
      </section>

      {selectedConnection && (
        <>
          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            <div className="rounded-3xl border border-red-100 bg-white p-6 shadow-sm">
              <AlertCircle className="size-6 text-red-500" />
              <p className="mt-5 text-3xl font-bold text-slate-950">
                {report?.failed_count ?? "—"}
              </p>
              <h3 className="mt-2 text-sm font-semibold">
                Failed Messages
              </h3>
              <p className="mt-1 text-xs text-slate-500">
                Messages requiring manual review.
              </p>
            </div>

            <div className="rounded-3xl border border-amber-100 bg-white p-6 shadow-sm">
              <Clock3 className="size-6 text-amber-500" />
              <p className="mt-5 text-3xl font-bold text-slate-950">
                {report?.stuck_count ?? "—"}
              </p>
              <h3 className="mt-2 text-sm font-semibold">
                Stuck Messages
              </h3>
              <p className="mt-1 text-xs text-slate-500">
                Processing for more than five minutes.
              </p>
            </div>
          </div>

          <section className="mt-6 overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
            <div className="flex items-center gap-3 border-b border-slate-100 p-6">
              <MessageCircle className="size-5 text-indigo-600" />
              <h2 className="text-sm font-semibold text-slate-900">
                Recovery Queue
              </h2>
            </div>

            {recoveryQuery.isPending ? (
              <p className="p-6 text-sm text-slate-500">
                Loading recovery report...
              </p>
            ) : recoveryQuery.isError ? (
              <p className="p-6 text-sm text-red-600">
                Report unavailable. Check your store permissions and API connection.
              </p>
            ) : report?.items.length === 0 ? (
              <p className="p-6 text-sm text-slate-500">
                No failed or stuck messages found.
              </p>
            ) : (
              <div className="divide-y divide-slate-100">
                {report?.items.map((item) => (
                  <div
                    key={item.message_id}
                    className="flex flex-wrap items-center justify-between gap-4 p-5"
                  >
                    <div className="min-w-0">
                      <p className="break-all text-xs font-medium text-slate-700">
                        {item.message_id}
                      </p>
                      <p className="mt-2 text-xs text-slate-400">
                        Attempts: {item.attempts}
                      </p>
                      <p className="mt-1 text-xs text-slate-400">
                        {item.created_at
                          ? new Date(item.created_at).toLocaleString()
                          : "Date unavailable"}
                      </p>
                    </div>

                    <span
                      className={`rounded-full px-3 py-1 text-xs font-semibold ${
                        item.status === "failed"
                          ? "bg-red-50 text-red-700"
                          : "bg-amber-50 text-amber-700"
                      }`}
                    >
                      {item.status.toUpperCase()}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}

      {!selectedConnection && (
        <p className="mt-6 text-sm text-slate-500">
          Select your NexaMart store to view its WhatsApp recovery report.
        </p>
      )}
    </div>
  );
}
