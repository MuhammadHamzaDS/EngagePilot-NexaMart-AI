import {
  AlertTriangle,
  CheckCircle2,
  LoaderCircle,
  LockKeyhole,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

import { humanizeKey } from "../../lib/format";
import type {
  ConnectionCapabilityPolicy,
  ConnectionCapabilityPolicyUpdate,
  ExecutionMode,
} from "../../types/connections";

const executionModeLabels: Record<ExecutionMode, string> = {
  disabled: "Disabled",
  direct: "Direct",
  customer_confirmation: "Customer confirmation",
  owner_approval: "Owner confirmation",
};

interface CapabilityPolicyCardProps {
  policy: ConnectionCapabilityPolicy;
  isSaving: boolean;
  error?: string | null;
  onUpdate(payload: ConnectionCapabilityPolicyUpdate): Promise<void>;
}

function isHighRiskWrite(policy: ConnectionCapabilityPolicy): boolean {
  const capability = policy.capability_definition;

  return (
    capability.action_type.toLowerCase() === "write" &&
    capability.risk_level.toLowerCase() === "high"
  );
}

function allowedModes(
  policy: ConnectionCapabilityPolicy,
): Exclude<ExecutionMode, "disabled">[] {
  const riskLevel =
    policy.capability_definition.risk_level.toLowerCase();

  if (riskLevel === "critical") {
    return ["owner_approval"];
  }

  if (isHighRiskWrite(policy)) {
    return ["customer_confirmation", "owner_approval"];
  }

  return [
    "direct",
    "customer_confirmation",
    "owner_approval",
  ];
}

function recommendedMode(
  policy: ConnectionCapabilityPolicy,
): Exclude<ExecutionMode, "disabled"> {
  const capability = policy.capability_definition;
  const key = capability.key.toLowerCase();
  const actionType = capability.action_type.toLowerCase();
  const riskLevel = capability.risk_level.toLowerCase();
  const backendDefault = capability.default_execution_mode;
  const availableModes = allowedModes(policy);

  if (riskLevel === "critical") {
    return "owner_approval";
  }

  if (key.startsWith("cart.") || key.startsWith("checkout.")) {
    return "customer_confirmation";
  }

  if (actionType === "read") {
    return "direct";
  }

  if (riskLevel === "high") {
    return "owner_approval";
  }

  if (actionType === "write") {
    return "customer_confirmation";
  }

  if (
    backendDefault !== "disabled" &&
    availableModes.includes(
      backendDefault as Exclude<ExecutionMode, "disabled">,
    )
  ) {
    return backendDefault as Exclude<ExecutionMode, "disabled">;
  }

  return availableModes[0];
}

function riskBadgeClass(riskLevel: string): string {
  switch (riskLevel.toLowerCase()) {
    case "critical":
      return "border-rose-200 bg-rose-50 text-rose-700";
    case "high":
      return "border-orange-200 bg-orange-50 text-orange-700";
    case "medium":
      return "border-amber-200 bg-amber-50 text-amber-700";
    default:
      return "border-slate-200 bg-slate-50 text-slate-600";
  }
}

export function CapabilityPolicyCard({
  policy,
  isSaving,
  error,
  onUpdate,
}: CapabilityPolicyCardProps) {
  const capability = policy.capability_definition;
  const recommendation = recommendedMode(policy);
  const modes = allowedModes(policy);
  const isRecommended =
    policy.is_enabled && policy.execution_mode === recommendation;

  const toggleCapability = async () => {
    if (policy.is_enabled) {
      await onUpdate({
        is_enabled: false,
        execution_mode: "disabled",
      });
      return;
    }

    await onUpdate({
      is_enabled: true,
      execution_mode: recommendation,
    });
  };

  const changeMode = async (executionMode: ExecutionMode) => {
    await onUpdate({
      is_enabled: executionMode !== "disabled",
      execution_mode: executionMode,
    });
  };

  return (
    <article className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-200 hover:shadow-md">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full border border-indigo-100 bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700">
              {humanizeKey(capability.module_key)}
            </span>
            <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-600">
              {humanizeKey(capability.action_type)}
            </span>
            <span
              className={`rounded-full border px-2.5 py-1 text-xs font-semibold ${riskBadgeClass(
                capability.risk_level,
              )}`}
            >
              {humanizeKey(capability.risk_level)} risk
            </span>
          </div>

          <h3 className="mt-4 text-base font-semibold text-slate-950">
            {capability.name}
          </h3>
          <p className="mt-1 font-mono text-xs text-slate-500">
            {capability.key}
          </p>
          <p className="mt-3 text-sm leading-6 text-slate-600">
            {capability.description ??
              "Control whether the agent may use this capability and whether a confirmation is required before execution."}
          </p>
        </div>

        <button
          type="button"
          role="switch"
          aria-checked={policy.is_enabled}
          aria-label={`${policy.is_enabled ? "Disable" : "Enable"} ${capability.name}`}
          disabled={isSaving}
          onClick={() => void toggleCapability()}
          className={`relative inline-flex h-8 w-14 shrink-0 items-center rounded-full transition disabled:cursor-not-allowed disabled:opacity-60 ${
            policy.is_enabled ? "bg-emerald-500" : "bg-slate-300"
          }`}
        >
          <span
            className={`inline-flex size-6 items-center justify-center rounded-full bg-white shadow-sm transition ${
              policy.is_enabled ? "translate-x-7" : "translate-x-1"
            }`}
          >
            {isSaving ? (
              <LoaderCircle className="size-3.5 animate-spin text-slate-500" />
            ) : policy.is_enabled ? (
              <CheckCircle2 className="size-3.5 text-emerald-600" />
            ) : (
              <LockKeyhole className="size-3.5 text-slate-400" />
            )}
          </span>
        </button>
      </div>

      <div className="mt-5 grid gap-4 border-t border-slate-100 pt-5 lg:grid-cols-[1fr_auto] lg:items-end">
        <div>
          <label
            htmlFor={`execution-mode-${policy.id}`}
            className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-500"
          >
            Execution mode
          </label>
          <select
            id={`execution-mode-${policy.id}`}
            value={policy.execution_mode}
            disabled={isSaving}
            onChange={(event) =>
              void changeMode(event.target.value as ExecutionMode)
            }
            className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm font-medium text-slate-800 outline-none transition focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-100 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <option value="disabled">Disabled</option>
            {modes.map((mode) => (
              <option key={mode} value={mode}>
                {executionModeLabels[mode]}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          disabled={isSaving || isRecommended}
          onClick={() =>
            void changeMode(recommendation)
          }
          className="inline-flex items-center justify-center gap-2 rounded-2xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-sm font-semibold text-indigo-700 transition hover:bg-indigo-100 disabled:cursor-not-allowed disabled:border-slate-200 disabled:bg-slate-50 disabled:text-slate-400"
        >
          <Sparkles className="size-4" />
          {isRecommended
            ? "Recommended mode active"
            : `Use ${executionModeLabels[recommendation]}`}
        </button>
      </div>

      <div
        className={`mt-4 flex items-start gap-3 rounded-2xl border p-4 text-sm leading-6 ${
          policy.is_enabled
            ? "border-emerald-100 bg-emerald-50 text-emerald-700"
            : "border-slate-200 bg-slate-50 text-slate-600"
        }`}
      >
        {policy.is_enabled ? (
          <ShieldCheck className="mt-0.5 size-4 shrink-0" />
        ) : (
          <AlertTriangle className="mt-0.5 size-4 shrink-0" />
        )}
        <p>
          {policy.is_enabled
            ? `${executionModeLabels[policy.execution_mode]} is enforced before the connector executes this action.`
            : "The agent is blocked from using this capability on this connection."}
        </p>
      </div>

      {error ? (
        <div className="mt-4 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error}
        </div>
      ) : null}
    </article>
  );
}
