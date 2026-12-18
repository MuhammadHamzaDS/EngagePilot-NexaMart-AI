import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  KeyRound,
  Link2,
  LoaderCircle,
  LockKeyhole,
  Plus,
  RefreshCw,
  Save,
  ShieldCheck,
  Store,
  Trash2,
  Unplug,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useFieldArray, useForm } from "react-hook-form";
import { Link, useNavigate, useParams } from "react-router-dom";
import { z } from "zod";

import { CapabilityPolicyCard } from "../components/capabilities/CapabilityPolicyCard";
import { ConnectionStatusBadge } from "../components/connections/ConnectionStatusBadge";
import { PageHeader } from "../components/ui/PageHeader";
import { getApiErrorMessage } from "../lib/errors";
import { formatDateTime, humanizeKey } from "../lib/format";
import { queryClient } from "../lib/queryClient";
import { connectionService } from "../services/connectionService";
import type {
  ConnectionCapabilityPolicyListResponse,
  ConnectionCapabilityPolicyUpdate,
  CredentialType,
  ConnectionVerification,
} from "../types/connections";

const optionalUrlSchema = z
  .string()
  .trim()
  .refine((value) => {
    if (!value) {
      return true;
    }

    try {
      new URL(value);
      return true;
    } catch {
      return false;
    }
  }, "Enter a valid complete URL.");

const connectionSettingsSchema = z.object({
  name: z.string().trim().min(2).max(160),
  external_identifier: z.string().trim().max(255),
  base_url: optionalUrlSchema,
  default_language: z.string().trim().min(2).max(30),
  sync_products: z.boolean(),
  sync_customers: z.boolean(),
});

const credentialSchema = z.object({
  credential_type: z.enum([
    "api_token",
    "oauth2",
    "basic_auth",
    "custom",
  ]),
  expires_at: z.string(),
  entries: z.array(
    z.object({
      key: z.string().trim().min(1, "Credential key is required."),
      value: z.string().min(1, "Secret value is required."),
    }),
  ),
});

type ConnectionSettingsValues = z.infer<
  typeof connectionSettingsSchema
>;

type CredentialFormValues = z.infer<typeof credentialSchema>;

function readBooleanSetting(value: unknown, fallback: boolean): boolean {
  return typeof value === "boolean" ? value : fallback;
}

function readStringSetting(value: unknown, fallback: string): string {
  return typeof value === "string" ? value : fallback;
}

export function ConnectionDetailPage() {
  const { connectionId } = useParams<{ connectionId: string }>();
  const navigate = useNavigate();

  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [credentialsError, setCredentialsError] =
    useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [verificationResult, setVerificationResult] =
    useState<ConnectionVerification | null>(null);
  const [updatingPolicyId, setUpdatingPolicyId] =
    useState<string | null>(null);
  const [policyErrors, setPolicyErrors] = useState<
    Record<string, string>
  >({});

  const connectionQuery = useQuery({
    queryKey: ["connection", connectionId],
    queryFn: () => connectionService.getConnection(connectionId!),
    enabled: Boolean(connectionId),
  });

  const connectorQuery = useQuery({
    queryKey: [
      "connector-definition",
      connectionQuery.data?.connector_definition_id,
    ],
    queryFn: () =>
      connectionService.getConnectorDefinition(
        connectionQuery.data!.connector_definition_id,
      ),
    enabled: Boolean(connectionQuery.data?.connector_definition_id),
  });

  const credentialsQuery = useQuery({
    queryKey: ["connection-credentials", connectionId],
    queryFn: () => connectionService.getCredentialMetadata(connectionId!),
    enabled: Boolean(connectionId),
  });

  const policiesQuery = useQuery({
    queryKey: ["connection-capabilities", connectionId],
    queryFn: () =>
      connectionService.listCapabilityPolicies(connectionId!),
    enabled: Boolean(connectionId),
  });

  const isShopify = Boolean(
    connectorQuery.data &&
      (connectorQuery.data.key.toLowerCase() === "shopify" ||
        connectorQuery.data.name.toLowerCase().includes("shopify")),
  );

  const settingsForm = useForm<ConnectionSettingsValues>({
    resolver: zodResolver(connectionSettingsSchema),
    defaultValues: {
      name: "",
      external_identifier: "",
      base_url: "",
      default_language: "en",
      sync_products: true,
      sync_customers: true,
    },
  });

  useEffect(() => {
    const connection = connectionQuery.data;

    if (!connection) {
      return;
    }

    settingsForm.reset({
      name: connection.name,
      external_identifier: connection.external_identifier ?? "",
      base_url: connection.base_url ?? "",
      default_language: readStringSetting(
        connection.settings.default_language,
        "en",
      ),
      sync_products: readBooleanSetting(
        connection.settings.sync_products,
        true,
      ),
      sync_customers: readBooleanSetting(
        connection.settings.sync_customers,
        true,
      ),
    });
  }, [connectionQuery.data, settingsForm]);

  const credentialForm = useForm<CredentialFormValues>({
    resolver: zodResolver(credentialSchema),
    defaultValues: {
      credential_type: "api_token",
      expires_at: "",
      entries: [{ key: "access_token", value: "" }],
    },
  });

  const credentialEntries = useFieldArray({
    control: credentialForm.control,
    name: "entries",
  });

  useEffect(() => {
    if (credentialsQuery.data) {
      credentialForm.setValue(
        "credential_type",
        credentialsQuery.data.credential_type,
      );
    }
  }, [credentialForm, credentialsQuery.data]);

  const updateMutation = useMutation({
    mutationFn: (values: ConnectionSettingsValues) =>
      connectionService.updateConnection(connectionId!, {
        name: values.name,
        ...(isShopify
          ? {}
          : {
              external_identifier: values.external_identifier || null,
              base_url: values.base_url || null,
            }),
        settings: {
          ...connectionQuery.data?.settings,
          default_language: values.default_language,
          sync_products: values.sync_products,
          sync_customers: values.sync_customers,
        },
      }),
    onSuccess: async (connection) => {
      queryClient.setQueryData(["connection", connectionId], connection);
      await queryClient.invalidateQueries({
        queryKey: ["connections", connection.organization_id],
      });
    },
  });

  const credentialsMutation = useMutation({
    mutationFn: (values: CredentialFormValues) => {
      const credentials = Object.fromEntries(
        values.entries.map((entry) => [entry.key.trim(), entry.value]),
      );

      return connectionService.saveCredentials(connectionId!, {
        credential_type: values.credential_type as CredentialType,
        credentials,
        expires_at: values.expires_at
          ? new Date(values.expires_at).toISOString()
          : null,
      });
    },
    onSuccess: async () => {
      credentialForm.reset({
        credential_type: credentialForm.getValues("credential_type"),
        expires_at: "",
        entries: [{ key: "", value: "" }],
      });
      await queryClient.invalidateQueries({
        queryKey: ["connection-credentials", connectionId],
      });
    },
  });

  const verifyMutation = useMutation({
    mutationFn: () => connectionService.verifyConnection(connectionId!),
    onSuccess: async (result) => {
      setVerificationResult(result);
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ["connection", connectionId],
        }),
        queryClient.invalidateQueries({
          queryKey: [
            "connections",
            connectionQuery.data?.organization_id,
          ],
        }),
      ]);
    },
  });

  const syncMutation = useMutation({
    mutationFn: () =>
      connectionService.synchronizeCapabilities(connectionId!),
    onSuccess: async () => {
      setPolicyErrors({});
      await queryClient.invalidateQueries({
        queryKey: ["connection-capabilities", connectionId],
      });
    },
  });

  const updateCapabilityPolicy = async (
    capabilityId: string,
    policyId: string,
    payload: ConnectionCapabilityPolicyUpdate,
  ) => {
    setUpdatingPolicyId(policyId);
    setPolicyErrors((current) => ({
      ...current,
      [policyId]: "",
    }));

    try {
      const updatedPolicy =
        await connectionService.updateCapabilityPolicy(
          connectionId!,
          capabilityId,
          payload,
        );

      queryClient.setQueryData<ConnectionCapabilityPolicyListResponse>(
        ["connection-capabilities", connectionId],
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

  const disableCredentialsMutation = useMutation({
    mutationFn: () => connectionService.disableCredentials(connectionId!),
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: ["connection-credentials", connectionId],
      });
    },
  });

  const disconnectMutation = useMutation({
    mutationFn: () => connectionService.disconnectConnection(connectionId!),
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: [
          "connections",
          connectionQuery.data?.organization_id,
        ],
      });
      navigate("/connections", { replace: true });
    },
  });

  const runAction = async (action: () => Promise<unknown>) => {
    setActionError(null);
    try {
      await action();
    } catch (error) {
      setActionError(
        getApiErrorMessage(
          error,
          "The connection action could not be completed.",
        ),
      );
    }
  };

  const onSaveSettings = async (values: ConnectionSettingsValues) => {
    setSettingsError(null);
    try {
      await updateMutation.mutateAsync(values);
    } catch (error) {
      setSettingsError(
        getApiErrorMessage(
          error,
          "Connection settings could not be saved.",
        ),
      );
    }
  };

  const onSaveCredentials = async (values: CredentialFormValues) => {
    setCredentialsError(null);
    try {
      await credentialsMutation.mutateAsync(values);
    } catch (error) {
      setCredentialsError(
        getApiErrorMessage(error, "Credentials could not be saved."),
      );
    }
  };

  if (!connectionId) {
    return (
      <div className="rounded-3xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
        The connection ID is missing from the route.
      </div>
    );
  }

  if (connectionQuery.isLoading) {
    return (
      <div className="flex min-h-96 items-center justify-center text-sm text-slate-500">
        <LoaderCircle className="mr-2 size-5 animate-spin" />
        Loading connection...
      </div>
    );
  }

  if (connectionQuery.error || !connectionQuery.data) {
    return (
      <div>
        <PageHeader
          title="Connection unavailable"
          description="The selected connection could not be loaded."
          action={
            <Link
              to="/connections"
              className="inline-flex items-center gap-2 rounded-2xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700"
            >
              <ArrowLeft className="size-4" />
              Back
            </Link>
          }
        />
        <div className="mt-8 rounded-3xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
          {getApiErrorMessage(
            connectionQuery.error,
            "Connection was not found.",
          )}
        </div>
      </div>
    );
  }

  const connection = connectionQuery.data;
  const credential = credentialsQuery.data;
  const policies = policiesQuery.data?.items ?? [];

  return (
    <div>
      <PageHeader
        eyebrow="Connection management"
        title={connection.name}
        description={
          isShopify
            ? "Manage the verified Shopify connection, AI settings and capability policies. OAuth secrets remain backend-managed."
            : "Configure access, rotate encrypted credentials, verify connectivity and synchronize safe capability policies."
        }
        action={
          <Link
            to="/connections"
            className="inline-flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
          >
            <ArrowLeft className="size-4" />
            Back to connections
          </Link>
        }
      />

      <div className="mt-8 grid gap-6 xl:grid-cols-[1fr_22rem]">
        <div className="space-y-6">
          <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
            <div className="flex flex-col gap-4 border-b border-slate-100 pb-6 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-600">
                  Connection profile
                </p>
                <h2 className="mt-2 text-xl font-semibold text-slate-950">
                  {isShopify ? "Shopify store settings" : "System configuration"}
                </h2>
              </div>
              <ConnectionStatusBadge status={connection.status} />
            </div>

            <form
              onSubmit={settingsForm.handleSubmit(onSaveSettings)}
              className="mt-6"
            >
              <div className="grid gap-5 sm:grid-cols-2">
                <div className="sm:col-span-2">
                  <label
                    htmlFor="name"
                    className="text-sm font-medium text-slate-700"
                  >
                    {isShopify ? "Store display name" : "Connection name"}
                  </label>
                  <input
                    id="name"
                    className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                    {...settingsForm.register("name")}
                  />
                  {settingsForm.formState.errors.name ? (
                    <p className="mt-2 text-sm text-rose-600">
                      {settingsForm.formState.errors.name.message}
                    </p>
                  ) : null}
                </div>

                <div>
                  <label
                    htmlFor="base_url"
                    className="text-sm font-medium text-slate-700"
                  >
                    {isShopify ? "Shopify store URL" : "Base URL"}
                  </label>
                  <input
                    id="base_url"
                    type="url"
                    readOnly={isShopify}
                    className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-100 read-only:cursor-not-allowed read-only:bg-slate-100 read-only:text-slate-500"
                    {...settingsForm.register("base_url")}
                  />
                </div>

                <div>
                  <label
                    htmlFor="external_identifier"
                    className="text-sm font-medium text-slate-700"
                  >
                    {isShopify ? "Verified Shopify shop ID" : "External identifier"}
                  </label>
                  <input
                    id="external_identifier"
                    readOnly={isShopify}
                    className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-100 read-only:cursor-not-allowed read-only:bg-slate-100 read-only:text-slate-500"
                    {...settingsForm.register("external_identifier")}
                  />
                </div>

                <div>
                  <label
                    htmlFor="default_language"
                    className="text-sm font-medium text-slate-700"
                  >
                    Default language
                  </label>
                  <select
                    id="default_language"
                    className="mt-2 w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-4 focus:ring-indigo-100"
                    {...settingsForm.register("default_language")}
                  >
                    <option value="en">English</option>
                    <option value="ur">Urdu</option>
                    <option value="ur-Latn">Roman Urdu</option>
                    <option value="auto">Auto detect</option>
                  </select>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                  <p className="text-sm font-medium text-slate-700">
                    AI access preferences
                  </p>
                  <label className="mt-3 flex items-center gap-3 text-sm text-slate-600">
                    <input
                      type="checkbox"
                      className="size-4 rounded border-slate-300 text-indigo-600"
                      {...settingsForm.register("sync_products")}
                    />
                    Product assistance
                  </label>
                  <label className="mt-3 flex items-center gap-3 text-sm text-slate-600">
                    <input
                      type="checkbox"
                      className="size-4 rounded border-slate-300 text-indigo-600"
                      {...settingsForm.register("sync_customers")}
                    />
                    Customer support features
                  </label>
                </div>
              </div>

              {settingsError ? (
                <div className="mt-5 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
                  {settingsError}
                </div>
              ) : null}

              <div className="mt-6 flex justify-end">
                <button
                  type="submit"
                  disabled={updateMutation.isPending}
                  className="inline-flex items-center gap-2 rounded-2xl bg-slate-950 px-5 py-3 text-sm font-semibold text-white transition hover:bg-indigo-600 disabled:opacity-60"
                >
                  {updateMutation.isPending ? (
                    <LoaderCircle className="size-4 animate-spin" />
                  ) : (
                    <Save className="size-4" />
                  )}
                  Save settings
                </button>
              </div>
            </form>
          </section>

          {isShopify ? (
            <section className="rounded-3xl border border-emerald-100 bg-emerald-50/60 p-6 shadow-sm sm:p-8">
              <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
                <div className="flex items-start gap-4">
                  <span className="flex size-12 shrink-0 items-center justify-center rounded-2xl bg-emerald-600 text-white">
                    <LockKeyhole className="size-5" />
                  </span>
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-[0.16em] text-emerald-700">
                      Shopify OAuth
                    </p>
                    <h2 className="mt-2 text-xl font-semibold text-slate-950">
                      Access managed securely
                    </h2>
                    <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-600">
                      Shopify access and refresh tokens are encrypted by the
                      backend. Owners never paste or reveal those secrets in
                      this dashboard.
                    </p>
                  </div>
                </div>
                <span className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-white px-3 py-1.5 text-xs font-semibold text-emerald-700">
                  <CheckCircle2 className="size-3.5" />
                  OAuth connected
                </span>
              </div>

              {credential ? (
                <dl className="mt-6 grid gap-4 rounded-3xl border border-emerald-100 bg-white p-5 text-sm sm:grid-cols-2">
                  <div>
                    <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">
                      Credential type
                    </dt>
                    <dd className="mt-1 font-semibold text-slate-800">
                      {humanizeKey(credential.credential_type)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">
                      Last rotated
                    </dt>
                    <dd className="mt-1 font-semibold text-slate-800">
                      {formatDateTime(credential.last_rotated_at)}
                    </dd>
                  </div>
                  <div className="sm:col-span-2">
                    <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">
                      Encrypted keys present
                    </dt>
                    <dd className="mt-2 flex flex-wrap gap-2">
                      {credential.credential_keys.map((key) => (
                        <span
                          key={key}
                          className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-600"
                        >
                          {key}
                        </span>
                      ))}
                    </dd>
                  </div>
                </dl>
              ) : null}

              <div className="mt-6 flex justify-end">
                <Link
                  to={`/connections/new?connector=shopify&shop=${encodeURIComponent(
                    connection.base_url ?? "",
                  )}`}
                  className="inline-flex items-center gap-2 rounded-2xl border border-emerald-200 bg-white px-4 py-3 text-sm font-semibold text-emerald-700 transition hover:bg-emerald-100"
                >
                  <RefreshCw className="size-4" />
                  Reauthorize Shopify
                </Link>
              </div>
            </section>
          ) : (
            <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
              <div className="flex flex-col gap-4 border-b border-slate-100 pb-6 sm:flex-row sm:items-start sm:justify-between">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-600">
                    Secure credential vault
                  </p>
                  <h2 className="mt-2 text-xl font-semibold text-slate-950">
                    Credentials
                  </h2>
                  <p className="mt-2 text-sm leading-6 text-slate-500">
                    Secret values are encrypted by the backend and are never
                    returned to this dashboard.
                  </p>
                </div>
                {credential ? (
                  <span className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700">
                    <CheckCircle2 className="size-3.5" />
                    Metadata available
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-2 rounded-full border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-700">
                    <AlertCircle className="size-3.5" />
                    Not configured
                  </span>
                )}
              </div>

              {credential ? (
                <div className="mt-6 rounded-2xl border border-slate-200 bg-slate-50 p-5">
                  <dl className="grid gap-4 text-sm sm:grid-cols-2">
                    <div>
                      <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">
                        Credential type
                      </dt>
                      <dd className="mt-1 font-semibold text-slate-800">
                        {humanizeKey(credential.credential_type)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">
                        Last rotated
                      </dt>
                      <dd className="mt-1 font-semibold text-slate-800">
                        {formatDateTime(credential.last_rotated_at)}
                      </dd>
                    </div>
                  </dl>
                </div>
              ) : null}

              <form
                onSubmit={credentialForm.handleSubmit(onSaveCredentials)}
                className="mt-6"
              >
                <div className="grid gap-5 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor="credential_type"
                      className="text-sm font-medium text-slate-700"
                    >
                      Credential type
                    </label>
                    <select
                      id="credential_type"
                      className="mt-2 w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-4 focus:ring-indigo-100"
                      {...credentialForm.register("credential_type")}
                    >
                      <option value="api_token">API token</option>
                      <option value="oauth2">OAuth 2</option>
                      <option value="basic_auth">
                        Basic authentication
                      </option>
                      <option value="custom">Custom</option>
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="expires_at"
                      className="text-sm font-medium text-slate-700"
                    >
                      Expiry date
                    </label>
                    <input
                      id="expires_at"
                      type="datetime-local"
                      className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                      {...credentialForm.register("expires_at")}
                    />
                  </div>
                </div>

                <div className="mt-5 space-y-3">
                  {credentialEntries.fields.map((field, index) => (
                    <div
                      key={field.id}
                      className="grid gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 sm:grid-cols-[1fr_1.4fr_auto]"
                    >
                      <div>
                        <label className="text-xs font-medium uppercase tracking-wide text-slate-500">
                          Credential key
                        </label>
                        <input
                          type="text"
                          placeholder="access_token"
                          className="mt-2 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-indigo-500"
                          {...credentialForm.register(
                            `entries.${index}.key`,
                          )}
                        />
                        {credentialForm.formState.errors.entries?.[index]?.key ? (
                          <p className="mt-1 text-xs text-rose-600">
                            {
                              credentialForm.formState.errors.entries[index]
                                ?.key?.message
                            }
                          </p>
                        ) : null}
                      </div>

                      <div>
                        <label className="text-xs font-medium uppercase tracking-wide text-slate-500">
                          Secret value
                        </label>
                        <input
                          type="password"
                          autoComplete="new-password"
                          placeholder="Enter secret value"
                          className="mt-2 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-indigo-500"
                          {...credentialForm.register(
                            `entries.${index}.value`,
                          )}
                        />
                        {credentialForm.formState.errors.entries?.[index]?.value ? (
                          <p className="mt-1 text-xs text-rose-600">
                            {
                              credentialForm.formState.errors.entries[index]
                                ?.value?.message
                            }
                          </p>
                        ) : null}
                      </div>

                      <button
                        type="button"
                        aria-label="Remove credential row"
                        disabled={credentialEntries.fields.length === 1}
                        onClick={() => credentialEntries.remove(index)}
                        className="self-end rounded-xl border border-slate-200 bg-white p-2.5 text-slate-400 transition hover:border-rose-200 hover:text-rose-600 disabled:cursor-not-allowed disabled:opacity-40"
                      >
                        <X className="size-4" />
                      </button>
                    </div>
                  ))}
                </div>

                <button
                  type="button"
                  onClick={() =>
                    credentialEntries.append({ key: "", value: "" })
                  }
                  className="mt-4 inline-flex items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm font-semibold text-slate-600 transition hover:bg-slate-50"
                >
                  <Plus className="size-4" />
                  Add credential field
                </button>

                {credentialsError ? (
                  <div className="mt-5 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
                    {credentialsError}
                  </div>
                ) : null}

                <div className="mt-6 flex flex-col gap-3 border-t border-slate-100 pt-6 sm:flex-row sm:justify-between">
                  <button
                    type="button"
                    disabled={
                      !credential || disableCredentialsMutation.isPending
                    }
                    onClick={() => {
                      const confirmed = window.confirm(
                        "Disable the stored credentials for this connection?",
                      );
                      if (confirmed) {
                        void runAction(() =>
                          disableCredentialsMutation.mutateAsync(),
                        );
                      }
                    }}
                    className="inline-flex items-center justify-center gap-2 rounded-2xl border border-rose-200 px-4 py-3 text-sm font-semibold text-rose-600 transition hover:bg-rose-50 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <Trash2 className="size-4" />
                    Disable stored credentials
                  </button>

                  <button
                    type="submit"
                    disabled={credentialsMutation.isPending}
                    className="inline-flex items-center justify-center gap-2 rounded-2xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-60"
                  >
                    {credentialsMutation.isPending ? (
                      <LoaderCircle className="size-4 animate-spin" />
                    ) : (
                      <KeyRound className="size-4" />
                    )}
                    Save or rotate credentials
                  </button>
                </div>
              </form>
            </section>
          )}

          <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
            <div className="flex flex-col gap-4 border-b border-slate-100 pb-6 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-600">
                  Permission bootstrap
                </p>
                <h2 className="mt-2 text-xl font-semibold text-slate-950">
                  Capability policies
                </h2>
                <p className="mt-2 text-sm text-slate-500">
                  Synchronize safe policies supported by this connector before
                  enabling agent actions.
                </p>
              </div>
              <button
                type="button"
                disabled={syncMutation.isPending}
                onClick={() =>
                  void runAction(() => syncMutation.mutateAsync())
                }
                className="inline-flex items-center justify-center gap-2 rounded-2xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60"
              >
                <RefreshCw
                  className={`size-4 ${
                    syncMutation.isPending ? "animate-spin" : ""
                  }`}
                />
                Synchronize policies
              </button>
            </div>

            {policies.length > 0 ? (
              <div className="mt-6 grid gap-4 sm:grid-cols-3">
                <article className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                  <p className="text-2xl font-semibold text-slate-950">
                    {policies.length}
                  </p>
                  <p className="mt-1 text-xs font-medium uppercase tracking-wide text-slate-500">
                    Supported
                  </p>
                </article>
                <article className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4">
                  <p className="text-2xl font-semibold text-emerald-700">
                    {policies.filter((policy) => policy.is_enabled).length}
                  </p>
                  <p className="mt-1 text-xs font-medium uppercase tracking-wide text-emerald-600">
                    Enabled
                  </p>
                </article>
                <article className="rounded-2xl border border-indigo-200 bg-indigo-50 p-4">
                  <p className="text-2xl font-semibold text-indigo-700">
                    {policies.filter(
                      (policy) =>
                        policy.is_enabled &&
                        policy.execution_mode !== "direct",
                    ).length}
                  </p>
                  <p className="mt-1 text-xs font-medium uppercase tracking-wide text-indigo-600">
                    Protected actions
                  </p>
                </article>
              </div>
            ) : null}

            {policiesQuery.isLoading ? (
              <div className="py-10 text-center text-sm text-slate-500">
                Loading capability policies...
              </div>
            ) : policiesQuery.error ? (
              <div className="mt-6 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
                {getApiErrorMessage(
                  policiesQuery.error,
                  "Capability policies could not be loaded.",
                )}
              </div>
            ) : policies.length === 0 ? (
              <div className="py-10 text-center">
                <ShieldCheck className="mx-auto size-8 text-slate-300" />
                <p className="mt-3 text-sm font-medium text-slate-700">
                  No policies have been synchronized.
                </p>
              </div>
            ) : (
              <div className="mt-6 grid gap-4 xl:grid-cols-2">
                {policies.map((policy) => (
                  <CapabilityPolicyCard
                    key={policy.id}
                    policy={policy}
                    isSaving={updatingPolicyId === policy.id}
                    error={policyErrors[policy.id]}
                    onUpdate={(payload) =>
                      updateCapabilityPolicy(
                        policy.capability_definition_id,
                        policy.id,
                        payload,
                      )
                    }
                  />
                ))}
              </div>
            )}

            {syncMutation.data ? (
              <div className="mt-5 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-700">
                {syncMutation.data.total_supported_capabilities} supported
                capabilities found; {syncMutation.data.created_policies} new
                policies created.
              </div>
            ) : null}
          </section>
        </div>

        <aside className="space-y-5">
          <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex size-11 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
              {isShopify ? (
                <Store className="size-5" />
              ) : (
                <Link2 className="size-5" />
              )}
            </div>
            <p className="mt-5 text-xs font-semibold uppercase tracking-[0.16em] text-indigo-600">
              Connector
            </p>
            <h2 className="mt-3 text-lg font-semibold text-slate-950">
              {connectorQuery.data?.name ?? "Loading connector..."}
            </h2>
            <p className="mt-2 text-sm leading-6 text-slate-500">
              {connectorQuery.data?.description ??
                "Connector metadata is not available."}
            </p>
            <dl className="mt-5 space-y-4 text-sm">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">
                  Connector key
                </dt>
                <dd className="mt-1 font-semibold text-slate-800">
                  {connectorQuery.data?.key ?? "—"}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">
                  Last synchronized
                </dt>
                <dd className="mt-1 font-semibold text-slate-800">
                  {formatDateTime(connection.last_synced_at)}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">
                  Created
                </dt>
                <dd className="mt-1 font-semibold text-slate-800">
                  {formatDateTime(connection.created_at)}
                </dd>
              </div>
            </dl>
          </section>

          <section className="rounded-3xl border border-indigo-100 bg-indigo-50/70 p-6">
            <div className="flex size-11 items-center justify-center rounded-2xl bg-indigo-600 text-white">
              <Link2 className="size-5" />
            </div>
            <h2 className="mt-5 text-lg font-semibold text-slate-950">
              Verify connectivity
            </h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              Verification checks the saved credentials and remote-system
              access.
            </p>
            <button
              type="button"
              disabled={verifyMutation.isPending}
              onClick={() =>
                void runAction(() => verifyMutation.mutateAsync())
              }
              className="mt-5 inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-slate-950 px-4 py-3 text-sm font-semibold text-white transition hover:bg-indigo-600 disabled:opacity-60"
            >
              {verifyMutation.isPending ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <CheckCircle2 className="size-4" />
              )}
              Verify connection
            </button>

            {verificationResult ? (
              <div
                className={`mt-4 rounded-2xl border p-4 text-sm ${
                  verificationResult.verification_status === "verified"
                    ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                    : "border-rose-200 bg-rose-50 text-rose-700"
                }`}
              >
                <p className="font-semibold">
                  {verificationResult.verification_status === "verified"
                    ? "Verification successful"
                    : "Verification failed"}
                </p>
                <p className="mt-1 leading-6">
                  {verificationResult.message}
                </p>
              </div>
            ) : null}
          </section>

          {actionError ? (
            <div className="rounded-3xl border border-rose-200 bg-rose-50 p-5 text-sm text-rose-700">
              {actionError}
            </div>
          ) : null}

          <section className="rounded-3xl border border-rose-200 bg-white p-6 shadow-sm">
            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-rose-600">
              Danger zone
            </p>
            <h2 className="mt-3 text-lg font-semibold text-slate-950">
              Disconnect system
            </h2>
            <p className="mt-2 text-sm leading-6 text-slate-500">
              This disables the connection while preserving its historical
              records.
            </p>
            <button
              type="button"
              disabled={disconnectMutation.isPending}
              onClick={() => {
                const confirmed = window.confirm(
                  `Disconnect "${connection.name}"?`,
                );
                if (confirmed) {
                  void runAction(() => disconnectMutation.mutateAsync());
                }
              }}
              className="mt-5 inline-flex w-full items-center justify-center gap-2 rounded-2xl border border-rose-200 px-4 py-3 text-sm font-semibold text-rose-600 transition hover:bg-rose-50 disabled:opacity-60"
            >
              {disconnectMutation.isPending ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <Unplug className="size-4" />
              )}
              Disconnect
            </button>
          </section>
        </aside>
      </div>
    </div>
  );
}
