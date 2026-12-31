"use client";

import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "@phosphor-icons/react";
import { apiFetch, ApiError } from "@/lib/api-client";
import { generateId } from "@/lib/utils";
import { useAuth } from "@/lib/auth-context";
import { AppShell } from "@/components/layout/app-shell";
import { StatusBadge, type BadgeTone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { DataTable, type DataColumn } from "@/components/ui/data-table";
import { Drawer } from "@/components/ui/drawer";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { formatLabel } from "@/lib/format-label";
import { PageHeader } from "@/components/ui/page-header";
import { Tabs } from "@/components/ui/tabs";

interface LeaveBalance {
  leave_type_id: string;
  leave_code: string;
  leave_name: string;
  available: string;
  used: string;
  pending: string;
  opening: string;
  accrued: string;
}

interface LeaveTypeOption {
  id: string;
  code: string;
  name: string;
  is_paid: boolean;
}

interface LedgerEntry {
  id: string;
  entry_type: string;
  delta_days: string;
  reason: string;
  created_at: string;
}

interface LeaveReqItem {
  id: string;
  start_date: string;
  end_date: string;
  chargeable_days: string;
  sandwich_days: string;
  status: string;
  reason: string;
  address_during_leave?: string | null;
  contact_number?: string | null;
}

interface LeavePreview {
  chargeable_days: string;
  sandwich_days: string;
  month_split: Record<string, string>;
  attachment_required: boolean;
  available_balance: string;
  sufficient_balance: boolean;
}

function leaveSessionsForRange(session: string, startDate: string, endDate: string) {
  if (!startDate || !endDate || startDate === endDate || session === "FULL") {
    return { start_session: session, end_session: session === "FULL" ? "FULL" : session };
  }
  if (session === "SECOND_HALF") {
    return { start_session: "SECOND_HALF", end_session: "FULL" };
  }
  return { start_session: "FULL", end_session: "FIRST_HALF" };
}

const leaveTone: Record<string, BadgeTone> = {
  approved: "success",
  pending: "warning",
  rejected: "danger",
  cancelled: "neutral",
};

export default function LeavePage() {
  const { token, me } = useAuth();
  const queryClient = useQueryClient();
  const { pushToast } = useToast();

  const [applyOpen, setApplyOpen] = React.useState(false);
  const [ledgerType, setLedgerType] = React.useState<LeaveBalance | null>(null);
  const [leaveView, setLeaveView] = React.useState<"summary" | "request" | "history">("summary");

  React.useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("apply") === "1") setLeaveView("request");
    const view = params.get("view");
    if (view === "summary" || view === "history") setLeaveView(view);
    if (view === "request") setLeaveView("request");
  }, []);

  const [leaveTypeId, setLeaveTypeId] = React.useState("");
  const [startDate, setStartDate] = React.useState("");
  const [endDate, setEndDate] = React.useState("");
  const [leaveSession, setLeaveSession] = React.useState("FULL");
  const [reason, setReason] = React.useState("");
  const [addressDuringLeave, setAddressDuringLeave] = React.useState("");
  const [contactNumber, setContactNumber] = React.useState("");
  const [preview, setPreview] = React.useState<LeavePreview | null>(null);

  const balancesQ = useQuery({
    queryKey: ["leave", "balances", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<LeaveBalance[]>("/leave/balances", { token }),
  });

  const typesQ = useQuery({
    queryKey: ["leave", "types", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<LeaveTypeOption[]>("/leave/types", { token }),
  });

  const requestsQ = useQuery({
    queryKey: ["leave", "requests", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<LeaveReqItem[]>("/leave/requests", { token }),
  });

  const ledgerQ = useQuery({
    queryKey: ["leave", "ledger", ledgerType?.leave_type_id],
    enabled: Boolean(token && ledgerType),
    queryFn: () =>
      apiFetch<LedgerEntry[]>(`/leave/ledger/${ledgerType?.leave_type_id}`, { token }),
  });

  React.useEffect(() => {
    if (!token || !leaveTypeId || !startDate || !endDate) {
      setPreview(null);
      return;
    }
    let cancelled = false;
    void apiFetch<LeavePreview>("/leave/preview", {
      method: "POST",
      token,
      body: JSON.stringify({
        leave_type_id: leaveTypeId,
        start_date: startDate,
        end_date: endDate,
        is_half_day: leaveSession !== "FULL",
        ...leaveSessionsForRange(leaveSession, startDate, endDate),
      }),
    })
      .then((next) => {
        if (!cancelled) setPreview(next);
      })
      .catch(() => {
        if (!cancelled) setPreview(null);
      });
    return () => {
      cancelled = true;
    };
  }, [token, leaveTypeId, startDate, endDate, leaveSession]);

  const applyMutation = useMutation({
    mutationFn: () =>
      apiFetch("/leave/requests", {
        method: "POST",
        token,
        idempotencyKey: generateId(),
        body: JSON.stringify({
          leave_type_id: leaveTypeId,
          start_date: startDate,
          end_date: endDate,
          is_half_day: leaveSession !== "FULL",
          ...leaveSessionsForRange(leaveSession, startDate, endDate),
          reason,
          address_during_leave: addressDuringLeave.trim() || null,
          contact_number: contactNumber.trim() || null,
        }),
      }),
    onSuccess: () => {
      setApplyOpen(false);
      setLeaveView("history");
      setReason("");
      setAddressDuringLeave("");
      setContactNumber("");
      void queryClient.invalidateQueries({ queryKey: ["leave"] });
      pushToast({ tone: "success", title: "Leave request submitted" });
    },
    onError: (err) => {
      pushToast({
        tone: "error",
        title: "Leave application failed",
        description: err instanceof ApiError ? err.message : undefined,
      });
    },
  });

  const cancelMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/leave/requests/${id}/cancel`, { method: "POST", token }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["leave"] });
      pushToast({ tone: "success", title: "Leave cancelled & balance restored" });
    },
  });

  const cols: DataColumn<LeaveReqItem>[] = [
    {
      key: "dates",
      header: "Dates",
      render: (r) => `${r.start_date} → ${r.end_date}`,
      searchValue: (r) => `${r.start_date} ${r.end_date} ${r.reason} ${formatLabel(r.status)}`,
    },
    {
      key: "days",
      header: "Chargeable (Sandwich)",
      align: "right",
      render: (r) => `${r.chargeable_days}d (${r.sandwich_days}d)`,
    },
    {
      key: "status",
      header: "Status",
      render: (r) => <StatusBadge tone={leaveTone[r.status] ?? "neutral"}>{formatLabel(r.status)}</StatusBadge>,
      searchValue: (r) => formatLabel(r.status),
    },
    {
      key: "action",
      header: "Action",
      align: "right",
      render: (r) =>
        r.status === "pending" || r.status === "approved" ? (
          <Button size="sm" variant="outline" onClick={() => cancelMutation.mutate(r.id)}>
            Cancel
          </Button>
        ) : null,
    },
  ];

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Leave"
          description="Review balances, apply for time off, and inspect ledger history."
          actions={
            <Button onClick={() => setLeaveView("request")}>
              <Plus size={16} aria-hidden="true" />
              Apply Leave
            </Button>
          }
        />

        <Tabs
          activeId={leaveView}
          onChange={(id) => setLeaveView(id === "request" || id === "history" ? id : "summary")}
          items={[
            { id: "summary", label: "Summary" },
            { id: "request", label: "Request" },
            { id: "history", label: "History" },
          ]}
        />

        {leaveView === "summary" && (
        <div className="grid gap-4 lg:grid-cols-2">
          {(balancesQ.data ?? []).map((b) => {
            const entitlement = Number(b.opening) + Number(b.accrued);
            const used = Number(b.used);
            const pending = Number(b.pending);
            const available = Number(b.available);
            const paid = typesQ.data?.find((item) => item.id === b.leave_type_id)?.is_paid ?? true;
            const usedPct = entitlement <= 0 ? 0 : Math.min(100, Math.round((used / entitlement) * 100));
            return (
            <button
              key={b.leave_type_id}
              type="button"
              onClick={() => setLedgerType(b)}
              className="glass-1 rounded-2xl p-4 text-left md:p-6"
            >
              <div className="flex items-start justify-between gap-4">
                <div className="flex items-center gap-4">
                  <span className="type-body flex h-12 w-12 items-center justify-center rounded-2xl bg-[var(--accent)] font-semibold text-[var(--on-accent)]">
                    {b.leave_code}
                  </span>
                  <div>
                    <p className="type-heading text-[var(--text-primary)]">{b.leave_name}</p>
                    <p className="type-caption mt-1 text-[var(--text-muted)]">
                      Total entitlement {entitlement.toFixed(1)} days
                    </p>
                  </div>
                </div>
                <span className="type-caption rounded-full border border-[var(--danger-border)] bg-[var(--danger-bg)] px-2 py-1 tabular-nums text-[var(--danger-fg)]">
                  {available.toFixed(1)} left
                </span>
              </div>
              <div className="mt-4 flex items-center justify-between gap-4">
                <p className="type-caption text-[var(--text-muted)]">{usedPct}% used</p>
                <p className="type-caption tabular-nums text-[var(--text-muted)]">
                  {used.toFixed(1)} of {entitlement.toFixed(2)} taken
                </p>
              </div>
              <div className="mt-2 h-2 overflow-hidden rounded-full bg-[var(--surface-recessed)]">
                <div className="h-full rounded-full bg-[var(--accent)]" style={{ width: `${usedPct}%` }} />
              </div>
              <div className="mt-4 grid grid-cols-3 gap-2">
                <div className="rounded-xl bg-[var(--surface-recessed)] p-4">
                  <p className="type-caption text-[var(--text-muted)]">Applied</p>
                  <p className="type-heading mt-1 tabular-nums">{pending.toFixed(1)}</p>
                </div>
                <div className="rounded-xl bg-[var(--surface-recessed)] p-4">
                  <p className="type-caption text-[var(--text-muted)]">Taken</p>
                  <p className="type-heading mt-1 tabular-nums">{used.toFixed(1)}</p>
                </div>
                <div className="rounded-xl bg-[var(--surface-recessed)] p-4">
                  <p className="type-caption text-[var(--text-muted)]">LWP</p>
                  <p className="type-heading mt-1 tabular-nums">{paid ? "0.0" : used.toFixed(1)}</p>
                </div>
              </div>
              <p className="type-caption mt-4 text-[var(--accent-text)]">View Ledger</p>
            </button>
            );
          })}
        </div>
        )}

        {leaveView === "request" && (
          <Card>
            <h2 className="type-heading text-[var(--text-primary)]">Apply for Leave</h2>
            <p className="type-body mt-1 text-[var(--text-secondary)]">Fill in the details below to submit your request.</p>
            <form
              className="mt-6 space-y-4"
              onSubmit={(e) => {
                e.preventDefault();
                applyMutation.mutate();
              }}
            >
              <div className="flex flex-col gap-2">
                <label htmlFor="leave_type_page" className="type-body font-medium">Leave Type</label>
                <select
                  id="leave_type_page"
                  required
                  value={leaveTypeId}
                  onChange={(e) => setLeaveTypeId(e.target.value)}
                  className="type-body h-12 rounded-lg border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] px-4 md:h-10"
                >
                  <option value="">Select Leave Type</option>
                  {(balancesQ.data ?? []).map((b) => (
                    <option key={b.leave_type_id} value={b.leave_type_id}>
                      {b.leave_name} ({b.leave_code}) — {b.available} avail
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <p className="type-body font-medium">Day Type</p>
                <div className="mt-2 grid gap-2 sm:grid-cols-2">
                  {[
                    ["FULL", "Full Day"],
                    ["HALF", "Half Day"],
                  ].map(([value, label]) => {
                    const active = value === "FULL" ? leaveSession === "FULL" : leaveSession !== "FULL";
                    return (
                      <button
                        key={value}
                        type="button"
                        onClick={() => setLeaveSession(value === "FULL" ? "FULL" : "FIRST_HALF")}
                        className={`type-body min-h-12 rounded-2xl border px-4 text-left ${
                          active
                            ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--text-primary)]"
                            : "border-[var(--glass-1-border)] text-[var(--text-secondary)]"
                        }`}
                      >
                        {label}
                      </button>
                    );
                  })}
                </div>
                {leaveSession !== "FULL" && (
                  <select
                    aria-label="Half day session"
                    className="type-body mt-2 h-12 w-full rounded-lg border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] px-4 md:h-10"
                    value={leaveSession}
                    onChange={(e) => setLeaveSession(e.target.value)}
                  >
                    <option value="FIRST_HALF">First half</option>
                    <option value="SECOND_HALF">Second half</option>
                  </select>
                )}
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <Input label="From" type="date" required value={startDate} onChange={(e) => setStartDate(e.target.value)} />
                <Input label="To" type="date" required value={endDate} onChange={(e) => setEndDate(e.target.value)} />
              </div>
              {preview && (
                <Card className="bg-[var(--surface-recessed)] p-4">
                  <p className="type-body font-semibold">
                    Net Chargeable: {preview.chargeable_days} day(s) • Sandwich: {preview.sandwich_days}
                  </p>
                  {!preview.sufficient_balance && (
                    <p className="type-caption mt-1 text-[var(--danger-fg)]">
                      Insufficient balance ({preview.available_balance} available)
                    </p>
                  )}
                </Card>
              )}
              <Input label="Reason" required placeholder="Why are you taking this leave?" value={reason} onChange={(e) => setReason(e.target.value)} />
              <Input
                label="Address During Leave"
                placeholder="Where you can be reached"
                value={addressDuringLeave}
                onChange={(e) => setAddressDuringLeave(e.target.value)}
              />
              <Input
                label="Contact Number"
                placeholder="e.g. 9876543210"
                value={contactNumber}
                onChange={(e) => setContactNumber(e.target.value)}
              />
              <div className="flex justify-end gap-2 pt-4">
                <Button type="submit" loading={applyMutation.isPending}>Submit Request</Button>
              </div>
            </form>
          </Card>
        )}

        {leaveView === "history" && (
        <DataTable
          urlKey="q"
          exportName="leave-requests"
          columns={cols}
          rows={requestsQ.data ?? []}
          rowKey={(r) => r.id}
          isLoading={requestsQ.isLoading}
          emptyTitle="No leave requests yet"
          emptyDescription="Apply for leave to see live Sandwich and Cross-Month balance previews."
          emptyAction={<Button onClick={() => setLeaveView("request")}>Apply Leave</Button>}
        />
        )}
      </div>

      <Drawer open={applyOpen} onClose={() => setApplyOpen(false)} title="Apply Leave">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            applyMutation.mutate();
          }}
          className="space-y-4"
        >
          <div className="flex flex-col gap-2">
            <label htmlFor="leave_type" className="type-body font-medium">
              Leave Type
            </label>
            <select
              id="leave_type"
              required
              value={leaveTypeId}
              onChange={(e) => setLeaveTypeId(e.target.value)}
              className="h-10 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] px-4 type-body text-[var(--absquare-text-primary)]"
            >
              <option value="">Select leave type...</option>
              {(balancesQ.data ?? []).map((b) => (
                <option key={b.leave_type_id} value={b.leave_type_id}>
                  {b.leave_name} ({b.leave_code}) — {b.available} avail
                </option>
              ))}
            </select>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <Input label="Start Date" type="date" required value={startDate} onChange={(e) => setStartDate(e.target.value)} />
            <Input label="End Date" type="date" required value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </div>

          <label className="type-body font-medium text-[var(--absquare-text-primary)]">
            Session
            <select
              className="mt-1 h-10 w-full rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] px-4 type-body text-[var(--absquare-text-primary)]"
              value={leaveSession}
              onChange={(e) => setLeaveSession(e.target.value)}
            >
              <option value="FULL">Full day</option>
              <option value="FIRST_HALF">First half</option>
              <option value="SECOND_HALF">Second half</option>
            </select>
          </label>
          <p className="type-caption text-[var(--absquare-text-muted)]">
            One session covers the request. A single date uses that half or the full day. A date range
            marks the first day as a second half, or the last day as a first half, and the other days as full days.
            Night-shift leave is filed on the shift start date.
          </p>

          {preview && (
            <Card className="bg-[var(--absquare-bg-subtle)] p-4 type-body">
              <p className="font-semibold">
                Net Chargeable: {preview.chargeable_days} day(s) • Sandwich: {preview.sandwich_days}
              </p>
              <p className="mt-1 type-caption text-[var(--absquare-text-secondary)]">
                Cross-Month Split:{" "}
                {Object.entries(preview.month_split)
                  .map(([m, d]) => `${m}: ${d}d`)
                  .join(", ")}
              </p>
              {!preview.sufficient_balance && (
                <p className="mt-1 type-caption font-medium text-[var(--absquare-danger-fg)]">
                  Insufficient balance ({preview.available_balance} available)
                </p>
              )}
            </Card>
          )}

          <Input label="Reason" required value={reason} onChange={(e) => setReason(e.target.value)} />

          <div className="flex justify-end gap-2 pt-4">
            <Button variant="outline" onClick={() => setApplyOpen(false)}>Cancel</Button>
            <Button type="submit" loading={applyMutation.isPending}>Submit Request</Button>
          </div>
        </form>
      </Drawer>

      <Drawer
        open={Boolean(ledgerType)}
        onClose={() => setLedgerType(null)}
        title={`${ledgerType?.leave_name ?? ""} Audit Ledger`}
      >
        <ul className="divide-y divide-[var(--absquare-border-default)] type-body">
          {(ledgerQ.data ?? []).map((entry) => (
            <li key={entry.id} className="flex items-start justify-between gap-4 py-4">
              <div>
                <p className="font-medium capitalize">{entry.entry_type.replace("_", " ")}</p>
                <p className="type-caption text-[var(--absquare-text-secondary)]">{entry.reason}</p>
              </div>
              <span className="font-mono font-semibold">{entry.delta_days}</span>
            </li>
          ))}
        </ul>
      </Drawer>
    </AppShell>
  );
}
