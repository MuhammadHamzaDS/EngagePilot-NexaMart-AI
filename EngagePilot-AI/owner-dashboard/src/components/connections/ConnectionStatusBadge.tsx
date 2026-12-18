import {
  AlertTriangle,
  CheckCircle2,
  Clock3,
  PowerOff,
} from "lucide-react";

import { cn } from "../../lib/utils";
import type { ConnectionStatus } from "../../types/connections";

const styles: Record<
  ConnectionStatus,
  {
    label: string;
    className: string;
    icon: typeof Clock3;
  }
> = {
  pending: {
    label: "Pending",
    className:
      "border-amber-200 bg-amber-50 text-amber-700",
    icon: Clock3,
  },
  connected: {
    label: "Connected",
    className:
      "border-emerald-200 bg-emerald-50 text-emerald-700",
    icon: CheckCircle2,
  },
  error: {
    label: "Needs attention",
    className:
      "border-rose-200 bg-rose-50 text-rose-700",
    icon: AlertTriangle,
  },
  disabled: {
    label: "Disabled",
    className:
      "border-slate-200 bg-slate-100 text-slate-600",
    icon: PowerOff,
  },
};

interface ConnectionStatusBadgeProps {
  status: ConnectionStatus;
}

export function ConnectionStatusBadge({
  status,
}: ConnectionStatusBadgeProps) {
  const style = styles[status];
  const Icon = style.icon;

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold",
        style.className,
      )}
    >
      <Icon className="size-3.5" />
      {style.label}
    </span>
  );
}
