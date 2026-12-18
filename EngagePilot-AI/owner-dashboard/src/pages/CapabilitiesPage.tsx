import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  Cable,
  CheckCircle2,
  Filter,
  LoaderCircle,
  RefreshCw,
  Search,
  ShieldCheck,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { CapabilityPolicyCard } from "../components/capabilities/CapabilityPolicyCard";
import { PageHeader } from "../components/ui/PageHeader";
import { useOrganizationId } from "../hooks/useOrganizationId";
import { getApiErrorMessage } from "../lib/errors";
import { queryClient } from "../lib/queryClient";
import { connectionService } from "../services/connectionService";
import type {
  ConnectionCapabilityPolicyListResponse,
  ConnectionCapabilityPolicyUpdate,
} from "../types/connections";

type StatusFilter = "all" | "enabled" | "disabled";

export function CapabilitiesPage() {
  const organizationId = useOrganizationId();
  const [selectedConnectionId, setSelectedConnectionId] =
    useState("");
  const [search, setSearch] = useState("");
  const [moduleFilter, setModuleFilter] = useState("all");
  const [statusFilter, setStatusFilter] =
    useState<StatusFilter>("all");
  const [updatingPolicyId, setUpdatingPolicyId] =
    useState<string | null>(null);
  const [policyErrors, setPolicyErrors] = useState<
    Record<string, string>
  >({});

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

  const availableConnections = useMemo(
    () =>
      (connectionsQuery.data?.items ?? []).filter(
        (connection) => connection.is_active,
      ),
    [connectionsQuery.data],
  );

  useEffect(() => {
    if (
      selectedConnectionId &&
      availableConnections.some(
        (connection) => connection.id === selectedConnectionId,
      )
    ) {
      return;
    }

    const preferredConnection =
      availableConnections.find(
        (connection) => connection.status === "connected",
      ) ?? availableConnections[0];

    setSelectedConnectionId(preferredConnection?.id ?? "");
  }, [availableConnections, selectedConnectionId]);

  const policiesQuery = useQuery({
    queryKey: [
      "connection-capabilities",
      selectedConnectionId,
    ],
    queryFn: () =>
      connectionService.listCapabilityPolicies(
        selectedConnectionId,
      ),
    enabled: Boolean(selectedConnectionId),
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

  const selectedConnection = availableConnections.find(
    (connection) => connection.id === selectedConnectionId,
  );

  const modules = useMemo(
    () =>
      Array.from(
        new Set(
          (policiesQuery.data?.items ?? []).map(
            (policy) =>
              policy.capability_definition.module_key,
          ),
        ),
      ).sort(),
    [policiesQuery.data],
  );

  const filteredPolicies = useMemo(() => {
    const normalizedSearch = search.trim().toLowerCase();

    return (policiesQuery.data?.items ?? []).filter(
      (policy) => {
        const capability = policy.capability_definition;
        const matchesSearch =
          !normalizedSearch ||
          [
            capability.name,
            capability.key,
            capability.description ?? "",
            capability.module_key,
          ].some((value) =>
            value.toLowerCase().includes(normalizedSearch),
          );

        const matchesModule =
          moduleFilter === "all" ||
          capability.module_key === moduleFilter;

        const matchesStatus =
          statusFilter === "all" ||
          (statusFilter === "enabled"
            ? policy.is_enabled
            : !policy.is_enabled);

        return matchesSearch && matchesModule && matchesStatus;
      },
    );
  }, [moduleFilter, policiesQuery.data, search, statusFilter]);

  const policies = policiesQuery.data?.items ?? [];
  const enabledCount = policies.filter(
    (policy) => policy.is_enabled,
  ).length;
  const ownerConfirmationCount = policies.filter(
    (policy) =>
      policy.is_enabled &&
      policy.execution_mode === "owner_approval",
  ).length;
  const confirmationCount = policies.filter(
    (policy) =>
      policy.is_enabled &&
      policy.execution_mode === "customer_confirmation",
  ).length;

  const updatePolicy = async (
    capabilityId: string,
    policyId: string,
    payload: ConnectionCapabilityPolicyUpdate,
  ) => {
    if (!selectedConnectionId) {
      return;
    }

    setUpdatingPolicyId(policyId);
    setPolicyErrors((current) => ({
      ...current,
      [policyId]: "",
    }));

    try {
      const updatedPolicy =
        await connectionService.updateCapabilityPolicy(
          selectedConnectionId,
          capabilityId,
          payload,
        );

      queryClient.setQueryData<ConnectionCapabilityPolicyListResponse>(
        ["connection-capabilities", selectedConnectionId],
        (current) => {
          if (!current) {
            return current;
          }

          return {
            ...current,
            items: current.items.map((policy) =>
              policy.id === updatedPolicy.id
                ? updatedPolicy
                : policy,
            ),
          };
        },
      );
    } catch (error) {
      setPolicyErrors((current) => ({
        ...current,
        [policyId]: getApiErrorMessage(
          error,
          "Capability permission could not be updated.",
        ),
      }));
    } finally {
      setUpdatingPolicyId(null);
    }
  };

  const refreshPage = () => {
    void Promise.all([
      connectorsQuery.refetch(),
      connectionsQuery.refetch(),
      policiesQuery.refetch(),
    ]);
  };

  const pageError =
    connectorsQuery.error ??
    connectionsQuery.error ??
    policiesQuery.error;

  return (
    <div>
      <PageHeader
        eyebrow="Permission control"
        title="Capabilities"
        description="Choose exactly what the agent may do on each connected store and whether execution is direct, customer-confirmed or owner-confirmed."
        action={
          selectedConnection ? (
            <Link
              to={`/connections/${selectedConnection.id}`}
              className="inline-flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
            >
              <Cable className="size-4" />
              Manage connection
            </Link>
          ) : undefined
        }
      />

      {!organizationId ? (
        <div className="mt-8 rounded-3xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-800">
          No organization is selected for capability management.
        </div>
      ) : null}

      <section className="mt-8 rounded-3xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="w-full max-w-xl">
            <label
              htmlFor="capability-connection"
              className="text-sm font-medium text-slate-700"
            >
              Connected store
            </label>
            <select
              id="capability-connection"
              value={selectedConnectionId}
              onChange={(event) => {
                setSelectedConnectionId(event.target.value);
                setPolicyErrors({});
              }}
              className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm font-medium text-slate-800 outline-none transition focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-100"
            >
              {availableConnections.length === 0 ? (
                <option value="">No connected systems available</option>
              ) : null}
              {availableConnections.map((connection) => {
                const connector = connectorsById.get(
                  connection.connector_definition_id,
                );

                return (
                  <option key={connection.id} value={connection.id}>
                    {connection.name} · {connector?.name ?? "Connector"}
                  </option>
                );
              })}
            </select>
          </div>

          <button
            type="button"
            onClick={refreshPage}
            className="inline-flex items-center justify-center gap-2 rounded-2xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
          >
            <RefreshCw
              className={`size-4 ${
                policiesQuery.isFetching ? "animate-spin" : ""
              }`}
            />
            Refresh
          </button>
        </div>

        {selectedConnection ? (
          <div className="mt-5 flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 font-semibold text-slate-700">
              {selectedConnection.base_url ?? "No store URL"}
            </span>
            <span className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1.5 font-semibold text-emerald-700">
              {selectedConnection.status}
            </span>
          </div>
        ) : null}
      </section>

      <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[
          {
            label: "Total policies",
            value: policies.length,
            icon: ShieldCheck,
          },
          {
            label: "Enabled",
            value: enabledCount,
            icon: CheckCircle2,
          },
          {
            label: "Customer confirmation",
            value: confirmationCount,
            icon: AlertCircle,
          },
          {
            label: "Owner confirmation",
            value: ownerConfirmationCount,
            icon: Filter,
          },
        ].map(({ label, value, icon: Icon }) => (
          <article
            key={label}
            className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <span className="flex size-10 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
              <Icon className="size-5" />
            </span>
            <p className="mt-5 text-3xl font-semibold tracking-tight text-slate-950">
              {value}
            </p>
            <p className="mt-1 text-sm font-medium text-slate-600">
              {label}
            </p>
          </article>
        ))}
      </div>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-slate-50/60 p-5 sm:p-6">
        <div className="grid gap-3 lg:grid-cols-[1fr_14rem_14rem]">
          <label className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3">
            <Search className="size-4 text-slate-400" />
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search capability name or key..."
              className="w-full border-0 bg-transparent text-sm text-slate-900 outline-none placeholder:text-slate-400"
            />
          </label>

          <select
            value={moduleFilter}
            onChange={(event) => setModuleFilter(event.target.value)}
            className="rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm font-medium text-slate-700 outline-none focus:border-indigo-500 focus:ring-4 focus:ring-indigo-100"
          >
            <option value="all">All modules</option>
            {modules.map((moduleKey) => (
              <option key={moduleKey} value={moduleKey}>
                {moduleKey}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(event) =>
              setStatusFilter(event.target.value as StatusFilter)
            }
            className="rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm font-medium text-slate-700 outline-none focus:border-indigo-500 focus:ring-4 focus:ring-indigo-100"
          >
            <option value="all">All statuses</option>
            <option value="enabled">Enabled only</option>
            <option value="disabled">Disabled only</option>
          </select>
        </div>

        {pageError ? (
          <div className="mt-6 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
            {getApiErrorMessage(
              pageError,
              "Capability policies could not be loaded.",
            )}
          </div>
        ) : null}

        {connectionsQuery.isLoading ||
        connectorsQuery.isLoading ||
        policiesQuery.isLoading ? (
          <div className="flex min-h-64 items-center justify-center text-sm text-slate-500">
            <LoaderCircle className="mr-2 size-5 animate-spin" />
            Loading capability permissions...
          </div>
        ) : null}

        {!pageError &&
        !policiesQuery.isLoading &&
        availableConnections.length === 0 ? (
          <div className="flex min-h-64 flex-col items-center justify-center px-6 text-center">
            <Cable className="size-9 text-slate-300" />
            <h2 className="mt-4 text-lg font-semibold text-slate-950">
              Connect a store first
            </h2>
            <p className="mt-2 max-w-md text-sm leading-6 text-slate-500">
              Capability permissions belong to a specific connected system.
            </p>
            <Link
              to="/connections/new"
              className="mt-5 rounded-2xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white"
            >
              Add connection
            </Link>
          </div>
        ) : null}

        {!pageError &&
        !policiesQuery.isLoading &&
        selectedConnectionId &&
        filteredPolicies.length === 0 ? (
          <div className="flex min-h-64 flex-col items-center justify-center px-6 text-center">
            <ShieldCheck className="size-9 text-slate-300" />
            <h2 className="mt-4 text-lg font-semibold text-slate-950">
              No matching capability policies
            </h2>
            <p className="mt-2 text-sm text-slate-500">
              Synchronize policies from the connection page or change the current filters.
            </p>
          </div>
        ) : null}

        {!pageError && filteredPolicies.length > 0 ? (
          <div className="mt-6 grid gap-4 xl:grid-cols-2">
            {filteredPolicies.map((policy) => (
              <CapabilityPolicyCard
                key={policy.id}
                policy={policy}
                isSaving={updatingPolicyId === policy.id}
                error={policyErrors[policy.id]}
                onUpdate={(payload) =>
                  updatePolicy(
                    policy.capability_definition_id,
                    policy.id,
                    payload,
                  )
                }
              />
            ))}
          </div>
        ) : null}
      </section>
    </div>
  );
}
