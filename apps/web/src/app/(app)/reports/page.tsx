"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { DownloadSimple, ChartBar, ClockCounterClockwise } from "@phosphor-icons/react";
import { apiFetch } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { AppShell } from "@/components/layout/app-shell";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Tabs } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { formatLabel } from "@/lib/format-label";
import { useUrlTab } from "@/lib/url-state";
import { PageHeader } from "@/components/ui/page-header";

interface ReportCatalogItem {
  code: string;
  name: string;
  category: string;
  description: string;
  requires_payroll_access: boolean;
}

interface ReportPreview {
  code: string;
  name: string;
  columns: string[];
  rows: Array<Record<string, unknown>>;
  total_rows: number;
  generated_at: string;
}

interface ActivityLogEntry {
  id: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  created_at: string;
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8001/api/v1";

const REPORT_LABEL_COLUMNS = new Set([
  "status",
  "alert_type",
  "payout_status",
  "category",
  "separation_type",
  "component_code",
]);

const REPORT_COLUMN_LABELS: Record<string, string> = {
  emp_code: "Employee Code",
  full_name: "Employee Name",
  branch: "Branch",
  department: "Department",
  designation: "Designation",
  status: "Status",
  doj: "Date of Joining",
  alert_type: "Alert Type",
  due_date: "Due Date",
  detail: "Detail",
  work_date: "Work Date",
  worked_mins: "Worked Minutes",
  late_mins: "Late Minutes",
  ot_mins: "Overtime Minutes",
  leave_code: "Leave Code",
  year: "Year",
  opening: "Opening",
  accrued: "Accrued",
  used: "Used",
  pending: "Pending",
  available: "Available",
  period: "Period",
  paid_days: "Paid Days",
  gross_pay: "Gross Pay",
  total_deductions: "Total Deductions",
  employer_statutory: "Employer Statutory",
  net_pay: "Net Pay",
  payout_status: "Payout Status",
  component_code: "Component",
  category: "Category",
  total_amount: "Total Amount",
  separation_type: "Separation Type",
  resignation_date: "Resignation Date",
  approved_lwd: "Approved Last Working Day",
  net_settlement: "Net Settlement",
};

function reportColumnLabel(column: string): string {
  return REPORT_COLUMN_LABELS[column] ?? formatLabel(column);
}

function formatReportCell(column: string, value: unknown): string {
  if (value == null || value === "") return "";
  const text = String(value);
  return REPORT_LABEL_COLUMNS.has(column) ? formatLabel(text) : text;
}

export default function ReportsPage() {
  const { token, me } = useAuth();
  const { pushToast } = useToast();

  const canExport = Boolean(me?.permissions.includes("reports.export"));
  const canViewAudit = Boolean(me?.permissions.includes("audit.view"));

  const [tab, setTab] = useUrlTab("library");
  const [selectedCode, setSelectedCode] = React.useState("");
  const [dateFrom, setDateFrom] = React.useState("");
  const [dateTo, setDateTo] = React.useState("");

  const catalogQ = useQuery({
    queryKey: ["reports", "catalog", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<ReportCatalogItem[]>("/reports/catalog", { token }),
  });

  React.useEffect(() => {
    if (!selectedCode && catalogQ.data && catalogQ.data.length > 0) {
      setSelectedCode(catalogQ.data[0].code);
    }
  }, [catalogQ.data, selectedCode]);

  const qs = React.useMemo(() => {
    const p = new URLSearchParams();
    if (dateFrom) p.set("date_from", dateFrom);
    if (dateTo) p.set("date_to", dateTo);
    const s = p.toString();
    return s ? `?${s}` : "";
  }, [dateFrom, dateTo]);

  const previewQ = useQuery({
    queryKey: ["reports", "preview", selectedCode, qs],
    enabled: Boolean(token && selectedCode && tab === "library"),
    queryFn: () => apiFetch<ReportPreview>(`/reports/${selectedCode}${qs}`, { token }),
  });

  const activityQ = useQuery({
    queryKey: ["reports", "activity", me?.tenant_id],
    enabled: Boolean(token && canViewAudit && tab === "activity"),
    queryFn: () => apiFetch<ActivityLogEntry[]>("/reports/activity?limit=100", { token }),
  });

  async function handleExportCsv() {
    if (!token || !selectedCode) return;
    const res = await fetch(`${API_BASE}/reports/${selectedCode}/export${qs}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok) {
      pushToast({ tone: "danger", title: "Export blocked or failed." });
      return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${selectedCode}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Reports"
          description="Workforce, attendance, leave, payroll, and statutory registers."
        />

        <Tabs
          activeId={tab}
          onChange={setTab}
          items={[
            { id: "library", label: "Standard Report Library", count: catalogQ.data?.length ?? 0 },
            ...(canViewAudit ? [{ id: "activity", label: "Immutable Activity Log" }] : []),
          ]}
        />

        {tab === "library" && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="space-y-2 lg:col-span-4">
              {(catalogQ.data ?? []).map((rep) => (
                <button
                  key={rep.code}
                  type="button"
                  onClick={() => setSelectedCode(rep.code)}
                  className={`w-full rounded-[var(--absquare-radius-md)] border p-3.5 text-left transition-colors ${
                    rep.code === selectedCode
                      ? "border-[var(--absquare-brand)] bg-[var(--absquare-brand-soft)]/40"
                      : "border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] hover:bg-[var(--absquare-bg-subtle)]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="flex items-center gap-2 font-medium text-[14px]">
                      <ChartBar size={16} className="text-[var(--absquare-brand)]" />
                      <span>{rep.name}</span>
                    </span>
                    <StatusBadge tone="neutral">{formatLabel(rep.category)}</StatusBadge>
                  </div>
                  <p className="mt-1 text-[12px] text-[var(--absquare-text-secondary)]">
                    {rep.description}
                  </p>
                </button>
              ))}
            </div>

            <div className="space-y-4 lg:col-span-8">
              <Card className="p-4">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 sm:items-end">
                  <Input
                    label="Date From"
                    type="date"
                    value={dateFrom}
                    onChange={(e) => setDateFrom(e.target.value)}
                  />
                  <Input
                    label="Date To"
                    type="date"
                    value={dateTo}
                    onChange={(e) => setDateTo(e.target.value)}
                  />
                  {canExport && (
                    <Button
                      variant="secondary"
                      className="h-10"
                      onClick={() => void handleExportCsv()}
                    >
                      <DownloadSimple size={16} />
                      <span>Export CSV</span>
                    </Button>
                  )}
                </div>
              </Card>

              <Card className="overflow-x-auto">
                <div className="flex items-center justify-between border-b border-[var(--absquare-border-default)] px-4 py-3">
                  <span className="font-semibold text-[14px]">
                    {previewQ.data?.name ?? "Report Preview"}
                  </span>
                  <span className="tabular-nums text-[12px] text-[var(--absquare-text-muted)]">
                    {previewQ.data?.total_rows ?? 0} row(s)
                  </span>
                </div>
                {previewQ.data && previewQ.data.rows.length > 0 ? (
                  <table className="w-full text-left text-[13px]">
                    <thead className="border-b border-[var(--absquare-border-default)] bg-[var(--absquare-bg-subtle)] text-[12px] text-[var(--absquare-text-secondary)]">
                      <tr>
                        {previewQ.data.columns.map((c) => (
                          <th key={c} className="px-3.5 py-2.5 font-medium">
                            {reportColumnLabel(c)}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--absquare-border-default)]">
                      {previewQ.data.rows.map((row, idx) => (
                        <tr key={idx} className="hover:bg-[var(--absquare-bg-subtle)]/60">
                          {previewQ.data.columns.map((c) => (
                            <td key={c} className="whitespace-nowrap px-3.5 py-2.5 tabular-nums">
                              {formatReportCell(c, row[c])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <div className="p-8 text-center text-[13px] text-[var(--absquare-text-muted)]">
                    No records match the selected filters.
                  </div>
                )}
              </Card>
            </div>
          </div>
        )}

        {tab === "activity" && canViewAudit && (
          <Card className="divide-y divide-[var(--absquare-border-default)]">
            {(activityQ.data ?? []).length === 0 ? (
              <div className="p-8 text-center text-[13px] text-[var(--absquare-text-muted)]">
                No audit activity recorded yet.
              </div>
            ) : (
              (activityQ.data ?? []).map((ev) => (
                <div key={ev.id} className="flex items-center justify-between px-4 py-3 text-[13px]">
                  <div className="flex items-center gap-2.5">
                    <ClockCounterClockwise size={16} className="text-[var(--absquare-text-muted)]" />
                    <div>
                      <span className="font-mono text-[12px] font-medium">{ev.action}</span>
                      <span className="ml-2 text-[12px] text-[var(--absquare-text-secondary)]">
                        ({ev.entity_type})
                      </span>
                    </div>
                  </div>
                  <span className="tabular-nums text-[12px] text-[var(--absquare-text-muted)]">
                    {new Date(ev.created_at).toLocaleString()}
                  </span>
                </div>
              ))
            )}
          </Card>
        )}
      </div>
    </AppShell>
  );
}
