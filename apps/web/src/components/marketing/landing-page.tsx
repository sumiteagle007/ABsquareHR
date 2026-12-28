"use client";

import * as React from "react";
import Link from "next/link";
import {
  ArrowRight,
  CalendarBlank,
  ChartLineUp,
  Clock,
  Desktop,
  Fingerprint,
  HardDrives,
  LockKey,
  ShieldCheck,
  TreeStructure,
  User,
  Users,
} from "@phosphor-icons/react";
import { BrandLogo } from "@/components/brand/logo";
import { FeatureShowcase } from "@/components/marketing/feature-showcase";

const trustPills = [
  { icon: Clock, label: "24/7 Duty-Window Shifts (EST / CST / PST Ready)" },
  { icon: ShieldCheck, label: "Role-Scoped & Multi-Tenant Isolated" },
  { icon: Desktop, label: "Desktop & Mobile Ready" },
];

const marqueeItems = [
  { icon: Clock, label: "Duty-Window Attendance" },
  { icon: CalendarBlank, label: "Overnight Shift Rosters" },
  { icon: Clock, label: "Live Break Timers" },
  { icon: CalendarBlank, label: "Leave & Holiday Ledger" },
  { icon: Users, label: "Unified Task Inbox" },
  { icon: TreeStructure, label: "Interactive Org Chart" },
  { icon: HardDrives, label: "Asset Custody Tracking" },
  { icon: ChartLineUp, label: "Multi-SOW RCM Production" },
  { icon: LockKey, label: "2-Stage Payroll Locks" },
  { icon: Fingerprint, label: "EPF / ESI / PT / Form 24Q" },
  { icon: ShieldCheck, label: "Role-Scoped RBAC" },
  { icon: LockKey, label: "MFA & Encrypted Sessions" },
];

const capabilities = [
  {
    icon: Clock,
    title: "24/7 Duty-Window Attendance & Rosters",
    body: "Unified shift engine for day, overlap, and midnight-crossing night shifts, aligned to EST, CST, and PST. Biometric sync, on-duty requests, and one-click regularization stay on the same duty date.",
    accent: "72%",
  },
  {
    icon: CalendarBlank,
    title: "Real-Time Break & Leave Governance",
    body: "Live start and end break monitoring with daily summaries, accrual-tracked leave ledgers, holiday calendars, and one approval inbox for managers.",
    accent: "64%",
  },
  {
    icon: TreeStructure,
    title: "People, Org Hierarchy & Asset Custody",
    body: "Employee directory with unique codes, a mandatory reporting tree, an interactive org chart, onboarding checklists, and serial-tracked IT assets.",
    accent: "80%",
  },
  {
    icon: ChartLineUp,
    title: "Operations & Production Visibility",
    body: "Daily workload reconciliation across scopes of work, training and downtime logging, efficiency tracking, and manager-level live presence. Production views stay free of patient and claim data.",
    accent: "86%",
  },
  {
    icon: LockKey,
    title: "India Statutory Payroll & Governance",
    body: "Structured payroll review, variance checks, 2-stage Maker-Checker locks, encrypted payslips, and India statutory exports for EPF, ESI, PT, LWF, and Form 24Q.",
    accent: "58%",
  },
  {
    icon: ShieldCheck,
    title: "Zero-Trust Security & Tenant Isolation",
    body: "Database-level tenant isolation, role-scoped visibility for employees, leads, managers, and HR, short-lived rotating sessions, and MFA for privileged actions.",
    accent: "90%",
  },
];

function MarqueeRow({ hidden = false }: { hidden?: boolean }) {
  return (
    <div className="flex shrink-0 items-center gap-3 pr-3" aria-hidden={hidden || undefined}>
      {marqueeItems.map((item) => {
        const Icon = item.icon;
        return (
          <span
            key={`${hidden ? "copy" : "lead"}-${item.label}`}
            className="inline-flex items-center gap-2 whitespace-nowrap rounded-full border border-[#eadfd4] bg-white px-3.5 py-2 text-sm font-medium text-[#071426] shadow-sm"
          >
            <Icon size={16} className="text-[#F04419]" aria-hidden="true" />
            {item.label}
          </span>
        );
      })}
    </div>
  );
}

export function LandingPage() {
  React.useEffect(() => {
    const root = document.documentElement;
    const previous = root.style.scrollBehavior;
    root.style.scrollBehavior = "smooth";
    return () => {
      root.style.scrollBehavior = previous;
    };
  }, []);

  return (
    <div className="min-h-screen bg-[#071426] text-white">
      <header className="sticky top-0 z-40 border-b border-white/10 bg-[#071426]/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-2 px-4 sm:h-20 sm:gap-3 sm:px-6 lg:px-8">
          <span className="rounded-2xl bg-white px-2 py-1 shadow-lg shadow-indigo-950/20 sm:px-3 sm:py-1.5">
            <BrandLogo href="/" priority className="h-7 sm:h-9 [&_img]:h-7 [&_img]:w-7 sm:[&_img]:h-9 sm:[&_img]:w-9 [&_span]:text-sm sm:[&_span]:text-base" />
          </span>

          <nav className="hidden items-center gap-7 text-sm font-medium text-slate-200 lg:flex" aria-label="Page">
            <a href="#platform" className="transition hover:text-white">
              Platform
            </a>
            <a href="#capabilities" className="transition hover:text-white">
              Capabilities
            </a>
            <a href="#security" className="transition hover:text-white">
              Security
            </a>
          </nav>

          <Link
            href="/login"
            className="inline-flex h-11 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full bg-[#F04419] px-3 text-sm font-semibold text-white shadow-lg shadow-[#F04419]/25 transition hover:-translate-y-0.5 hover:bg-[#d93b14] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-[#071426] sm:gap-2 sm:px-4"
          >
            <User size={16} aria-hidden="true" />
            Employee Login
            <ArrowRight size={16} aria-hidden="true" />
          </Link>
        </div>
      </header>

      <section id="platform" className="relative overflow-hidden scroll-mt-24">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top_left,_rgba(240,68,25,0.28),_transparent_42%),radial-gradient(circle_at_80%_20%,_rgba(0,168,216,0.22),_transparent_36%),linear-gradient(180deg,_#0e213b_0%,_#071426_55%,_#05101c_100%)]" />
        <div className="absquare-hero-grid pointer-events-none absolute inset-0 opacity-40" />
        <div className="absquare-hero-glow pointer-events-none absolute -right-24 top-16 h-72 w-[42rem] rounded-full bg-gradient-to-r from-cyan-300/0 via-[#00A8D8]/30 to-[#F04419]/0 blur-2xl" />

        <div className="relative z-10 mx-auto grid max-w-7xl items-center gap-10 px-4 py-12 sm:px-6 sm:py-16 lg:grid-cols-12 lg:gap-12 lg:px-8 lg:py-20">
          <div className="lg:col-span-6">
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[#FF7448] sm:text-sm lg:tracking-[0.08em]">
              ABsquare Solutions Pvt Ltd · Internal workforce platform
            </p>
            <h1 className="mt-4 max-w-xl text-4xl font-semibold tracking-tight text-white sm:text-5xl lg:text-[3.15rem] lg:leading-[1.08]">
              One Unified Workspace for 24/7 Workforce Operations & HR
            </h1>
            <p className="mt-5 max-w-xl text-base leading-7 text-slate-200 sm:text-lg">
              Manage overnight shifts, real-time punch and break tracking, leave and approvals, org
              hierarchy, asset custody, India statutory payroll, and US Healthcare RCM production in
              one role-scoped, tenant-isolated platform.
            </p>
            <ul className="mt-6 flex flex-col gap-2 sm:flex-row sm:flex-wrap">
              {trustPills.map((pill) => {
                const Icon = pill.icon;
                return (
                  <li
                    key={pill.label}
                    className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-medium text-slate-100 sm:text-sm"
                  >
                    <Icon size={15} className="text-[#7dd3fc]" aria-hidden="true" />
                    {pill.label}
                  </li>
                );
              })}
            </ul>
            <a
              href="#capabilities"
              className="mt-6 inline-flex items-center gap-2 text-sm font-semibold text-cyan-100 transition hover:text-white"
            >
              Explore features
              <span aria-hidden="true">↓</span>
            </a>
          </div>

          <div className="lg:col-span-6">
            <FeatureShowcase />
          </div>
        </div>
      </section>

      <section className="border-y border-white/10 bg-[#fff8f2] py-5" aria-label="Platform modules">
        <div className="absquare-marquee overflow-hidden">
          <div className="absquare-marquee-track flex w-max">
            <MarqueeRow />
            <MarqueeRow hidden />
          </div>
        </div>
      </section>

      <section id="capabilities" className="scroll-mt-24 bg-[#fff8f2] px-4 py-16 text-[#071426] sm:px-6 lg:px-8">
        <div className="mx-auto max-w-7xl">
          <h2 className="max-w-2xl text-2xl font-semibold tracking-tight sm:text-3xl">
            Capabilities built for overnight operations and India payroll
          </h2>
          <p className="mt-3 max-w-2xl text-slate-600">
            The public site stays separate from employee records. These modules describe what a
            signed-in workspace can do.
          </p>
          <div className="mt-10 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {capabilities.map((capability) => {
              const Icon = capability.icon;
              const security = capability.title.startsWith("Zero-Trust");
              return (
                <article
                  key={capability.title}
                  id={security ? "security" : undefined}
                  className="group scroll-mt-24 rounded-3xl border border-[#eadfd4] bg-white p-6 shadow-sm transition duration-300 hover:-translate-y-1 hover:shadow-md"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#fff8f2] text-[#071426]">
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <span className="absquare-live-dot h-2.5 w-2.5 rounded-full bg-emerald-500" />
                  </div>
                  <h3 className="mt-4 text-lg font-semibold">{capability.title}</h3>
                  <p className="mt-2 text-sm leading-6 text-slate-600">{capability.body}</p>
                  <div className="mt-4 h-1.5 overflow-hidden rounded-full bg-[#f3ebe3]">
                    <div
                      className="absquare-card-meter h-full rounded-full bg-[#071426]/80"
                      style={{ width: capability.accent }}
                    />
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      </section>

      <footer className="border-t border-white/10 bg-[#05101c] px-4 py-5 text-sm text-slate-300 sm:px-6 lg:px-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <span className="inline-flex self-start rounded-xl bg-white px-2.5 py-1">
            <BrandLogo href="/" className="h-8" />
          </span>
          <p className="sm:text-center">© 2026 ABsquare Solutions Pvt Ltd. ABsquareHR.</p>
          <Link
            href="/platform/login"
            className="inline-flex h-10 items-center gap-2 self-end rounded-full border border-white/15 bg-white/5 px-3.5 text-sm font-medium text-slate-200 transition hover:border-white/30 hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/70 sm:self-auto"
          >
            <ShieldCheck size={16} aria-hidden="true" />
            Platform Owner
          </Link>
        </div>
      </footer>
    </div>
  );
}
