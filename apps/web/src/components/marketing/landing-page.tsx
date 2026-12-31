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
    <div className="flex shrink-0 items-center gap-2 pr-2" aria-hidden={hidden || undefined}>
      {marqueeItems.map((item) => {
        const Icon = item.icon;
        return (
          <span
            key={`${hidden ? "copy" : "lead"}-${item.label}`}
            className="type-caption glass-1 inline-flex items-center gap-2 whitespace-nowrap rounded-full px-4 py-2 text-[var(--text-secondary)]"
          >
            <Icon size={16} className="text-[var(--accent-text)]" aria-hidden="true" />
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
    <div className="min-h-screen bg-transparent text-[var(--text-primary)]">
      <header className="glass-2 sticky top-0 z-40 border-x-0 border-t-0">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 md:h-20 md:px-6 lg:px-8">
          <BrandLogo href="/" priority className="h-8" />

          <nav className="type-body hidden items-center gap-6 font-medium text-[var(--text-secondary)] lg:flex" aria-label="Page">
            <a href="#platform" className="transition-colors duration-ui ease-ui hover:text-[var(--text-primary)]">
              Platform
            </a>
            <a href="#capabilities" className="transition-colors duration-ui ease-ui hover:text-[var(--text-primary)]">
              Capabilities
            </a>
            <a href="#security" className="transition-colors duration-ui ease-ui hover:text-[var(--text-primary)]">
              Security
            </a>
          </nav>

          <Link
            href="/login"
            className="type-body inline-flex h-12 shrink-0 items-center gap-2 whitespace-nowrap rounded-lg bg-[var(--accent)] px-4 font-semibold text-white transition-[background-color] duration-ui ease-ui hover:bg-[var(--accent-hover)] md:h-10"
          >
            <User size={16} aria-hidden="true" />
            Employee Login
            <ArrowRight size={16} aria-hidden="true" />
          </Link>
        </div>
      </header>

      <section id="platform" className="relative scroll-mt-24 overflow-hidden">
        <div className="relative z-10 mx-auto grid max-w-7xl items-center gap-8 px-4 py-12 md:px-6 md:py-16 lg:grid-cols-12 lg:gap-8 lg:px-8 lg:py-20">
          <div className="lg:col-span-6">
            <p className="type-caption uppercase text-[var(--text-muted)]">
              ABsquare Solutions Pvt Ltd · Internal workforce platform
            </p>
            <h1 className="type-display mt-4 max-w-xl text-[var(--text-primary)]">
              One Unified Workspace for 24/7 Workforce Operations & HR
            </h1>
            <p className="type-body mt-4 max-w-xl text-[var(--text-secondary)]">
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
                    className="type-caption glass-1 inline-flex min-h-10 items-center gap-2 rounded-full px-4 py-2 text-[var(--text-secondary)]"
                  >
                    <Icon size={16} className="text-[var(--accent-text)]" aria-hidden="true" />
                    {pill.label}
                  </li>
                );
              })}
            </ul>
            <a
              href="#capabilities"
              className="type-body mt-6 inline-flex min-h-12 items-center gap-2 font-medium text-[var(--text-secondary)] transition-colors duration-ui ease-ui hover:text-[var(--text-primary)] md:min-h-10"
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

      <section className="border-y border-[var(--glass-1-border)] py-4" aria-label="Platform modules">
        <div className="absquare-marquee overflow-hidden">
          <div className="absquare-marquee-track flex w-max">
            <MarqueeRow />
            <MarqueeRow hidden />
          </div>
        </div>
      </section>

      <section id="capabilities" className="scroll-mt-24 px-4 py-16 md:px-6 lg:px-8">
        <div className="mx-auto max-w-7xl">
          <h2 className="type-display max-w-2xl text-[var(--text-primary)]">
            Capabilities built for overnight operations and India payroll
          </h2>
          <p className="type-body mt-4 max-w-2xl text-[var(--text-secondary)]">
            The public site stays separate from employee records. These modules describe what a
            signed-in workspace can do.
          </p>
          <div className="mt-8 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {capabilities.map((capability) => {
              const Icon = capability.icon;
              const security = capability.title.startsWith("Zero-Trust");
              return (
                <article
                  key={capability.title}
                  id={security ? "security" : undefined}
                  className="glass-1 group scroll-mt-24 rounded-2xl p-6"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--text-primary)]">
                      <Icon size={20} aria-hidden="true" />
                    </div>
                    <span className="absquare-live-dot h-2 w-2 rounded-full bg-[var(--success-fg)]" />
                  </div>
                  <h3 className="type-heading mt-4 text-[var(--text-primary)]">{capability.title}</h3>
                  <p className="type-body mt-2 text-[var(--text-secondary)]">{capability.body}</p>
                  <div className="mt-4 h-2 overflow-hidden rounded-full bg-[var(--surface-recessed)]">
                    <div
                      className="absquare-card-meter h-full rounded-full bg-[var(--accent)]"
                      style={{ width: capability.accent }}
                    />
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      </section>

      <footer className="border-t border-[var(--glass-1-border)] px-4 py-6 md:px-6 lg:px-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <BrandLogo href="/" className="h-8" />
          <p className="type-caption text-[var(--text-muted)] sm:text-center">© 2026 ABsquare Solutions Pvt Ltd. ABsquareHR.</p>
          <Link
            href="/platform/login"
            className="type-body inline-flex h-12 items-center gap-2 self-end rounded-lg border border-[var(--glass-2-border)] bg-[var(--glass-2-fill)] px-4 font-medium text-[var(--text-secondary)] transition-[background-color,border-color,color] duration-ui ease-ui hover:border-[var(--glass-2-border-hover)] hover:bg-[var(--glass-2-fill-hover)] hover:text-[var(--text-primary)] md:h-10 sm:self-auto"
          >
            <ShieldCheck size={16} aria-hidden="true" />
            Platform Owner
          </Link>
        </div>
      </footer>
    </div>
  );
}
