import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  Cable,
  CheckCircle2,
  Plus,
  RefreshCw,
  Search,
  ServerCrash,
} from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { ConnectionCard } from "../components/connections/ConnectionCard";
import { PageHeader } from "../components/ui/PageHeader";
import { useOrganizationId } from "../hooks/useOrganizationId";
import { getApiErrorMessage } from "../lib/errors";
import { connectionService } from "../services/connectionService";
import type { ConnectionStatus } from "../types/connections";

type StatusFilter = "all" | ConnectionStatus;

export function ConnectionsPage() {
  const organizationId = useOrganizationId();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] =
    useState<StatusFilter>("all");

  const connectorsQuery = useQuery({
    queryKey: ["connector-definitions"],
    queryFn: () =>
      connectionService.listConnectorDefinitions({
        limit: 100,
        active_only: true,
      }),
  });

  const connectionsQuery = useQuery({
    queryKey: ["connections", organizationId],
    queryFn: () =>
      connectionService.listConnections(organizationId!, {
        limit: 100,
        active_only: false,
      }),
    enabled: Boolean(organizationId),
  });

  const connectorsById = useMemo(
    () =>
      new Map(
        (connectorsQuery.data?.items ?? []).map((connector) => [
          connector.id,
          connector,
        ]),
      ),
    [connectorsQuery.data],
  );

  const filteredConnections = useMemo(() => {
    const normalizedSearch = search.trim().toLowerCase();

    return (connectionsQuery.data?.items ?? []).filter(
      (connection) => {
        const connector = connectorsById.get(
          connection.connector_definition_id,
        );

        const statusMatches =
          statusFilter === "all" ||
          connection.status === statusFilter;

        const searchMatches =
          !normalizedSearch ||
          [
            connection.name,
            connection.base_url ?? "",
            connection.external_identifier ?? "",
            connector?.name ?? "",
            connector?.key ?? "",
          ].some((value) =>
            value.toLowerCase().includes(normalizedSearch),
          );

        return statusMatches && searchMatches;
      },
    );
  }, [
    connectionsQuery.data,
    connectorsById,
    search,
    statusFilter,
  ]);

  const allConnections = connectionsQuery.data?.items ?? [];
  const connectedCount = allConnections.filter(
    (connection) => connection.status === "connected",
  ).length;
  const attentionCount = allConnections.filter(
    (connection) => connection.status === "error",
  ).length;

  const isLoading =
    connectorsQuery.isLoading || connectionsQuery.isLoading;

  const error =
    connectorsQuery.error ?? connectionsQuery.error;

  return (
    <div>
      <PageHeader
        eyebrow="Connector workspace"
        title="Connections"
        description="Connect Shopify, Django commerce and future business systems from one secure owner workspace."
        action={
          <Link
            to="/connections/new"
            className="inline-flex items-center gap-2 rounded-2xl bg-slate-950 px-4 py-3 text-sm font-semibold text-white shadow-lg shadow-slate-950/15 transition hover:bg-indigo-600"
          >
            <Plus className="size-4" />
            Add connection
          </Link>
        }
      />

      {!organizationId ? (
        <div className="mt-8 rounded-3xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-800">
          No organization is selected. Configure
          <code className="mx-1 rounded bg-amber-100 px-1.5 py-0.5">
            VITE_DEFAULT_ORGANIZATION_ID
          </code>
          or sign in with an active organization membership.
        </div>
      ) : null}

      <div className="mt-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[
          {
            label: "All connections",
            value: allConnections.length,
            icon: Cable,
            className: "bg-indigo-50 text-indigo-600",
          },
          {
            label: "Connected",
            value: connectedCount,
            icon: CheckCircle2,
            className: "bg-emerald-50 text-emerald-600",
          },
          {
            label: "Needs attention",
            value: attentionCount,
            icon: AlertCircle,
            className: "bg-rose-50 text-rose-600",
          },
          {
            label: "Available connectors",
            value: connectorsQuery.data?.total ?? 0,
            icon: ServerCrash,
            className: "bg-sky-50 text-sky-600",
          },
        ].map(({ label, value, icon: Icon, className }) => (
          <article
            key={label}
            className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <div
              className={`flex size-10 items-center justify-center rounded-2xl ${className}`}
            >
              <Icon className="size-5" />
            </div>
            <p className="mt-5 text-3xl font-semibold tracking-tight text-slate-950">
              {value}
            </p>
            <p className="mt-1 text-sm font-medium text-slate-600">
              {label}
            </p>
          </article>
        ))}
      </div>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-1 flex-col gap-3 sm:flex-row">
            <label className="flex max-w-md flex-1 items-center gap-3 rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3">
              <Search className="size-4 text-slate-400" />
              <input
                type="search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search name, connector or URL..."
                className="w-full border-0 bg-transparent text-sm text-slate-900 outline-none placeholder:text-slate-400"
              />
            </label>

            <select
              value={statusFilter}
              onChange={(event) =>
                setStatusFilter(
                  event.target.value as StatusFilter,
                )
              }
              className="rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm font-medium text-slate-700 outline-none focus:border-indigo-500 focus:ring-4 focus:ring-indigo-100"
            >
              <option value="all">All statuses</option>
              <option value="connected">Connected</option>
              <option value="pending">Pending</option>
              <option value="error">Needs attention</option>
              <option value="disabled">Disabled</option>
            </select>
          </div>

          <button
            type="button"
            onClick={() => {
              void connectorsQuery.refetch();
              void connectionsQuery.refetch();
            }}
            className="inline-flex items-center justify-center gap-2 rounded-2xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
          >
            <RefreshCw
              className={`size-4 ${
                connectionsQuery.isFetching ? "animate-spin" : ""
              }`}
            />
            Refresh
          </button>
        </div>

        {isLoading ? (
          <div className="flex min-h-64 items-center justify-center text-sm text-slate-500">
            <RefreshCw className="mr-2 size-4 animate-spin" />
            Loading connections...
          </div>
        ) : null}

        {error ? (
          <div className="mt-6 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
            {getApiErrorMessage(
              error,
              "Connections could not be loaded.",
            )}
          </div>
        ) : null}

        {!isLoading && !error && filteredConnections.length === 0 ? (
          <div className="flex min-h-64 flex-col items-center justify-center px-6 text-center">
            <span className="flex size-14 items-center justify-center rounded-3xl bg-indigo-50 text-indigo-600">
              <Cable className="size-6" />
            </span>
            <h2 className="mt-5 text-lg font-semibold text-slate-950">
              No matching connections
            </h2>
            <p className="mt-2 max-w-md text-sm leading-6 text-slate-500">
              Add your first external system or change the current
              search and status filters.
            </p>
            <Link
              to="/connections/new"
              className="mt-5 inline-flex items-center gap-2 rounded-2xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white"
            >
              <Plus className="size-4" />
              Add connection
            </Link>
          </div>
        ) : null}

        {!isLoading && !error && filteredConnections.length > 0 ? (
          <div className="mt-6 grid gap-4 lg:grid-cols-2 2xl:grid-cols-3">
            {filteredConnections.map((connection) => (
              <ConnectionCard
                key={connection.id}
                connection={connection}
                connector={connectorsById.get(
                  connection.connector_definition_id,
                )}
              />
            ))}
          </div>
        ) : null}
      </section>
    </div>
  );
}
