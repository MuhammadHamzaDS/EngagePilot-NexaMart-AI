import { LoaderCircle } from "lucide-react";

interface LoadingScreenProps {
  label: string;
}

export function LoadingScreen({ label }: LoadingScreenProps) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 px-6 text-white">
      <div className="flex items-center gap-3 rounded-2xl border border-white/10 bg-white/5 px-5 py-4 shadow-2xl shadow-indigo-950/30 backdrop-blur">
        <LoaderCircle className="size-5 animate-spin text-indigo-300" />
        <span className="text-sm font-medium text-slate-200">{label}</span>
      </div>
    </div>
  );
}
