import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  LoaderCircle,
  RefreshCw,
  Store,
} from "lucide-react";
import { useEffect, useMemo } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { PageHeader } from "../components/ui/PageHeader";
import { getApiErrorMessage } from "../lib/errors";
import { queryClient } from "../lib/queryClient";
import { connectionService } from "../services/connectionService";

const ERROR_MESSAGES: Record<
  string,
  { title: string; description: string }
> = {
  invalid_callback: {
    title: "Shopify response could not be verified",
    description:
      "The authorization response was invalid, changed or expired. Start a fresh Shopify connection and approve it in the same browser.",
  },
  authorization_expired: {
    title: "Shopify authorization expired",
    description:
      "The secure installation session is no longer active. Start the connection again to create a fresh authorization request.",
  },
  store_already_connected: {
    title: "This store is already connected",
    description:
      "The Shopify store is already linked to an EngagePilot organization. Review the existing connection instead of installing it again.",
  },
  authorization_revoked: {
    title: "Permission was not available",
    description:
      "Your EngagePilot organization access changed before the installation completed. Sign in with an owner or admin account and try again.",
  },
  connection_failed: {
    title: "Shopify connection could not be completed",
    description:
      "Shopify approved the request, but EngagePilot could not finish saving or verifying the store. Review the backend log and retry with a fresh authorization.",
  },
};

export function ShopifyConnectionResultPage() {
  const [searchParams] = useSearchParams();
  const status = searchParams.get("status") ?? "error";
  const connectionId = searchParams.get("connection_id") ?? "";
  const shopDomain = searchParams.get("shop") ?? "";
  const errorCode = searchParams.get("error") ?? "connection_failed";
  const isSuccess = status === "success";

  const connectionQuery = useQuery({
    queryKey: ["connection", connectionId],
    queryFn: () => connectionService.getConnection(connectionId),
    enabled: isSuccess && Boolean(connectionId),
    retry: 1,
  });

  useEffect(() => {
    if (!isSuccess) {
      return;
    }

    void queryClient.invalidateQueries({
      queryKey: ["connections"],
    });
  }, [isSuccess]);

  const errorContent = useMemo(
    () =>
      ERROR_MESSAGES[errorCode] ?? {
        title: "Shopify connection was not completed",
        description:
          "A safe error response was returned. Start a fresh Shopify authorization and review the backend log if the problem continues.",
      },
    [errorCode],
  );

  return (
    <div>
      <PageHeader
        eyebrow="Shopify installation"
        title={
          isSuccess
            ? "Shopify store connected"
            : "Shopify connection needs attention"
        }
        description={
          isSuccess
            ? "Shopify approved EngagePilot and the encrypted store connection is ready in your owner workspace."
            : "No OAuth code, access token or secret is shown on this page."
        }
      />

      <section className="mx-auto mt-10 max-w-3xl rounded-[2rem] border border-slate-200 bg-white p-6 text-center shadow-sm sm:p-10">
        {isSuccess ? (
          <>
            <span className="mx-auto flex size-20 items-center justify-center rounded-[1.75rem] bg-emerald-50 text-emerald-600">
              <CheckCircle2 className="size-10" />
            </span>
            <h1 className="mt-6 text-2xl font-semibold tracking-tight text-slate-950">
              Connection ready
            </h1>
            <p className="mx-auto mt-3 max-w-xl text-sm leading-7 text-slate-600">
              {shopDomain
                ? `${shopDomain} is now connected through secure Shopify OAuth.`
                : "Your Shopify store is now connected through secure OAuth."}
            </p>

            {connectionQuery.isLoading ? (
              <div className="mt-6 inline-flex items-center gap-2 rounded-2xl bg-slate-50 px-4 py-3 text-sm text-slate-600">
                <LoaderCircle className="size-4 animate-spin" />
                Loading connection details...
              </div>
            ) : null}

            {connectionQuery.data ? (
              <div className="mx-auto mt-7 max-w-xl rounded-3xl border border-slate-200 bg-slate-50 p-5 text-left">
                <div className="flex items-start gap-4">
                  <span className="flex size-12 shrink-0 items-center justify-center rounded-2xl bg-indigo-600 text-white">
                    <Store className="size-5" />
                  </span>
                  <div className="min-w-0">
                    <p className="font-semibold text-slate-950">
                      {connectionQuery.data.name}
                    </p>
                    <p className="mt-1 truncate text-sm text-slate-500">
                      {connectionQuery.data.base_url ?? shopDomain}
                    </p>
                    <span className="mt-3 inline-flex rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
                      Connected
                    </span>
                  </div>
                </div>
              </div>
            ) : null}

            {connectionQuery.error ? (
              <div className="mt-6 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
                The installation succeeded, but the connection details could
                not be loaded yet. {getApiErrorMessage(connectionQuery.error)}
              </div>
            ) : null}

            <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row">
              {connectionId ? (
                <Link
                  to={`/connections/${connectionId}`}
                  className="inline-flex items-center justify-center gap-2 rounded-2xl bg-slate-950 px-5 py-3 text-sm font-semibold text-white transition hover:bg-indigo-600"
                >
                  Manage connected store
                  <ArrowRight className="size-4" />
                </Link>
              ) : null}
              <Link
                to="/connections"
                className="inline-flex items-center justify-center rounded-2xl border border-slate-200 px-5 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
              >
                View all connections
              </Link>
            </div>
          </>
        ) : (
          <>
            <span className="mx-auto flex size-20 items-center justify-center rounded-[1.75rem] bg-amber-50 text-amber-600">
              <AlertTriangle className="size-10" />
            </span>
            <h1 className="mt-6 text-2xl font-semibold tracking-tight text-slate-950">
              {errorContent.title}
            </h1>
            <p className="mx-auto mt-3 max-w-xl text-sm leading-7 text-slate-600">
              {errorContent.description}
            </p>
            <p className="mt-4 text-xs font-medium uppercase tracking-[0.14em] text-slate-400">
              Error code: {errorCode}
            </p>
            <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row">
              <Link
                to={`/connections/new?connector=shopify${
                  shopDomain
                    ? `&shop=${encodeURIComponent(shopDomain)}`
                    : ""
                }`}
                className="inline-flex items-center justify-center gap-2 rounded-2xl bg-slate-950 px-5 py-3 text-sm font-semibold text-white transition hover:bg-indigo-600"
              >
                <RefreshCw className="size-4" />
                Start fresh authorization
              </Link>
              <Link
                to="/connections"
                className="inline-flex items-center justify-center rounded-2xl border border-slate-200 px-5 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
              >
                Back to connections
              </Link>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
