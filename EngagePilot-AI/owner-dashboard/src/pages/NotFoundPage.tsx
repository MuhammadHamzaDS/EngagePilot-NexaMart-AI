import { ArrowLeft, Bot } from "lucide-react";
import { Link } from "react-router-dom";

export function NotFoundPage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 px-6 text-center text-white">
      <div>
        <div className="mx-auto flex size-14 items-center justify-center rounded-2xl bg-indigo-500">
          <Bot className="size-7" />
        </div>
        <p className="mt-8 text-sm font-semibold uppercase tracking-[0.2em] text-indigo-300">404</p>
        <h1 className="mt-3 text-4xl font-semibold">Page not found</h1>
        <p className="mx-auto mt-4 max-w-md text-sm leading-6 text-slate-400">
          The requested EngagePilot AI dashboard route does not exist.
        </p>
        <Link
          to="/dashboard"
          className="mt-8 inline-flex items-center gap-2 rounded-2xl bg-white px-5 py-3 text-sm font-semibold text-slate-950"
        >
          <ArrowLeft className="size-4" />
          Back to dashboard
        </Link>
      </div>
    </div>
  );
}
