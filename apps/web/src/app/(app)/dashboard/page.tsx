"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Circle, ShieldCheck, Trash2 } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { AppShell } from "@/components/layout/app-shell";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";

interface SupportGrant {
  id: string;
  tenant_id: string;
  access_level: "read_only" | "edit";
  reason: string;
  expires_at: string;
  revoked_at: string | null;
  created_at: string;
}

export default function DashboardPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { token, me, isLoading } = useAuth();
  const { pushToast } = useToast();

  const [reason, setReason] = React.useState("");
  const [accessLevel, setAccessLevel] = React.useState<"read_only" | "edit">("read_only");
  const [durationHours, setDurationHours] = React.useState<4 | 24>(4);

  React.useEffect(() => {
    if (!isLoading && !token) {
      router.replace("/login");
    }
  }, [isLoading, token, router]);

  const canManageSupport = Boolean(me?.permissions.includes("support_access.view"));

  const grantsQuery = useQuery({
    queryKey: ["support-access", me?.tenant_id],
    enabled: Boolean(token && canManageSupport),
    queryFn: () => apiFetch<SupportGrant[]>("/support-access", { token }),
  });

  const createGrant = useMutation({
    mutationFn: () =>
      apiFetch<SupportGrant>("/support-access", {
        method: "POST",
        token,
        idempotencyKey: crypto.randomUUID(),
        body: JSON.stringify({
          access_level: accessLevel,
          duration_hours: durationHours,
          reason,
        }),
      }),
    onSuccess: () => {
      setReason("");
      void queryClient.invalidateQueries({ queryKey: ["support-access", me?.tenant_id] });
      pushToast({ tone: "success", title: "Temporary Support Access granted" });
    },
    onError: (err) => {
      pushToast({
        tone: "error",
        title: "Could not grant support access",
        description: err instanceof ApiError ? err.message : undefined,
      });
    },
  });

  const revokeGrant = useMutation({
    mutationFn: (grantId: string) =>
      apiFetch<SupportGrant>(`/support-access/${grantId}`, {
        method: "DELETE",
        token,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["support-access", me?.tenant_id] });
      pushToast({ tone: "success", title: "Support access revoked immediately" });
    },
  });

  if (isLoading || !me) {
    return (
      <AppShell>
        <div className="space-y-4">
          <Skeleton className="h-8 w-64" />
          <div className="grid gap-4 md:grid-cols-2">
            <Skeleton className="h-56 w-full" />
            <Skeleton className="h-56 w-full" />
          </div>
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-[24px] font-semibold tracking-tight text-[var(--karya-text-primary)]">
              Welcome, {me.full_name}
            </h1>
            <p className="mt-0.5 text-[14px] text-[var(--karya-text-secondary)]">
              Workspace: <span className="font-medium">{me.tenant_name}</span> (
              <span className="font-mono text-[12px]">{me.tenant_slug}</span>)
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {me.role_codes.map((role) => (
              <StatusBadge key={role} tone="info">
                {role}
              </StatusBadge>
            ))}
          </div>
        </div>

        {/* Day-1 Interactive Setup Checklist */}
        <Card>
          <div id="checklist" className="flex items-center justify-between">
            <div>
              <h2 className="text-[18px] font-semibold">Day-1 Workspace Setup Checklist</h2>
              <p className="mt-0.5 text-[13px] text-[var(--karya-text-secondary)]">
                Live Sprint 1 foundation status — upcoming sprints activate remaining modules.
              </p>
            </div>
            <span className="tabular-nums text-[13px] font-semibold text-[var(--karya-brand)]">
              {me.setup_checklist.filter((c) => c.completed).length} / {me.setup_checklist.length}
            </span>
          </div>

          <ul className="mt-4 divide-y divide-[var(--karya-border-default)]">
            {me.setup_checklist.map((item) => (
              <li key={item.id} className="flex items-center justify-between gap-3 py-3">
                <div className="flex items-center gap-3">
                  {item.completed ? (
                    <CheckCircle2
                      className="h-5 w-5 shrink-0 text-[var(--karya-success-fg)]"
                      aria-hidden="true"
                    />
                  ) : (
                    <Circle
                      className="h-5 w-5 shrink-0 text-[var(--karya-text-muted)]"
                      aria-hidden="true"
                    />
                  )}
                  <span className="text-[14px] font-medium">{item.title}</span>
                </div>
                <StatusBadge tone={item.completed ? "success" : "neutral"}>
                  {item.phase}
                </StatusBadge>
              </li>
            ))}
          </ul>
        </Card>

        {/* Consent-Based Support Access Governance (D-007 / BUG-002) */}
        {canManageSupport && (
          <Card>
            <div id="support-access" className="flex items-start justify-between gap-4">
              <div>
                <h2 className="flex items-center gap-2 text-[18px] font-semibold">
                  <ShieldCheck className="h-5 w-5 text-[var(--karya-brand)]" aria-hidden="true" />
                  <span>Zero-Trust Support Access Grants</span>
                </h2>
                <p className="mt-0.5 text-[13px] text-[var(--karya-text-secondary)]">
                  Platform Super Admins have zero default access. Read-only grants enforce{" "}
                  <code className="font-mono text-[12px]">SET TRANSACTION READ ONLY</code> in PostgreSQL.
                </p>
              </div>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (reason.trim().length >= 5) createGrant.mutate();
              }}
              className="mt-4 grid gap-3 sm:grid-cols-4"
            >
              <div className="sm:col-span-2">
                <Input
                  label="Support Ticket / Reason"
                  required
                  minLength={5}
                  placeholder="Verify Maharashtra PT rule mapping"
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                />
              </div>
              <div className="flex flex-col gap-1.5">
                <label htmlFor="access_level" className="text-[13px] font-medium">
                  Access Level
                </label>
                <select
                  id="access_level"
                  value={accessLevel}
                  onChange={(e) => setAccessLevel(e.target.value as "read_only" | "edit")}
                  className="h-10 rounded-[var(--karya-radius-sm)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] px-3 text-[14px]"
                >
                  <option value="read_only">Read-Only (DB Enforced)</option>
                  <option value="edit">Edit (Audited)</option>
                </select>
              </div>
              <div className="flex items-end gap-2">
                <select
                  aria-label="Duration"
                  value={durationHours}
                  onChange={(e) => setDurationHours(Number(e.target.value) as 4 | 24)}
                  className="h-10 rounded-[var(--karya-radius-sm)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] px-2 text-[14px]"
                >
                  <option value={4}>4h</option>
                  <option value={24}>24h</option>
                </select>
                <Button
                  type="submit"
                  size="lg"
                  loading={createGrant.isPending}
                  disabled={reason.trim().length < 5}
                >
                  Grant
                </Button>
              </div>
            </form>

            <div className="mt-5">
              {grantsQuery.isLoading ? (
                <Skeleton className="h-20 w-full" />
              ) : (grantsQuery.data ?? []).length === 0 ? (
                <p className="rounded-[var(--karya-radius-sm)] border border-dashed border-[var(--karya-border-default)] p-4 text-center text-[13px] text-[var(--karya-text-muted)]">
                  No support access grants issued. Platform administrators cannot view your tenant data.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-[13px]">
                    <thead className="border-b border-[var(--karya-border-default)] bg-[var(--karya-bg-subtle)] text-[11px] uppercase tracking-wider text-[var(--karya-text-secondary)]">
                      <tr>
                        <th className="px-3 py-2.5">Level</th>
                        <th className="px-3 py-2.5">Reason</th>
                        <th className="px-3 py-2.5">Expires</th>
                        <th className="px-3 py-2.5">Status</th>
                        <th className="px-3 py-2.5 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--karya-border-default)]">
                      {(grantsQuery.data ?? []).map((g) => {
                        const active = !g.revoked_at && new Date(g.expires_at) > new Date();
                        return (
                          <tr key={g.id}>
                            <td className="px-3 py-2.5 font-mono text-[12px]">{g.access_level}</td>
                            <td className="px-3 py-2.5">{g.reason}</td>
                            <td className="px-3 py-2.5 tabular-nums">
                              {new Date(g.expires_at).toLocaleString()}
                            </td>
                            <td className="px-3 py-2.5">
                              <StatusBadge tone={active ? "success" : "neutral"}>
                                {g.revoked_at ? "Revoked" : active ? "Active" : "Expired"}
                              </StatusBadge>
                            </td>
                            <td className="px-3 py-2.5 text-right">
                              {active && (
                                <Button
                                  variant="destructive"
                                  size="sm"
                                  loading={revokeGrant.isPending}
                                  onClick={() => revokeGrant.mutate(g.id)}
                                >
                                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                                  Revoke
                                </Button>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </Card>
        )}
      </div>
    </AppShell>
  );
}
