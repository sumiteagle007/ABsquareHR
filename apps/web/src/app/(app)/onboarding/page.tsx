"use client";

import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ShieldAlert, UserPlus } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { AppShell } from "@/components/layout/app-shell";
import { StatusBadge, type BadgeTone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Tabs } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";

interface PreJoinerRow {
  id: string;
  email: string;
  full_name: string;
  expected_doj: string;
  status: string;
  converted_employee_id: string | null;
}

interface OnboardingTaskRow {
  id: string;
  employee_id: string;
  title: string;
  category: string;
  due_date: string | null;
  completed_at: string | null;
}

interface AssetRow {
  id: string;
  emp_code: string;
  emp_name: string;
  asset_type: string;
  serial_no: string;
  issued_date: string;
  status: string;
}

interface DisciplinaryRow {
  id: string;
  emp_code: string;
  emp_name: string;
  record_type: string;
  incident_date: string;
  summary: string;
  status: string;
}

const pjTone: Record<string, BadgeTone> = {
  invited: "warning",
  docs_submitted: "info",
  converted: "success",
  issued: "info",
  returned: "success",
};

export default function OnboardingPage() {
  const { token, me } = useAuth();
  const queryClient = useQueryClient();
  const { pushToast } = useToast();

  const canManagePreJoiners = Boolean(me?.permissions.includes("emp.create"));
  const canViewDisciplinary = Boolean(
    me?.role_codes.some((r) => r === "company_owner" || r === "hr_head")
  );
  const [tab, setTab] = React.useState("tasks");
  React.useEffect(() => {
    if (canManagePreJoiners) {
      setTab("prejoiners");
    }
  }, [canManagePreJoiners]);

  const pjQ = useQuery({
    queryKey: ["onboarding", "pre-joiners", me?.tenant_id],
    enabled: Boolean(token && canManagePreJoiners),
    queryFn: () => apiFetch<PreJoinerRow[]>("/onboarding/pre-joiners", { token }),
  });

  const tasksQ = useQuery({
    queryKey: ["onboarding", "tasks", me?.tenant_id],
    enabled: Boolean(token && tab === "tasks"),
    queryFn: () => apiFetch<OnboardingTaskRow[]>("/onboarding/tasks", { token }),
  });

  const assetsQ = useQuery({
    queryKey: ["onboarding", "assets", me?.tenant_id],
    enabled: Boolean(token && tab === "assets"),
    queryFn: () => apiFetch<AssetRow[]>("/onboarding/assets", { token }),
  });

  const discQ = useQuery({
    queryKey: ["onboarding", "disciplinary", me?.tenant_id],
    enabled: Boolean(token && canViewDisciplinary && tab === "disciplinary"),
    queryFn: () => apiFetch<DisciplinaryRow[]>("/onboarding/disciplinary", { token }),
  });

  const convertMut = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/onboarding/pre-joiners/${id}/convert`, { method: "POST", token }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["onboarding"] });
      pushToast({
        tone: "success",
        title: "Converted to Employee & auto-spawned HR/IT/Manager onboarding checklists.",
      });
    },
    onError: (err: unknown) => {
      pushToast({
        tone: "danger",
        title: err instanceof ApiError ? err.message : "Conversion failed.",
      });
    },
  });

  const completeTaskMut = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/onboarding/tasks/${id}/complete`, { method: "POST", token }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["onboarding", "tasks"] });
      pushToast({ tone: "success", title: "Checklist item completed." });
    },
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight">
            Digital Onboarding, Assets &amp; Compliance
          </h1>
          <p className="text-[13px] text-[var(--karya-text-secondary)]">
            Pre-Joiner self-service KYC pipeline, 1-click employee conversion, checklists, asset
            register &amp; HR-Head restricted compliance vault.
          </p>
        </div>

        <Tabs
          activeId={tab}
          onChange={setTab}
          items={[
            ...(canManagePreJoiners
              ? [{ id: "prejoiners", label: "Pre-Joiner KYC", count: pjQ.data?.length ?? 0 }]
              : []),
            { id: "tasks", label: "Checklists" },
            { id: "assets", label: "Asset Register" },
            ...(canViewDisciplinary ? [{ id: "disciplinary", label: "Disciplinary Vault" }] : []),
          ]}
        />

        {tab === "prejoiners" && (
          <Card className="divide-y divide-[var(--karya-border-default)]">
            {(pjQ.data ?? []).length === 0 ? (
              <div className="p-8 text-center text-[13px] text-[var(--karya-text-muted)]">
                No pre-joiners invited yet.
              </div>
            ) : (
              (pjQ.data ?? []).map((p) => (
                <div key={p.id} className="flex items-center justify-between px-4 py-3.5">
                  <div>
                    <div className="font-medium text-[14px]">{p.full_name}</div>
                    <div className="text-[12px] text-[var(--karya-text-secondary)]">
                      {p.email} • Expected DOJ: {p.expected_doj}
                    </div>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <StatusBadge tone={pjTone[p.status] ?? "neutral"}>{p.status}</StatusBadge>
                    {p.status !== "converted" && (
                      <Button
                        size="sm"
                        loading={convertMut.isPending}
                        onClick={() => convertMut.mutate(p.id)}
                      >
                        <UserPlus className="h-3.5 w-3.5" />
                        <span>Convert to Employee</span>
                      </Button>
                    )}
                  </div>
                </div>
              ))
            )}
          </Card>
        )}

        {tab === "tasks" && (
          <Card className="divide-y divide-[var(--karya-border-default)]">
            {(tasksQ.data ?? []).length === 0 ? (
              <div className="p-8 text-center text-[13px] text-[var(--karya-text-muted)]">
                No onboarding checklist tasks yet.
              </div>
            ) : (
              (tasksQ.data ?? []).map((t) => (
                <div key={t.id} className="flex items-center justify-between px-4 py-3">
                  <div>
                    <div className="font-medium text-[14px]">{t.title}</div>
                    <div className="text-[12px] text-[var(--karya-text-secondary)]">
                      Owner: {t.category} • Due: {t.due_date ?? "—"}
                    </div>
                  </div>
                  {t.completed_at ? (
                    <StatusBadge tone="success">Completed</StatusBadge>
                  ) : (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => completeTaskMut.mutate(t.id)}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      <span>Complete</span>
                    </Button>
                  )}
                </div>
              ))
            )}
          </Card>
        )}

        {tab === "assets" && (
          <Card className="divide-y divide-[var(--karya-border-default)]">
            {(assetsQ.data ?? []).length === 0 ? (
              <div className="p-8 text-center text-[13px] text-[var(--karya-text-muted)]">
                No company assets allocated yet.
              </div>
            ) : (
              (assetsQ.data ?? []).map((a) => (
                <div key={a.id} className="flex items-center justify-between px-4 py-3 text-[13px]">
                  <div>
                    <div className="font-medium">
                      {a.asset_type} — <span className="font-mono text-[12px]">{a.serial_no}</span>
                    </div>
                    <div className="text-[12px] text-[var(--karya-text-secondary)]">
                      {a.emp_name} ({a.emp_code}) • Issued {a.issued_date}
                    </div>
                  </div>
                  <StatusBadge tone={pjTone[a.status] ?? "neutral"}>{a.status}</StatusBadge>
                </div>
              ))
            )}
          </Card>
        )}

        {tab === "disciplinary" && canViewDisciplinary && (
          <Card className="divide-y divide-[var(--karya-border-default)]">
            <div className="flex items-center gap-2 bg-red-50/70 px-4 py-2.5 text-[12px] font-medium text-red-900">
              <ShieldAlert className="h-4 w-4" />
              <span>Strictly Restricted Vault — Visible only to HR Head &amp; Company Owner.</span>
            </div>
            {(discQ.data ?? []).length === 0 ? (
              <div className="p-8 text-center text-[13px] text-[var(--karya-text-muted)]">
                No disciplinary or compliance records logged.
              </div>
            ) : (
              (discQ.data ?? []).map((d) => (
                <div key={d.id} className="px-4 py-3 text-[13px]">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">
                      {d.emp_name} ({d.emp_code}) — {d.record_type.toUpperCase()}
                    </span>
                    <StatusBadge tone="warning">{d.status}</StatusBadge>
                  </div>
                  <p className="mt-1 text-[12px] text-[var(--karya-text-secondary)]">{d.summary}</p>
                </div>
              ))
            )}
          </Card>
        )}
      </div>
    </AppShell>
  );
}
