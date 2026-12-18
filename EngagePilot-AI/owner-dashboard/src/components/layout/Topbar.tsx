import { LogOut, Menu, Search } from "lucide-react";

import { useAuth } from "../../auth/useAuth";

interface TopbarProps {
  onMenuOpen(): void;
}

export function Topbar({ onMenuOpen }: TopbarProps) {
  const { user, logout } = useAuth();

  const initials = user?.full_name
    .split(" ")
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/85 backdrop-blur-xl">
      <div className="flex h-20 items-center gap-4 px-4 sm:px-6 lg:px-8">
        <button
          type="button"
          className="rounded-xl border border-slate-200 p-2.5 text-slate-600 hover:bg-slate-50 lg:hidden"
          onClick={onMenuOpen}
          aria-label="Open navigation"
        >
          <Menu className="size-5" />
        </button>

        <div className="hidden max-w-md flex-1 items-center gap-3 rounded-2xl border border-slate-200 bg-slate-50 px-4 py-2.5 md:flex">
          <Search className="size-4 text-slate-400" />
          <input
            type="search"
            placeholder="Search workspace..."
            className="w-full border-0 bg-transparent text-sm text-slate-800 outline-none placeholder:text-slate-400"
          />
        </div>

        <div className="ml-auto flex items-center gap-3">
          <div className="hidden text-right sm:block">
            <p className="text-sm font-semibold text-slate-900">{user?.full_name}</p>
            <p className="text-xs text-slate-500">{user?.email}</p>
          </div>
          <div className="flex size-10 items-center justify-center rounded-2xl bg-indigo-100 text-sm font-bold text-indigo-700">
            {initials || "EP"}
          </div>
          <button
            type="button"
            className="rounded-xl border border-slate-200 p-2.5 text-slate-500 transition hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600"
            onClick={() => void logout()}
            aria-label="Sign out"
          >
            <LogOut className="size-4" />
          </button>
        </div>
      </div>
    </header>
  );
}
