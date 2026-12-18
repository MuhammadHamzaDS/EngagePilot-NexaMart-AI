import {
  Bot,
  BrainCircuit,
  Cable,
  Gauge,
  MessageCircle,
  MessagesSquare,
  Settings,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { NavLink } from "react-router-dom";

import { cn } from "../../lib/utils";

const navigation = [
  { label: "Dashboard", to: "/dashboard", icon: Gauge },
  { label: "Connected Stores", to: "/connections", icon: Cable },
  { label: "Agent Chat", to: "/agent-chat", icon: Sparkles },
  { label: "Conversations", to: "/conversations", icon: MessagesSquare },
  { label: "WhatsApp Monitoring", to: "/whatsapp-monitoring", icon: MessageCircle },
  { label: "Capabilities", to: "/capabilities", icon: ShieldCheck },
  { label: "Knowledge Base", to: "/knowledge", icon: BrainCircuit },
  { label: "Settings", to: "/settings", icon: Settings },
];

interface SidebarProps {
  mobileOpen: boolean;
  onMobileClose(): void;
}

export function Sidebar({ mobileOpen, onMobileClose }: SidebarProps) {
  return (
    <>
      <button
        type="button"
        aria-label="Close navigation"
        className={cn(
          "fixed inset-0 z-40 bg-slate-950/60 backdrop-blur-sm transition lg:hidden",
          mobileOpen ? "visible opacity-100" : "invisible opacity-0",
        )}
        onClick={onMobileClose}
      />

      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex w-72 flex-col border-r border-white/10 bg-slate-950 text-white shadow-2xl transition-transform duration-200 lg:translate-x-0",
          mobileOpen ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex h-20 items-center justify-between border-b border-white/10 px-5">
          <NavLink to="/dashboard" className="flex items-center gap-3" onClick={onMobileClose}>
            <span className="flex size-10 items-center justify-center rounded-2xl bg-indigo-500 shadow-lg shadow-indigo-500/20">
              <Bot className="size-5" />
            </span>
            <span>
              <span className="block text-sm font-semibold tracking-wide">EngagePilot AI</span>
              <span className="block text-xs text-slate-400">Owner workspace</span>
            </span>
          </NavLink>
          <button
            type="button"
            className="rounded-xl p-2 text-slate-400 hover:bg-white/10 hover:text-white lg:hidden"
            onClick={onMobileClose}
          >
            <X className="size-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-4 py-6">
          {navigation.map(({ label, to, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={onMobileClose}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-2xl px-4 py-3 text-sm font-medium transition",
                  isActive
                    ? "bg-white text-slate-950 shadow-lg shadow-black/10"
                    : "text-slate-300 hover:bg-white/10 hover:text-white",
                )
              }
            >
              <Icon className="size-5" />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-white/10 p-4">
          <div className="rounded-2xl border border-indigo-400/20 bg-indigo-500/10 p-4">
            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-300">
              Agent service
            </p>
            <div className="mt-3 flex items-center gap-2 text-sm text-slate-200">
              <span className="size-2 rounded-full bg-emerald-400 shadow-[0_0_12px_rgba(52,211,153,0.8)]" />
              Owner workspace connected
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
