"use client";

import Link from "next/link";
import { ArrowRight, Buildings, LockKey, ShieldCheck, Users } from "@phosphor-icons/react";
import { BrandLogo } from "@/components/brand/logo";

const pillars = [
  {
    icon: Users,
    title: "People operations in one workspace",
    body: "Employee records, attendance, leave, ESS, and approvals stay connected to the same organization structure.",
  },
  {
    icon: Buildings,
    title: "Built for Indian SMEs",
    body: "Branches, departments, India leave defaults, and payroll workflows designed around how growing companies actually run.",
  },
  {
    icon: ShieldCheck,
    title: "Role-scoped access",
    body: "Every workspace is tenant-isolated. Managers and employees see the records their role is allowed to see.",
  },
  {
    icon: LockKey,
    title: "Session security",
    body: "Short-lived access tokens, rotating refresh sessions, and MFA for privileged roles protect payroll and people data.",
  },
];

export function LandingPage() {
  return (
    <div className="min-h-screen bg-[#071426] text-white">
      <div className="relative overflow-hidden">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top_left,_rgba(240,68,25,0.28),_transparent_42%),radial-gradient(circle_at_80%_20%,_rgba(0,168,216,0.22),_transparent_36%),linear-gradient(180deg,_#0e213b_0%,_#071426_55%,_#05101c_100%)]" />
        <div className="pointer-events-none absolute -right-24 top-24 h-72 w-[42rem] rotate-[-18deg] rounded-full bg-gradient-to-r from-cyan-300/0 via-[#00A8D8]/35 to-[#F04419]/0 blur-2xl" />
        <div className="pointer-events-none absolute -left-16 bottom-0 h-56 w-[36rem] rotate-[12deg] rounded-full bg-gradient-to-r from-[#F04419]/0 via-[#FF7448]/25 to-[#00A8D8]/0 blur-2xl" />

        <header className="relative z-10 mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-3 sm:px-8 sm:py-5">
          <span className="rounded-2xl bg-white px-3 py-1.5 shadow-lg shadow-indigo-950/20">
            <BrandLogo href="/" priority className="h-9 sm:h-10" />
          </span>
        </header>

        <section className="relative z-10 mx-auto max-w-6xl px-5 pb-16 pt-4 sm:px-8 sm:pb-20 sm:pt-8 lg:pt-12">
          <p className="text-sm font-medium uppercase tracking-[0.22em] text-[#FF7448]">
            ABsquare Solutions Pvt Ltd
          </p>
          <h1 className="mt-3 max-w-2xl text-4xl font-semibold tracking-tight text-white sm:mt-4 sm:text-5xl lg:text-[3.4rem] lg:leading-[1.08]">
            Choose how you sign in
          </h1>
          <p className="mt-4 max-w-2xl text-base leading-7 text-slate-200 sm:mt-5 sm:text-lg">
            Employees, HR, and managers open a workspace with its ID or name. The platform owner
            uses a separate console to manage every workspace.
          </p>

          <div className="mt-6 grid gap-4 sm:mt-10 md:grid-cols-2">
            <Link
              href="/login"
              className="group rounded-[28px] border border-white/10 bg-white/5 p-5 shadow-2xl shadow-indigo-950/40 backdrop-blur-md transition hover:border-white/25 hover:bg-white/10 sm:p-6"
            >
              <p className="text-sm font-medium text-cyan-100">Workspace access</p>
              <h2 className="mt-2 text-2xl font-semibold tracking-tight sm:mt-3">Employee login</h2>
              <p className="mt-2 text-sm leading-6 text-indigo-50/90 sm:mt-3">
                Sign in with your work email, password, and the workspace ID or name. The workspace
                slug is the workspace ID.
              </p>
              <span className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-white sm:mt-6">
                Continue to employee login
                <ArrowRight size={16} aria-hidden="true" className="transition group-hover:translate-x-0.5" />
              </span>
            </Link>

            <Link
              href="/platform/login"
              className="group rounded-[28px] border border-white/10 bg-white p-5 text-[#071426] shadow-2xl shadow-indigo-950/40 transition hover:bg-[#fff8f2] sm:p-6"
            >
              <p className="text-sm font-medium text-[#F04419]">Platform administration</p>
              <h2 className="mt-2 text-2xl font-semibold tracking-tight sm:mt-3">Platform owner login</h2>
              <p className="mt-2 text-sm leading-6 text-slate-600 sm:mt-3">
                Sign in as the ABsquareHR platform owner to create, enable, disable, and manage
                workspaces.
              </p>
              <span className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-[#071426] sm:mt-6">
                Continue to platform owner login
                <ArrowRight size={16} aria-hidden="true" className="transition group-hover:translate-x-0.5" />
              </span>
            </Link>
          </div>
        </section>
      </div>

      <section className="bg-[#fff8f2] px-5 py-16 text-[#071426] sm:px-8">
        <div className="mx-auto max-w-6xl">
          <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">A calmer operating system for HR</h2>
          <p className="mt-3 max-w-2xl text-slate-600">
            The public site stays separate from employee data. Sign in to open your workspace.
          </p>
          <div className="mt-10 grid gap-4 md:grid-cols-2">
            {pillars.map((pillar) => {
              const Icon = pillar.icon;
              return (
                <article
                  key={pillar.title}
                  className="rounded-3xl border border-[#eadfd4] bg-white p-6 shadow-sm"
                >
                  <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#fff8f2] text-[#071426]">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <h3 className="mt-4 text-lg font-semibold">{pillar.title}</h3>
                  <p className="mt-2 text-sm leading-6 text-slate-600">{pillar.body}</p>
                </article>
              );
            })}
          </div>
        </div>
      </section>

      <footer className="border-t border-white/10 bg-[#05101c] px-5 py-8 text-sm text-slate-300 sm:px-8">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <span className="inline-flex rounded-xl bg-white px-2.5 py-1">
            <BrandLogo href="/" className="h-8" />
          </span>
          <p>© {new Date().getFullYear()} ABsquare Solutions Pvt Ltd. ABsquareHR.</p>
        </div>
      </footer>
    </div>
  );
}
