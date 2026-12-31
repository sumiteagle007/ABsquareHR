"use client";

import * as React from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import {
  CheckCircle,
  Clock,
  LockKey,
  ShieldCheck,
  TreeStructure,
} from "@phosphor-icons/react";

const SCENE_MS = 3800;

const SCENES = [
  { id: "duty", label: "Night shift" },
  { id: "breaks", label: "Breaks" },
  { id: "rcm", label: "Production" },
  { id: "people", label: "People" },
  { id: "payroll", label: "Payroll" },
] as const;

function formatTimer(totalSeconds: number): string {
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  return [hours, minutes, seconds].map((part) => String(part).padStart(2, "0")).join(":");
}

function useSceneClock(active: boolean, reduceMotion: boolean | null) {
  const [tick, setTick] = React.useState(0);

  React.useEffect(() => {
    setTick(0);
    if (!active || reduceMotion) {
      return;
    }
    const started = window.setInterval(() => {
      setTick((value) => value + 1);
    }, 1000);
    return () => window.clearInterval(started);
  }, [active, reduceMotion]);

  return tick;
}

function DutyScene({ active }: { active: boolean }) {
  const reduceMotion = useReducedMotion();
  const tick = useSceneClock(active, reduceMotion);
  const punched = reduceMotion || tick >= 2;

  return (
    <div className="flex h-full flex-col gap-4">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="type-caption font-medium uppercase tracking-[0.16em] text-[var(--text-muted)]">Duty window</p>
          <h3 className="mt-1 type-body font-semibold text-[var(--text-primary)] sm:type-heading">Night · 17:00 → 02:00 (+1d)</h3>
          <p className="mt-1 type-body text-[var(--text-secondary)]">One workday, even after midnight.</p>
        </div>
        <span className="inline-flex items-center gap-2 rounded-full border border-emerald-300/30 bg-emerald-400/10 px-2 py-1 type-caption font-semibold text-[var(--success-fg)]">
          <span className="absquare-live-dot h-2 w-2 rounded-full bg-emerald-400" />
          Live
        </span>
      </div>

      <div className="flex flex-1 flex-col justify-between rounded-2xl border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] p-4 sm:p-4">
        <div className="flex items-center justify-between type-caption text-[var(--text-secondary)]">
          <span>17:00</span>
          <span>Midnight</span>
          <span>02:00 (+1d)</span>
        </div>
        <div className="relative mt-2 h-2 rounded-full bg-[var(--surface-recessed)]">
          <div className="absolute inset-y-0 left-0 w-[72%] rounded-full bg-[var(--accent)]" />
          <motion.span
            className="absolute top-1/2 h-4 w-4 -translate-y-1/2 rounded-full border-2 border-[var(--text-primary)] bg-[var(--accent)]"
            initial={false}
            animate={{ left: punched ? "68%" : "4%" }}
            transition={{ duration: reduceMotion ? 0 : 0.6, ease: [0.16, 1, 0.3, 1] }}
          />
        </div>
        <div className="mt-4 flex items-center justify-between type-body text-[var(--text-secondary)]">
          <span>Workday</span>
          <span className="font-medium text-[var(--text-primary)]">Mon 28 Dec</span>
        </div>
        <div className="mt-2 grid grid-cols-2 gap-2">
          <div className="rounded-xl bg-[var(--surface-recessed)] px-4 py-2">
            <p className="type-caption text-[var(--text-muted)]">Punch in</p>
            <p className="mt-1 font-mono type-heading tabular-nums text-[var(--text-primary)]">{punched ? "17:02" : "—:—"}</p>
          </div>
          <div className="rounded-xl bg-[var(--surface-recessed)] px-4 py-2">
            <p className="type-caption text-[var(--text-muted)]">Punch out</p>
            <p className="mt-1 font-mono type-heading tabular-nums text-[var(--text-primary)]">—:—</p>
          </div>
        </div>
        <div className="mt-4 flex items-center justify-between gap-4">
          <motion.span
            key={punched ? "active" : "ready"}
            initial={reduceMotion ? false : { opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            className={`rounded-full px-4 py-1 type-caption font-semibold ${
              punched ? "bg-[var(--success-bg)] text-[var(--success-fg)]" : "bg-[var(--surface-recessed)] text-[var(--text-secondary)]"
            }`}
          >
            {punched ? "Active Duty" : "Ready to punch"}
          </motion.span>
          <motion.span
            key={punched ? "on-duty" : "punch"}
            initial={reduceMotion ? false : { opacity: 0, scale: 0.96 }}
            animate={{ opacity: 1, scale: 1 }}
            className={`inline-flex h-10 min-w-[108px] items-center justify-center rounded-full px-4 type-body font-semibold ${
              punched ? "bg-[var(--surface-recessed)] text-[var(--text-secondary)]" : "bg-[var(--accent)] text-[var(--on-accent)]"
            }`}
          >
            {punched ? "On duty" : "Punch In"}
          </motion.span>
        </div>
      </div>
    </div>
  );
}

function BreakScene({ active }: { active: boolean }) {
  const reduceMotion = useReducedMotion();
  const tick = useSceneClock(active, reduceMotion);
  const elapsed = 14 * 60 + 28 + (reduceMotion ? 0 : tick);
  const approved = reduceMotion || tick >= 2;
  const width = Math.min(78, 42 + (reduceMotion ? 20 : tick * 8));

  return (
    <div className="flex h-full flex-col gap-4">
      <div className="flex flex-1 flex-col justify-center rounded-2xl border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] p-4">
        <p className="type-caption font-medium uppercase tracking-[0.16em] text-[var(--text-muted)]">Live break</p>
        <p className="mt-2 font-mono type-display font-semibold tabular-nums tracking-tight text-[var(--text-primary)]">
          {formatTimer(elapsed)}
        </p>
        <p className="mt-1 type-body text-[var(--text-secondary)]">Break timer stays on the open duty.</p>
      </div>
      <div className="rounded-2xl border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] p-4">
        <div className="mb-2 flex items-center justify-between type-caption text-[var(--text-secondary)]">
          <span>Breaks today</span>
          <span className="tabular-nums">1 of 2 · 28 min</span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-[var(--surface-recessed)]">
          <div
            className="h-full origin-left rounded-full bg-[var(--accent)] transition-transform duration-500"
            style={{ transform: `scaleX(${width / 100})` }}
          />
        </div>
      </div>
      <div className="rounded-2xl border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] p-4">
        <div className="flex items-center justify-between gap-4">
          <div>
            <p className="type-caption uppercase tracking-[0.14em] text-[var(--text-muted)]">Task Inbox</p>
            <p className="mt-1 type-body font-medium text-[var(--text-primary)]">Leave request · CL · 1 day</p>
          </div>
          <motion.span
            key={approved ? "approved" : "pending"}
            initial={reduceMotion ? false : { opacity: 0, rotateX: -70 }}
            animate={{ opacity: 1, rotateX: 0 }}
            transition={{ duration: 0.35 }}
            className={`inline-flex items-center gap-1 rounded-full px-2 py-1 type-caption font-semibold ${
              approved ? "bg-[var(--success-bg)] text-[var(--success-fg)]" : "bg-[var(--warning-bg)] text-[var(--warning-fg)]"
            }`}
          >
            {approved ? (
              <>
                <CheckCircle size={16} weight="fill" aria-hidden="true" />
                Approved
              </>
            ) : (
              "Pending"
            )}
          </motion.span>
        </div>
      </div>
    </div>
  );
}

function ProductionScene({ active }: { active: boolean }) {
  const reduceMotion = useReducedMotion();
  const tick = useSceneClock(active, reduceMotion);
  const progress = reduceMotion ? 1 : Math.min(1, (tick + 1) / 3);
  const efficiency = Math.round(86 * progress);
  const utilization = Math.round(91 * progress);

  return (
    <div className="flex h-full flex-col justify-between gap-4">
      <div>
        <p className="type-caption font-medium uppercase tracking-[0.16em] text-[var(--text-muted)]">Sample reconciliation</p>
        <h3 className="mt-1 type-heading font-semibold text-[var(--text-primary)]">Worked − Breaks − Aux = Net</h3>
        <p className="mt-1 type-body text-[var(--text-secondary)]">Fictional hours only. No patient or claim data.</p>
      </div>
      <div className="grid grid-cols-4 gap-2 text-center">
        {[
          ["Worked", "8.0h"],
          ["Breaks", "0.8h"],
          ["Aux", "0.6h"],
          ["Net", "6.6h"],
        ].map(([label, value]) => (
          <div key={label} className="rounded-xl border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] px-2 py-4">
            <p className="type-caption text-[var(--text-muted)]">{label}</p>
            <p className="mt-1 font-mono type-body font-semibold tabular-nums text-[var(--text-primary)]">{value}</p>
          </div>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-4">
        {[
          ["Efficiency", efficiency],
          ["Utilization", utilization],
        ].map(([label, value]) => (
          <div key={label} className="rounded-2xl border border-[var(--glass-1-border)] bg-[var(--surface-recessed)] p-4">
            <div className="flex items-center justify-between type-body">
              <span className="text-[var(--text-secondary)]">{label}</span>
              <span className="font-mono font-semibold tabular-nums text-[var(--text-primary)]">{value}%</span>
            </div>
            <div className="mt-2 h-2 overflow-hidden rounded-full bg-[var(--surface-recessed)]">
              <div
                className="h-full origin-left rounded-full bg-[var(--accent)] transition-transform duration-300"
                style={{ transform: `scaleX(${Number(value) / 100})` }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function PeopleScene({ active }: { active: boolean }) {
  const reduceMotion = useReducedMotion();
  const tick = useSceneClock(active, reduceMotion);
  const expanded = reduceMotion || tick >= 1;

  return (
    <div className="flex h-full flex-col gap-4">
      <div>
        <p className="type-caption font-medium uppercase tracking-[0.16em] text-[var(--text-muted)]">Org hierarchy</p>
        <h3 className="mt-1 type-heading font-semibold text-[var(--text-primary)]">Reporting tree and asset custody</h3>
      </div>
      <div className="flex flex-1 flex-col justify-center rounded-2xl border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] p-4">
        <div className="mx-auto w-fit rounded-xl border border-cyan-200/20 bg-cyan-300/10 px-4 py-2 text-center">
          <p className="type-body font-semibold text-[var(--text-primary)]">Asha Menon</p>
          <p className="type-caption text-[var(--text-secondary)]">Operations Lead</p>
        </div>
        <div
          className={`mx-auto mt-4 grid max-w-sm grid-cols-2 gap-2 transition duration-500 ${
            expanded ? "translate-y-0 opacity-100" : "translate-y-2 opacity-40"
          }`}
        >
          {["Night desk", "Day desk"].map((team) => (
            <div key={team} className="rounded-xl border border-[var(--glass-1-border)] bg-[var(--surface-recessed)] px-4 py-2 text-center">
              <TreeStructure size={16} className="mx-auto text-[var(--accent-text)]" aria-hidden="true" />
              <p className="mt-1 type-caption font-medium text-[var(--text-primary)]">{team}</p>
            </div>
          ))}
        </div>
      </div>
      <div className="flex items-center justify-between rounded-2xl border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] px-4 py-4">
        <div>
          <p className="type-body font-medium text-[var(--text-primary)]">Laptop · ABS-LT-204</p>
          <p className="type-caption text-[var(--text-secondary)]">Serial tracked to the assignee</p>
        </div>
        <span className="rounded-full bg-[var(--success-bg)] px-2 py-1 type-caption font-semibold text-[var(--success-fg)]">
          Assigned · Verified
        </span>
      </div>
    </div>
  );
}

function PayrollScene({ active }: { active: boolean }) {
  const reduceMotion = useReducedMotion();
  const tick = useSceneClock(active, reduceMotion);
  const locked = reduceMotion || tick >= 2;

  return (
    <div className="flex h-full flex-col gap-4">
      <div>
        <p className="type-caption font-medium uppercase tracking-[0.16em] text-[var(--text-muted)]">Payroll governance</p>
        <h3 className="mt-1 type-heading font-semibold text-[var(--text-primary)]">2-Stage Maker-Checker Lock</h3>
        <p className="mt-1 type-body text-[var(--text-secondary)]">Review, then lock. Sample run only.</p>
      </div>
      <div className="flex flex-1 flex-col justify-center rounded-2xl border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] p-4">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-2 type-body text-[var(--text-secondary)]">
            <LockKey size={20} aria-hidden="true" />
            December payroll
          </div>
          <motion.span
            key={locked ? "locked" : "awaiting"}
            initial={reduceMotion ? false : { opacity: 0, rotateX: -70 }}
            animate={{ opacity: 1, rotateX: 0 }}
            transition={{ duration: 0.35 }}
            className={`inline-flex items-center gap-1 rounded-full px-2 py-1 type-caption font-semibold ${
              locked ? "bg-[var(--success-bg)] text-[var(--success-fg)]" : "bg-[var(--warning-bg)] text-[var(--warning-fg)]"
            }`}
          >
            {locked ? (
              <>
                <LockKey size={16} aria-hidden="true" />
                Locked
              </>
            ) : (
              "Awaiting checker"
            )}
          </motion.span>
        </div>
        <div className="mt-4 grid grid-cols-2 gap-2 type-body">
          <div className="rounded-xl bg-[var(--surface-recessed)] p-4">
            <p className="type-caption text-[var(--text-muted)]">Stage 1</p>
            <p className="mt-1 font-medium text-[var(--text-primary)]">Maker submitted</p>
          </div>
          <div className="rounded-xl bg-[var(--surface-recessed)] p-4">
            <p className="type-caption text-[var(--text-muted)]">Stage 2</p>
            <p className="mt-1 font-medium text-[var(--text-primary)]">{locked ? "Checker locked" : "Checker review"}</p>
          </div>
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        {["Tenant RLS", "TOTP MFA", "Encrypted Payslips"].map((badge) => (
          <span
            key={badge}
            className="inline-flex items-center gap-1 rounded-full border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] px-2 py-1 type-caption font-medium text-[var(--text-primary)]"
          >
            <ShieldCheck size={16} aria-hidden="true" />
            {badge}
          </span>
        ))}
      </div>
    </div>
  );
}

export function FeatureShowcase() {
  const reduceMotion = useReducedMotion();
  const [index, setIndex] = React.useState(0);
  const [cycle, setCycle] = React.useState(0);

  React.useEffect(() => {
    if (reduceMotion) {
      return;
    }
    const timer = window.setTimeout(() => {
      setIndex((current) => (current + 1) % SCENES.length);
      setCycle((current) => current + 1);
    }, SCENE_MS);
    return () => window.clearTimeout(timer);
  }, [index, cycle, reduceMotion]);

  const scene = SCENES[index];

  return (
    <div className="glass-2 min-w-0 rounded-2xl p-4 sm:p-6">
      <div className="mb-4 flex items-center justify-between gap-4">
        <div className="flex items-center gap-2 type-caption font-medium uppercase tracking-[0.16em] text-[var(--text-muted)]">
          <Clock size={16} aria-hidden="true" />
          Live workspace preview
        </div>
        <span className="type-caption tabular-nums text-[var(--text-muted)]">
          {index + 1} / {SCENES.length}
        </span>
      </div>

      <div className="relative h-[360px] overflow-hidden sm:h-[372px]">
        <AnimatePresence mode="wait">
          <motion.div
            key={scene.id}
            className="absolute inset-0"
            initial={reduceMotion ? false : { opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, y: -10 }}
            transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
          >
            {scene.id === "duty" ? <DutyScene active /> : null}
            {scene.id === "breaks" ? <BreakScene active /> : null}
            {scene.id === "rcm" ? <ProductionScene active /> : null}
            {scene.id === "people" ? <PeopleScene active /> : null}
            {scene.id === "payroll" ? <PayrollScene active /> : null}
          </motion.div>
        </AnimatePresence>
      </div>

      <div className="mt-4 h-1 overflow-hidden rounded-full bg-[var(--surface-recessed)]" aria-hidden="true">
        <div
          key={`${scene.id}-${cycle}`}
          className="absquare-scene-progress h-full rounded-full bg-[var(--accent)]"
          style={{ animationDuration: `${SCENE_MS}ms` }}
        />
      </div>

      <div className="mt-4 grid grid-cols-5 gap-1 sm:gap-2" role="tablist" aria-label="Feature preview">
        {SCENES.map((item, itemIndex) => {
          const selected = itemIndex === index;
          return (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={selected}
              className={`min-w-0 rounded-full px-1 py-2 text-center type-caption font-semibold leading-tight transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)] sm:px-2 sm:type-caption ${
                selected ? "bg-[var(--accent)] text-white" : "bg-[var(--glass-1-fill)] text-[var(--text-secondary)] hover:bg-[var(--surface-recessed)]"
              }`}
              onClick={() => {
                setIndex(itemIndex);
                setCycle((current) => current + 1);
              }}
            >
              {item.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}
