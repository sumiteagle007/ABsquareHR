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

interface LeaveBalance {
  leave_type_id: string;
  leave_code: string;
  leave_name: string;
  available: string;
  used: string;
  pending: string;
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
}

interface LeavePreview {
  chargeable_days: string;
  sandwich_days: string;
  month_split: Record<string, string>;
  attachment_required: boolean;
  available_balance: string;
  sufficient_balance: boolean;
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
  const [leaveView, setLeaveView] = React.useState<"all" | "summary" | "history">("all");

  React.useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("apply") === "1") setApplyOpen(true);
    const view = params.get("view");
    if (view === "summary" || view === "history") setLeaveView(view);
  }, []);

  const [leaveTypeId, setLeaveTypeId] = React.useState("");
  const [startDate, setStartDate] = React.useState("");
  const [endDate, setEndDate] = React.useState("");
  const [startSession, setStartSession] = React.useState("FULL");
  const [endSession, setEndSession] = React.useState("FULL");
  const [reason, setReason] = React.useState("");
  const [preview, setPreview] = React.useState<LeavePreview | null>(null);

  const balancesQ = useQuery({
    queryKey: ["leave", "balances", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<LeaveBalance[]>("/leave/balances", { token }),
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
    void apiFetch<LeavePreview>("/leave/preview", {
      method: "POST",
      token,
      body: JSON.stringify({
        leave_type_id: leaveTypeId,
        start_date: startDate,
        end_date: endDate,
        is_half_day: startSession !== "FULL" || endSession !== "FULL",
        start_session: startSession,
        end_session: startDate === endDate ? startSession : endSession,
      }),
    })
      .then(setPreview)
      .catch(() => setPreview(null));
  }, [token, leaveTypeId, startDate, endDate, startSession, endSession]);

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
          is_half_day: startSession !== "FULL" || endSession !== "FULL",
          start_session: startSession,
          end_session: startDate === endDate ? startSession : endSession,
          reason,
        }),
      }),
    onSuccess: () => {
      setApplyOpen(false);
      setReason("");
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
      <div className="space-y-5">
        <PageHeader
          title="Leave"
          description="Review balances, apply for time off, and inspect ledger history."
          actions={
            <Button onClick={() => setApplyOpen(true)}>
              <Plus size={16} aria-hidden="true" />
              Apply Leave
            </Button>
          }
        />

        {leaveView !== "history" && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {(balancesQ.data ?? []).map((b) => (
            <button
              key={b.leave_type_id}
              type="button"
              onClick={() => setLedgerType(b)}
              className="rounded-[var(--absquare-radius-md)] border border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] p-4 text-left shadow-xs hover:border-[var(--absquare-brand)]"
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-[12px] font-semibold text-[var(--absquare-brand)]">
                  {b.leave_code}
                </span>
                <span className="text-[12px] text-[var(--absquare-text-muted)]">View Ledger</span>
              </div>
              <p className="mt-2 tabular-nums text-[28px] font-semibold">{b.available}</p>
              <p className="text-[13px] text-[var(--absquare-text-secondary)]">{b.leave_name}</p>
              <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-[var(--absquare-bg-subtle)]">
                <div
                  className="h-full rounded-full bg-[var(--absquare-brand)]"
                  style={{
                    width: `${Math.min(
                      100,
                      (Number(b.used) / Math.max(Number(b.used) + Number(b.available), 1)) * 100
                    )}%`,
                  }}
                />
              </div>
              <p className="mt-1 text-[11px] text-[var(--absquare-text-muted)]">
                Used {b.used} · Available {b.available}
              </p>
            </button>
          ))}
        </div>
        )}

        {leaveView !== "summary" && (
        <DataTable
          urlKey="q"
          exportName="leave-requests"
          columns={cols}
          rows={requestsQ.data ?? []}
          rowKey={(r) => r.id}
          isLoading={requestsQ.isLoading}
          emptyTitle="No leave requests yet"
          emptyDescription="Apply for leave to see live Sandwich and Cross-Month balance previews."
          emptyAction={<Button onClick={() => setApplyOpen(true)}>Apply Leave</Button>}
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
          <div className="flex flex-col gap-1.5">
            <label htmlFor="leave_type" className="text-[13px] font-medium">
              Leave Type
            </label>
            <select
              id="leave_type"
              required
              value={leaveTypeId}
              onChange={(e) => setLeaveTypeId(e.target.value)}
              className="h-10 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] px-3 text-[14px]"
            >
              <option value="">Select leave type...</option>
              {(balancesQ.data ?? []).map((b) => (
                <option key={b.leave_type_id} value={b.leave_type_id}>
                  {b.leave_name} ({b.leave_code}) — {b.available} avail
                </option>
              ))}
            </select>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <Input label="Start Date" type="date" required value={startDate} onChange={(e) => setStartDate(e.target.value)} />
            <Input label="End Date" type="date" required value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <label className="text-[13px] font-medium">
              Start session
              <select
                className="mt-1 h-10 w-full rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] px-3 text-[14px]"
                value={startSession}
                onChange={(e) => {
                  setStartSession(e.target.value);
                  if (startDate === endDate) setEndSession(e.target.value);
                }}
              >
                <option value="FULL">Full day</option>
                <option value="FIRST_HALF">First half</option>
                <option value="SECOND_HALF">Second half</option>
              </select>
            </label>
            {startDate !== endDate && (
              <label className="text-[13px] font-medium">
                End session
                <select
                  className="mt-1 h-10 w-full rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] px-3 text-[14px]"
                  value={endSession}
                  onChange={(e) => setEndSession(e.target.value)}
                >
                  <option value="FULL">Full day</option>
                  <option value="FIRST_HALF">First half</option>
                  <option value="SECOND_HALF">Second half</option>
                </select>
              </label>
            )}
          </div>
          <p className="text-[12px] text-[var(--absquare-text-muted)]">
            Night-shift leave is filed on the shift start date. Complementary halves on the same date are allowed.
          </p>

          {preview && (
            <Card className="bg-[var(--absquare-bg-subtle)] p-3.5 text-[13px]">
              <p className="font-semibold">
                Net Chargeable: {preview.chargeable_days} day(s) • Sandwich: {preview.sandwich_days}
              </p>
              <p className="mt-1 text-[12px] text-[var(--absquare-text-secondary)]">
                Cross-Month Split:{" "}
                {Object.entries(preview.month_split)
                  .map(([m, d]) => `${m}: ${d}d`)
                  .join(", ")}
              </p>
              {!preview.sufficient_balance && (
                <p className="mt-1 text-[12px] font-medium text-[var(--absquare-danger-fg)]">
                  Insufficient balance ({preview.available_balance} available)
                </p>
              )}
            </Card>
          )}

          <Input label="Reason" required value={reason} onChange={(e) => setReason(e.target.value)} />

          <div className="flex justify-end gap-2 pt-3">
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
        <ul className="divide-y divide-[var(--absquare-border-default)] text-[13px]">
          {(ledgerQ.data ?? []).map((entry) => (
            <li key={entry.id} className="flex items-start justify-between gap-3 py-3">
              <div>
                <p className="font-medium capitalize">{entry.entry_type.replace("_", " ")}</p>
                <p className="text-[12px] text-[var(--absquare-text-secondary)]">{entry.reason}</p>
              </div>
              <span className="font-mono font-semibold">{entry.delta_days}</span>
            </li>
          ))}
        </ul>
      </Drawer>
    </AppShell>
  );
}
