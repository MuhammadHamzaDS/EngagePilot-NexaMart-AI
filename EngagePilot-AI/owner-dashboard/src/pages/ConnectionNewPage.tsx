import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowRight,
  Cable,
  LoaderCircle,
  LockKeyhole,
  ShieldCheck,
  Store,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import {
  Link,
  useNavigate,
  useSearchParams,
} from "react-router-dom";
import { z } from "zod";

import { PageHeader } from "../components/ui/PageHeader";
import { useOrganizationId } from "../hooks/useOrganizationId";
import { getApiErrorMessage } from "../lib/errors";
import { queryClient } from "../lib/queryClient";
import { connectionService } from "../services/connectionService";
import type { ConnectorDefinition } from "../types/connections";

const connectionFormSchema = z.object({
  connector_definition_id: z
    .string()
    .uuid("Select a valid store platform."),
  name: z.string().trim().max(160),
  external_identifier: z.string().trim().max(255),
  base_url: z.string().trim().max(500),
  default_language: z.string().trim().min(2).max(30),
  sync_products: z.boolean(),
  sync_customers: z.boolean(),
});

type ConnectionFormValues = z.infer<
  typeof connectionFormSchema
>;

function isShopifyConnector(
  connector: ConnectorDefinition | undefined,
): boolean {
  if (!connector) {
    return false;
  }

  return (
    connector.key.toLowerCase() === "shopify" ||
    connector.name.toLowerCase().includes("shopify")
  );
}

function isCompleteUrl(value: string): boolean {
  try {
    const parsed = new URL(value);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

export function ConnectionNewPage() {
  const navigate = useNavigate();
  const organizationId = useOrganizationId();
  const [searchParams] = useSearchParams();
  const [serverError, setServerError] = useState<string | null>(null);
  const appliedQueryDefaults = useRef(false);

  const connectorsQuery = useQuery({
    queryKey: ["connector-definitions"],
    queryFn: () =>
      connectionService.listConnectorDefinitions({
        limit: 100,
        active_only: true,
      }),
  });

  const {
    register,
    handleSubmit,
    control,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<ConnectionFormValues>({
    resolver: zodResolver(connectionFormSchema),
    defaultValues: {
      connector_definition_id: "",
      name: "",
      external_identifier: "",
      base_url: "",
      default_language: "en",
      sync_products: true,
      sync_customers: true,
    },
  });

  const selectedConnectorId = useWatch({
    control,
    name: "connector_definition_id",
  });
  const selectedConnector = useMemo(
    () =>
      connectorsQuery.data?.items.find(
        (connector) => connector.id === selectedConnectorId,
      ),
    [connectorsQuery.data, selectedConnectorId],
  );
  const isShopify = isShopifyConnector(selectedConnector);

  useEffect(() => {
    if (appliedQueryDefaults.current || !connectorsQuery.data) {
      return;
    }

    const requestedConnector = searchParams.get("connector")?.toLowerCase();
    const requestedShop = searchParams.get("shop") ?? "";

    if (requestedConnector === "shopify") {
      const shopifyConnector = connectorsQuery.data.items.find(
        (connector) => isShopifyConnector(connector),
      );

      if (shopifyConnector) {
        setValue("connector_definition_id", shopifyConnector.id, {
          shouldValidate: true,
        });
      }
    }

    if (requestedShop) {
      setValue("base_url", requestedShop);
    }

    appliedQueryDefaults.current = true;
  }, [connectorsQuery.data, searchParams, setValue]);

  const createMutation = useMutation({
    mutationFn: (values: ConnectionFormValues) => {
      if (!organizationId) {
        throw new Error("No organization is selected.");
      }

      return connectionService.createConnection(organizationId, {
        connector_definition_id: values.connector_definition_id,
        name: values.name,
        external_identifier: values.external_identifier || null,
        base_url: values.base_url || null,
        settings: {
          default_language: values.default_language,
          sync_products: values.sync_products,
          sync_customers: values.sync_customers,
        },
      });
    },
    onSuccess: async (connection) => {
      await queryClient.invalidateQueries({
        queryKey: ["connections", organizationId],
      });

      navigate(`/connections/${connection.id}`, {
        replace: true,
      });
    },
  });

  const shopifyMutation = useMutation({
    mutationFn: (shopDomain: string) => {
      if (!organizationId) {
        throw new Error("No organization is selected.");
      }

      return connectionService.startShopifyAuthorization({
        organization_id: organizationId,
        shop_domain: shopDomain,
      });
    },
    onSuccess: (authorization) => {
      window.location.assign(
        authorization.launch_url || authorization.authorization_url,
      );
    },
  });

  const onSubmit = async (values: ConnectionFormValues) => {
    setServerError(null);

    try {
      if (isShopify) {
        if (!values.base_url.trim()) {
          throw new Error("Enter your permanent Shopify store address.");
        }

        await shopifyMutation.mutateAsync(values.base_url.trim());
        return;
      }

      if (values.name.trim().length < 2) {
        throw new Error(
          "Connection name must contain at least 2 characters.",
        );
      }

      if (values.base_url && !isCompleteUrl(values.base_url)) {
        throw new Error(
          "Enter a complete API URL such as https://api.store.com.",
        );
      }

      await createMutation.mutateAsync(values);
    } catch (error) {
      setServerError(
        getApiErrorMessage(
          error,
          isShopify
            ? "Shopify authorization could not be started."
            : "The connection could not be created.",
        ),
      );
    }
  };

  const isPending =
    isSubmitting ||
    createMutation.isPending ||
    shopifyMutation.isPending;

  return (
    <div>
      <PageHeader
        eyebrow="Store onboarding"
        title={
          isShopify
            ? "Connect your Shopify store"
            : "Add a store connection"
        }
        description={
          isShopify
            ? "Enter the permanent .myshopify.com address, then approve EngagePilot inside Shopify. No access token is entered in this dashboard."
            : "Add your system details first. Credentials and connectivity are configured securely after creation."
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
        <form
          onSubmit={handleSubmit(onSubmit)}
          className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8"
        >
          <div className="grid gap-5 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label
                htmlFor="connector_definition_id"
                className="text-sm font-medium text-slate-700"
              >
                Store platform
              </label>
              <select
                id="connector_definition_id"
                disabled={connectorsQuery.isLoading}
                className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-950 outline-none transition focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-100 disabled:opacity-60"
                {...register("connector_definition_id")}
              >
                <option value="">
                  {connectorsQuery.isLoading
                    ? "Loading platforms..."
                    : "Select your store platform"}
                </option>
                {(connectorsQuery.data?.items ?? []).map(
                  (connector) => (
                    <option key={connector.id} value={connector.id}>
                      {connector.name}
                    </option>
                  ),
                )}
              </select>
              {errors.connector_definition_id ? (
                <p className="mt-2 text-sm text-rose-600">
                  {errors.connector_definition_id.message}
                </p>
              ) : null}
              {connectorsQuery.error ? (
                <p className="mt-2 text-sm text-rose-600">
                  {getApiErrorMessage(
                    connectorsQuery.error,
                    "Store platforms could not be loaded.",
                  )}
                </p>
              ) : null}
            </div>

            {isShopify ? (
              <>
                <div className="sm:col-span-2">
                  <label
                    htmlFor="base_url"
                    className="text-sm font-medium text-slate-700"
                  >
                    Shopify store address
                  </label>
                  <div className="relative mt-2">
                    <Store className="pointer-events-none absolute left-4 top-1/2 size-5 -translate-y-1/2 text-slate-400" />
                    <input
                      id="base_url"
                      type="text"
                      autoComplete="url"
                      placeholder="your-store.myshopify.com"
                      className="w-full rounded-2xl border border-slate-200 bg-slate-50 py-3 pl-12 pr-4 text-sm text-slate-950 outline-none transition focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                      {...register("base_url")}
                    />
                  </div>
                  <p className="mt-2 text-xs leading-5 text-slate-500">
                    Use the permanent Shopify address ending in
                    <span className="mx-1 font-semibold text-slate-700">
                      .myshopify.com
                    </span>
                    rather than your public custom domain.
                  </p>
                </div>

                <div className="sm:col-span-2 rounded-3xl border border-emerald-100 bg-emerald-50 p-5">
                  <div className="flex items-start gap-4">
                    <span className="flex size-11 shrink-0 items-center justify-center rounded-2xl bg-emerald-600 text-white">
                      <LockKeyhole className="size-5" />
                    </span>
                    <div>
                      <h2 className="font-semibold text-emerald-950">
                        Secure Shopify approval
                      </h2>
                      <p className="mt-1 text-sm leading-6 text-emerald-800">
                        EngagePilot sends you to Shopify to review permissions.
                        Shopify returns the approved access securely and the
                        backend stores it encrypted.
                      </p>
                    </div>
                  </div>
                </div>
              </>
            ) : (
              <>
                <div className="sm:col-span-2">
                  <label
                    htmlFor="name"
                    className="text-sm font-medium text-slate-700"
                  >
                    Connection name
                  </label>
                  <input
                    id="name"
                    type="text"
                    placeholder="Production Ecommerce Store"
                    className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-950 outline-none transition focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                    {...register("name")}
                  />
                </div>

                <div>
                  <label
                    htmlFor="base_url"
                    className="text-sm font-medium text-slate-700"
                  >
                    Store API URL
                  </label>
                  <input
                    id="base_url"
                    type="url"
                    placeholder="https://api.yourstore.com"
                    className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-950 outline-none transition focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                    {...register("base_url")}
                  />
                </div>

                <div>
                  <label
                    htmlFor="external_identifier"
                    className="text-sm font-medium text-slate-700"
                  >
                    Store reference
                  </label>
                  <input
                    id="external_identifier"
                    type="text"
                    placeholder="Optional internal store reference"
                    className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-950 outline-none transition focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                    {...register("external_identifier")}
                  />
                </div>

                <div>
                  <label
                    htmlFor="default_language"
                    className="text-sm font-medium text-slate-700"
                  >
                    Customer language
                  </label>
                  <select
                    id="default_language"
                    className="mt-2 w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-800 outline-none focus:border-indigo-500 focus:ring-4 focus:ring-indigo-100"
                    {...register("default_language")}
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
                      className="size-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                      {...register("sync_products")}
                    />
                    Allow product assistance
                  </label>
                  <label className="mt-3 flex items-center gap-3 text-sm text-slate-600">
                    <input
                      type="checkbox"
                      className="size-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                      {...register("sync_customers")}
                    />
                    Allow customer support features
                  </label>
                </div>
              </>
            )}
          </div>

          {serverError ? (
            <div className="mt-6 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
              {serverError}
            </div>
          ) : null}

          <div className="mt-8 flex flex-col-reverse gap-3 border-t border-slate-100 pt-6 sm:flex-row sm:justify-end">
            <Link
              to="/connections"
              className="inline-flex items-center justify-center rounded-2xl border border-slate-200 px-5 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
            >
              Cancel
            </Link>
            <button
              type="submit"
              disabled={isPending || !organizationId}
              className="inline-flex items-center justify-center gap-2 rounded-2xl bg-slate-950 px-5 py-3 text-sm font-semibold text-white transition hover:bg-indigo-600 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isPending ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : isShopify ? (
                <ArrowRight className="size-4" />
              ) : (
                <Cable className="size-4" />
              )}
              {isShopify
                ? "Continue to Shopify"
                : "Create connection"}
            </button>
          </div>
        </form>

        <aside className="space-y-4">
          <section className="rounded-3xl border border-indigo-100 bg-indigo-50/70 p-6">
            <span className="flex size-11 items-center justify-center rounded-2xl bg-indigo-600 text-white">
              <ShieldCheck className="size-5" />
            </span>
            <h2 className="mt-5 text-lg font-semibold text-slate-950">
              {isShopify ? "Shopify OAuth flow" : "Connection flow"}
            </h2>
            <ol className="mt-4 space-y-3 text-sm leading-6 text-slate-600">
              {isShopify ? (
                <>
                  <li>1. Enter the permanent Shopify store address.</li>
                  <li>2. Review permissions inside Shopify Admin.</li>
                  <li>3. Install EngagePilot for the selected store.</li>
                  <li>4. Return here with the store connected.</li>
                </>
              ) : (
                <>
                  <li>1. Add the system name and API URL.</li>
                  <li>2. Store credentials in the encrypted vault.</li>
                  <li>3. Verify remote-system connectivity.</li>
                  <li>4. Enable supported AI capabilities.</li>
                </>
              )}
            </ol>
          </section>

          {selectedConnector ? (
            <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-600">
                Selected platform
              </p>
              <h2 className="mt-3 text-lg font-semibold text-slate-950">
                {selectedConnector.name}
              </h2>
              <p className="mt-2 text-sm leading-6 text-slate-600">
                {selectedConnector.description ??
                  "No connector description is available."}
              </p>
              {isShopify ? (
                <div className="mt-5 rounded-2xl border border-emerald-100 bg-emerald-50 p-4 text-sm leading-6 text-emerald-700">
                  Access tokens and technical credential fields are hidden.
                  Shopify approval manages the connection securely.
                </div>
              ) : null}
            </section>
          ) : null}
        </aside>
      </div>
    </div>
  );
}
