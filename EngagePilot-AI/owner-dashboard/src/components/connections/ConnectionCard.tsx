import {
  ArrowUpRight,
  Cable,
  Globe2,
  KeyRound,
  Store,
} from "lucide-react";
import { Link } from "react-router-dom";

import { formatDateTime } from "../../lib/format";
import type {
  ConnectedSystem,
  ConnectorDefinition,
} from "../../types/connections";
import { ConnectionStatusBadge } from "./ConnectionStatusBadge";

interface ConnectionCardProps {
  connection: ConnectedSystem;
  connector: ConnectorDefinition | undefined;
}

export function ConnectionCard({
  connection,
  connector,
}: ConnectionCardProps) {
  const isShopify = Boolean(
    connector &&
      (connector.key.toLowerCase() === "shopify" ||
        connector.name.toLowerCase().includes("shopify")),
  );
  const ConnectorIcon = isShopify ? Store : Cable;

  return (
    <article className="group rounded-3xl border border-slate-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-lg hover:shadow-indigo-100/40">
      <div className="flex items-start justify-between gap-4">
        <div className="flex min-w-0 items-center gap-3">
          <span className="flex size-11 shrink-0 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
            <ConnectorIcon className="size-5" />
          </span>
          <div className="min-w-0">
            <h2 className="truncate text-base font-semibold text-slate-950">
              {connection.name}
            </h2>
            <p className="mt-0.5 truncate text-xs text-slate-500">
              {connector?.name ?? "Unknown connector"}
            </p>
          </div>
        </div>
        <ConnectionStatusBadge status={connection.status} />
      </div>

      <dl className="mt-6 space-y-3 text-sm">
        <div className="flex items-start gap-3">
          <Globe2 className="mt-0.5 size-4 shrink-0 text-slate-400" />
          <div className="min-w-0">
            <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">
              {isShopify ? "Shopify store" : "Base URL"}
            </dt>
            <dd className="mt-1 truncate font-medium text-slate-700">
              {connection.base_url ?? "Not configured"}
            </dd>
          </div>
        </div>

        <div className="flex items-start gap-3">
          <KeyRound className="mt-0.5 size-4 shrink-0 text-slate-400" />
          <div className="min-w-0">
            <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">
              {isShopify ? "Verified shop ID" : "External identifier"}
            </dt>
            <dd className="mt-1 truncate font-medium text-slate-700">
              {connection.external_identifier ?? "Not verified yet"}
            </dd>
          </div>
        </div>
      </dl>

      <div className="mt-6 flex items-center justify-between border-t border-slate-100 pt-4">
        <p className="text-xs text-slate-400">
          Updated {formatDateTime(connection.updated_at)}
        </p>
        <Link
          to={`/connections/${connection.id}`}
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-indigo-600 transition group-hover:text-indigo-700"
        >
          Manage
          <ArrowUpRight className="size-4" />
        </Link>
      </div>
    </article>
  );
}
