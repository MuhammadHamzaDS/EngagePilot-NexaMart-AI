import { ArrowRight, Sparkles } from "lucide-react";

interface PlaceholderPanelProps {
  title: string;
  description: string;
  nextStep: string;
}

export function PlaceholderPanel({
  title,
  description,
  nextStep,
}: PlaceholderPanelProps) {
  return (
    <section className="mt-8 overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
      <div className="grid gap-8 p-6 sm:p-8 lg:grid-cols-[1fr_auto] lg:items-center">
        <div>
          <div className="mb-4 inline-flex size-11 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
            <Sparkles className="size-5" />
          </div>
          <h2 className="text-xl font-semibold text-slate-950">{title}</h2>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-600">
            {description}
          </p>
        </div>
        <div className="rounded-2xl border border-indigo-100 bg-indigo-50/70 p-5 lg:max-w-sm">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-700">
            Next implementation
          </p>
          <p className="mt-2 text-sm font-medium leading-6 text-slate-800">
            {nextStep}
          </p>
          <ArrowRight className="mt-4 size-5 text-indigo-600" />
        </div>
      </div>
    </section>
  );
}
