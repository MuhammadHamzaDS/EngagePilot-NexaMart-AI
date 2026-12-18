import { KeyRound, ShieldCheck, SlidersHorizontal } from "lucide-react";

import { PageHeader } from "../components/ui/PageHeader";

export function SettingsPage() {
  const items = [
    {
      icon: ShieldCheck,
      title: "Single-owner workspace",
      description:
        "This dashboard is intentionally designed for one authenticated business owner. Team-member management is disabled for the current product scope.",
    },
    {
      icon: SlidersHorizontal,
      title: "Owner action behavior",
      description:
        "Safe owner actions execute directly. Sensitive or destructive changes are confirmed inside Agent Chat before execution.",
    },
    {
      icon: KeyRound,
      title: "Security",
      description:
        "Owner identity comes from the authenticated dashboard session. Connector credentials remain managed from each connected store.",
    },
  ];

  return (
    <div>
      <PageHeader
        eyebrow="Workspace configuration"
        title="Settings"
        description="Review the current owner-workspace behavior and security model."
      />

      <div className="mt-8 grid gap-4 xl:grid-cols-3">
        {items.map(({ icon: Icon, title, description }) => (
          <article
            key={title}
            className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm"
          >
            <span className="flex size-11 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
              <Icon className="size-5" />
            </span>
            <h2 className="mt-5 text-base font-semibold text-slate-950">{title}</h2>
            <p className="mt-2 text-sm leading-6 text-slate-500">{description}</p>
          </article>
        ))}
      </div>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-slate-950 p-6 text-white shadow-sm">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-300">
          Product scope
        </p>
        <h2 className="mt-3 text-xl font-semibold">Keep the owner experience simple.</h2>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-300">
          Teams and a separate approval inbox are intentionally not part of the current EngagePilot owner dashboard. Confirmation stays close to the action inside Agent Chat.
        </p>
      </section>
    </div>
  );
}
