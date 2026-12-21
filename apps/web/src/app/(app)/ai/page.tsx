"use client";

import * as React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BarChart3,
  BookMarked,
  CheckCircle2,
  FileDown,
  FilePenLine,
  MessageSquare,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { AppShell } from "@/components/layout/app-shell";
import { StatusBadge, type BadgeTone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { DataTable, type DataColumn } from "@/components/ui/data-table";
import { Input } from "@/components/ui/input";
import { Tabs } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";

interface PolicyCitation {
  policy_id: string;
  title: string;
  version_label: string;
  category: string;
  excerpt: string;
}

interface DataPreviewRow {
  label: string;
  detail: string;
  badge: string | null;
  href: string | null;
}

interface DraftSummary {
  draft_id: string;
  draft_type: string;
  title: string;
  body: string;
  status: string;
  requires_human_confirmation: boolean;
}

interface AskResponse {
  conversation_id: string;
  message_id: string;
  intent_code: string;
  guardrail_status: "allowed" | "blocked_injection" | "blocked_high_impact" | "blocked_rbac";
  redacted_prompt: string;
  answer_markdown: string;
  citations: PolicyCitation[];
  data_rows: DataPreviewRow[];
  draft_proposal: DraftSummary | null;
  suggested_followups: string[];
  created_at: string;
}

interface ConversationRow {
  id: string;
  title: string;
  context_module: string;
  updated_at: string;
}

interface MessageRow {
  id: string;
  role: string;
  intent_code: string;
  guardrail_status: string;
  redacted_content: string;
  structured_payload: {
    citations?: PolicyCitation[];
    data_rows?: DataPreviewRow[];
    draft_proposal?: DraftSummary | null;
  };
  created_at: string;
}

interface DraftRow {
  id: string;
  draft_type: string;
  title: string;
  body: string;
  status: string;
  published_entity_id: string | null;
  confirmed_at: string | null;
  created_at: string;
}

interface AnalyticsSeriesPoint {
  label: string;
  value: string;
  unit: string;
}

interface ConversationalAnalyticsResult {
  redacted_query: string;
  report_code: string;
  report_name: string;
  metric_definition: string;
  resolved_filters: Record<string, string | null>;
  chart_series: AnalyticsSeriesPoint[];
  table_columns: string[];
  table_rows: Array<Record<string, unknown>>;
  total_source_rows: number;
  export_csv_path: string;
  generated_at: string;
}

const guardrailTone: Record<string, BadgeTone> = {
  allowed: "success",
  blocked_injection: "danger",
  blocked_high_impact: "warning",
  blocked_rbac: "danger",
  pending_confirmation: "warning",
  confirmed_published: "success",
  discarded: "neutral",
};

export default function AiWorkspacePage() {
  const { token, me } = useAuth();
  const queryClient = useQueryClient();
  const { pushToast } = useToast();

  const canAnalytics = Boolean(me?.permissions.includes("ai.analytics.query"));
  const canConfirmDrafts = Boolean(me?.permissions.includes("ai.draft.confirm"));
  const canViewPayroll = Boolean(
    me?.permissions.includes("payroll.run.view") &&
      me?.sensitive_flags.includes("payroll.run.view")
  );

  const [tab, setTab] = React.useState<string>("copilot");
  const [activeConvId, setActiveConvId] = React.useState<string | null>(null);
  const [promptInput, setPromptInput] = React.useState("");
  const [latestResponse, setLatestResponse] = React.useState<AskResponse | null>(null);

  // Editable draft fields before Human Confirmation
  const [editDraftTitle, setEditDraftTitle] = React.useState("");
  const [editDraftBody, setEditDraftBody] = React.useState("");

  // Conversational Analytics state
  const [nlQuery, setNlQuery] = React.useState("Compare department-wise headcount");
  const [analyticsRes, setAnalyticsRes] = React.useState<ConversationalAnalyticsResult | null>(
    null
  );

  const promptsQ = useQuery({
    queryKey: ["ai", "prompts", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<string[]>("/ai/prompts", { token }),
  });

  const convsQ = useQuery({
    queryKey: ["ai", "conversations", me?.tenant_id],
    enabled: Boolean(token && tab === "copilot"),
    queryFn: () => apiFetch<ConversationRow[]>("/ai/conversations", { token }),
  });

  const msgsQ = useQuery({
    queryKey: ["ai", "messages", me?.tenant_id, activeConvId],
    enabled: Boolean(token && activeConvId && tab === "copilot"),
    queryFn: () =>
      apiFetch<MessageRow[]>(`/ai/conversations/${activeConvId}/messages`, { token }),
  });

  const draftsQ = useQuery({
    queryKey: ["ai", "drafts", me?.tenant_id],
    enabled: Boolean(token && canConfirmDrafts && tab === "drafts"),
    queryFn: () => apiFetch<DraftRow[]>("/ai/drafts", { token }),
  });

  const askMut = useMutation({
    mutationFn: (text: string) =>
      apiFetch<AskResponse>("/ai/copilot/ask", {
        method: "POST",
        token,
        body: JSON.stringify({
          prompt: text,
          conversation_id: activeConvId,
          context_module: "ai_workspace",
        }),
      }),
    onSuccess: (res) => {
      setActiveConvId(res.conversation_id);
      setLatestResponse(res);
      setPromptInput("");
      if (res.draft_proposal) {
        setEditDraftTitle(res.draft_proposal.title);
        setEditDraftBody(res.draft_proposal.body);
      }
      void queryClient.invalidateQueries({ queryKey: ["ai", "conversations"] });
      void queryClient.invalidateQueries({ queryKey: ["ai", "messages"] });
      void queryClient.invalidateQueries({ queryKey: ["ai", "drafts"] });
    },
    onError: (err: unknown) => {
      pushToast({
        tone: "danger",
        title: err instanceof ApiError ? err.message : "AI Co-Pilot query failed.",
      });
    },
  });

  const draftDecisionMut = useMutation({
    mutationFn: ({
      draftId,
      action,
      title,
      body,
    }: {
      draftId: string;
      action: "confirm_publish" | "discard";
      title?: string;
      body?: string;
    }) =>
      apiFetch<DraftRow>(`/ai/drafts/${draftId}/decision`, {
        method: "POST",
        token,
        body: JSON.stringify({
          action,
          edited_title: title || null,
          edited_body: body || null,
          is_pinned: false,
        }),
      }),
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: ["ai", "drafts"] });
      pushToast({
        tone: updated.status === "confirmed_published" ? "success" : "info",
        title:
          updated.status === "confirmed_published"
            ? "Human-confirmed AI Draft published to Announcements (logged ai_assisted=true)."
            : "AI Draft discarded.",
      });
    },
    onError: (err: unknown) => {
      pushToast({
        tone: "danger",
        title: err instanceof ApiError ? err.message : "Failed to process draft.",
      });
    },
  });

  const analyticsMut = useMutation({
    mutationFn: (q: string) =>
      apiFetch<ConversationalAnalyticsResult>("/ai/analytics/query", {
        method: "POST",
        token,
        body: JSON.stringify({ query: q }),
      }),
    onSuccess: (res) => {
      setAnalyticsRes(res);
    },
    onError: (err: unknown) => {
      pushToast({
        tone: "danger",
        title: err instanceof ApiError ? err.message : "Conversational Analytics blocked/failed.",
      });
    },
  });

  const downloadAnalyticsCsv = async (reportCode: string) => {
    const base = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
    const res = await fetch(`${base}/reports/${reportCode}/export`, {
      headers: { Authorization: `Bearer ${token ?? ""}` },
    });
    if (!res.ok) {
      pushToast({ tone: "danger", title: "CSV export failed." });
      return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${reportCode}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const presetAnalyticsQueries = [
    "Compare department-wise headcount",
    "Compare branch-wise workforce",
    "Show monthly attendance and absenteeism breakdown",
    "Identify overtime patterns across employees",
    "Show leave utilization by leave policy",
    "Compare employee exits and attrition types",
    ...(canViewPayroll
      ? [
          "Compare monthly payroll costs across runs",
          "Show statutory EPF, ESI, PT, and TDS deductions summary",
        ]
      : []),
  ];

  const maxSeriesVal = React.useMemo(() => {
    if (!analyticsRes || analyticsRes.chart_series.length === 0) return 1;
    return Math.max(1, ...analyticsRes.chart_series.map((p) => Number(p.value) || 0));
  }, [analyticsRes]);

  const dynamicTableColumns: DataColumn<Record<string, unknown>>[] = React.useMemo(() => {
    if (!analyticsRes) return [];
    return analyticsRes.table_columns.map((col) => ({
      key: col,
      header: col.replace(/_/g, " "),
      render: (row) => <span className="tabular-nums">{String(row[col] ?? "—")}</span>,
    }));
  }, [analyticsRes]);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-[22px] font-semibold tracking-tight">
              AI HR Co-Pilot &amp; Conversational Analytics
            </h1>
            <p className="text-[13px] text-[var(--karya-text-secondary)]">
              RBAC-scoped operational assistant, citation-grounded Policy Q&amp;A, human-confirmed
              drafts &amp; zero-raw-SQL natural-language analytics.
            </p>
          </div>
          <div className="flex items-center gap-2 rounded-[var(--karya-radius-sm)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] px-3 py-1.5 text-[12px] text-[var(--karya-text-secondary)]">
            <ShieldCheck className="h-4 w-4 text-[var(--karya-success-fg)]" />
            <span>PII Masked • Zero Raw SQL • Immutable AI Audit Log</span>
          </div>
        </div>

        <Tabs
          activeId={tab}
          onChange={setTab}
          items={[
            { id: "copilot", label: "AI HR Co-Pilot", count: convsQ.data?.length },
            ...(canAnalytics
              ? [{ id: "analytics", label: "Conversational Analytics" }]
              : []),
            ...(canConfirmDrafts
              ? [
                  {
                    id: "drafts",
                    label: "Human-in-the-Loop Drafts",
                    count: (draftsQ.data ?? []).filter((d) => d.status === "pending_confirmation")
                      .length,
                  },
                ]
              : []),
          ]}
        />

        {/* TAB 1: AI HR CO-PILOT */}
        {tab === "copilot" && (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            {/* Sidebar Thread List */}
            <Card className="space-y-3 p-4 lg:col-span-4">
              <div className="flex items-center justify-between">
                <span className="text-[13px] font-semibold">My Co-Pilot Sessions</span>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setActiveConvId(null);
                    setLatestResponse(null);
                  }}
                >
                  New Thread
                </Button>
              </div>
              <div className="max-h-96 divide-y divide-[var(--karya-border-default)] overflow-y-auto">
                {(convsQ.data ?? []).length === 0 ? (
                  <p className="py-6 text-center text-[12.5px] text-[var(--karya-text-muted)]">
                    No prior sessions yet. Select a suggested prompt to begin.
                  </p>
                ) : (
                  (convsQ.data ?? []).map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => {
                        setActiveConvId(c.id);
                        setLatestResponse(null);
                      }}
                      className={`flex w-full items-start gap-2 px-2.5 py-2.5 text-left text-[12.5px] transition-colors ${
                        activeConvId === c.id
                          ? "bg-[var(--karya-brand-soft)] font-medium text-[var(--karya-brand)]"
                          : "hover:bg-[var(--karya-bg-subtle)]"
                      }`}
                    >
                      <MessageSquare className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                      <span className="line-clamp-2">{c.title}</span>
                    </button>
                  ))
                )}
              </div>
            </Card>

            {/* Co-Pilot Main Panel */}
            <div className="space-y-4 lg:col-span-8">
              <Card className="space-y-4 p-5">
                <div className="space-y-2">
                  <div className="text-[12px] font-semibold uppercase tracking-wider text-[var(--karya-text-muted)]">
                    Role-Scoped Suggested Prompts
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {(promptsQ.data ?? []).map((p) => (
                      <button
                        key={p}
                        type="button"
                        disabled={askMut.isPending}
                        onClick={() => askMut.mutate(p)}
                        className="rounded-full border border-[var(--karya-border-default)] bg-[var(--karya-bg-subtle)] px-3 py-1 text-[12px] font-medium text-[var(--karya-text-secondary)] hover:border-[var(--karya-brand)] hover:text-[var(--karya-brand)]"
                      >
                        {p}
                      </button>
                    ))}
                  </div>
                </div>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (promptInput.trim().length >= 3) askMut.mutate(promptInput);
                  }}
                  className="flex items-end gap-2.5"
                >
                  <div className="flex-1">
                    <Input
                      label="Ask KaryaHR AI Co-Pilot"
                      value={promptInput}
                      onChange={(e) => setPromptInput(e.target.value)}
                      placeholder="e.g., Explain our leave policy, Show incomplete onboarding, Draft an employee communication..."
                    />
                  </div>
                  <Button
                    type="submit"
                    loading={askMut.isPending}
                    disabled={promptInput.trim().length < 3}
                  >
                    <Send className="h-3.5 w-3.5" />
                    <span>Ask Co-Pilot</span>
                  </Button>
                </form>
              </Card>

              {/* Inline Human-in-the-Loop Draft Confirmation Card */}
              {latestResponse?.draft_proposal && canConfirmDrafts && (
                <Card className="space-y-3 border-amber-300 p-5">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 text-[14px] font-semibold">
                      <FilePenLine className="h-4 w-4 text-amber-600" />
                      <span>AI Draft — Review &amp; Confirm Before Publishing</span>
                    </div>
                    <StatusBadge tone="warning">Human Confirmation Required</StatusBadge>
                  </div>
                  <Input
                    label="Announcement Title"
                    value={editDraftTitle}
                    onChange={(e) => setEditDraftTitle(e.target.value)}
                  />
                  <div className="flex flex-col gap-1.5">
                    <label className="text-[13px] font-medium">Announcement Content</label>
                    <textarea
                      rows={4}
                      value={editDraftBody}
                      onChange={(e) => setEditDraftBody(e.target.value)}
                      className="rounded-[var(--karya-radius-sm)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-3 text-[13px]"
                    />
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      loading={draftDecisionMut.isPending}
                      onClick={() =>
                        draftDecisionMut.mutate({
                          draftId: latestResponse.draft_proposal!.draft_id,
                          action: "confirm_publish",
                          title: editDraftTitle,
                          body: editDraftBody,
                        })
                      }
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      <span>Confirm &amp; Publish Announcement</span>
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      loading={draftDecisionMut.isPending}
                      onClick={() =>
                        draftDecisionMut.mutate({
                          draftId: latestResponse.draft_proposal!.draft_id,
                          action: "discard",
                        })
                      }
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      <span>Discard Draft</span>
                    </Button>
                  </div>
                </Card>
              )}

              {/* Thread Transcript */}
              <Card className="divide-y divide-[var(--karya-border-default)]">
                {(msgsQ.data ?? []).length === 0 ? (
                  <div className="p-10 text-center text-[13px] text-[var(--karya-text-muted)]">
                    <Sparkles className="mx-auto mb-2 h-5 w-5 text-[var(--karya-brand)]" />
                    Ask any policy, onboarding, attendance, leave, or payroll exception question.
                  </div>
                ) : (
                  (msgsQ.data ?? []).map((m) => (
                    <div key={m.id} className="space-y-2.5 p-4 text-[13px]">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold capitalize">
                          {m.role === "user" ? "You (PII-Scrubbed)" : "KaryaHR AI Co-Pilot"}
                        </span>
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-[11px] text-[var(--karya-text-muted)]">
                            {m.intent_code}
                          </span>
                          <StatusBadge tone={guardrailTone[m.guardrail_status] ?? "neutral"}>
                            {m.guardrail_status.replace(/_/g, " ")}
                          </StatusBadge>
                        </div>
                      </div>

                      {m.guardrail_status !== "allowed" && m.role === "assistant" && (
                        <div className="flex items-center gap-2 rounded bg-red-50/70 px-3 py-2 text-[12px] text-red-900">
                          <ShieldAlert className="h-4 w-4 shrink-0" />
                          <span>Intercepted by KaryaHR AI Security / RBAC Policy.</span>
                        </div>
                      )}

                      <p className="whitespace-pre-line leading-relaxed">{m.redacted_content}</p>

                      {(m.structured_payload?.citations ?? []).length > 0 && (
                        <div className="space-y-1.5 pt-1">
                          <div className="flex items-center gap-1.5 text-[12px] font-semibold text-[var(--karya-text-secondary)]">
                            <BookMarked className="h-3.5 w-3.5 text-[var(--karya-brand)]" />
                            <span>Policy Source Citations</span>
                          </div>
                          {(m.structured_payload.citations ?? []).map((c) => (
                            <div
                              key={c.policy_id}
                              className="rounded bg-[var(--karya-bg-subtle)] p-2.5 text-[12px]"
                            >
                              <div className="font-medium">
                                {c.title} ({c.version_label}) • {c.category}
                              </div>
                              <div className="mt-0.5 text-[var(--karya-text-secondary)]">
                                {c.excerpt}
                              </div>
                            </div>
                          ))}
                        </div>
                      )}

                      {(m.structured_payload?.data_rows ?? []).length > 0 && (
                        <div className="divide-y divide-[var(--karya-border-default)] rounded border border-[var(--karya-border-default)]">
                          {(m.structured_payload.data_rows ?? []).map((row, idx) => (
                            <div
                              key={`${row.label}-${idx}`}
                              className="flex items-center justify-between px-3 py-2 text-[12px]"
                            >
                              <div>
                                <div className="font-medium">{row.label}</div>
                                <div className="text-[var(--karya-text-secondary)]">
                                  {row.detail}
                                </div>
                              </div>
                              {row.href && (
                                <Link
                                  href={row.href}
                                  className="font-medium text-[var(--karya-brand)] hover:underline"
                                >
                                  View Record →
                                </Link>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  ))
                )}
              </Card>
            </div>
          </div>
        )}

        {/* TAB 2: CONVERSATIONAL ANALYTICS (NL -> VALIDATED REPORT SPEC) */}
        {tab === "analytics" && canAnalytics && (
          <div className="space-y-5">
            <Card className="space-y-4 p-5">
              <div className="space-y-2">
                <div className="text-[12px] font-semibold uppercase tracking-wider text-[var(--karya-text-muted)]">
                  Natural-Language Analytical Queries (Zero Raw SQL)
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {presetAnalyticsQueries.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => {
                        setNlQuery(q);
                        analyticsMut.mutate(q);
                      }}
                      className="rounded-full border border-[var(--karya-border-default)] bg-[var(--karya-bg-subtle)] px-3 py-1 text-[12px] font-medium text-[var(--karya-text-secondary)] hover:border-[var(--karya-brand)] hover:text-[var(--karya-brand)]"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (nlQuery.trim().length >= 3) analyticsMut.mutate(nlQuery);
                }}
                className="flex items-end gap-2.5"
              >
                <div className="flex-1">
                  <Input
                    label="Describe the Workforce, Attendance, Leave, Exit, or Payroll Report"
                    value={nlQuery}
                    onChange={(e) => setNlQuery(e.target.value)}
                  />
                </div>
                <Button
                  type="submit"
                  loading={analyticsMut.isPending}
                  disabled={nlQuery.trim().length < 3}
                >
                  <BarChart3 className="h-3.5 w-3.5" />
                  <span>Generate Report</span>
                </Button>
              </form>
            </Card>

            {analyticsRes && (
              <div className="space-y-4">
                {/* Traceability & Definition Header */}
                <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="text-[15px] font-semibold">{analyticsRes.report_name}</span>
                      <StatusBadge tone="info">{analyticsRes.report_code}</StatusBadge>
                      <span className="tabular-nums text-[12px] text-[var(--karya-text-secondary)]">
                        ({analyticsRes.total_source_rows} verified source rows)
                      </span>
                    </div>
                    <p className="text-[12.5px] text-[var(--karya-text-secondary)]">
                      <strong>Definition:</strong> {analyticsRes.metric_definition} •{" "}
                      <strong>Group By:</strong>{" "}
                      <code>{analyticsRes.resolved_filters.group_by}</code> •{" "}
                      <strong>Metric:</strong> <code>{analyticsRes.resolved_filters.metric}</code>
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => void downloadAnalyticsCsv(analyticsRes.report_code)}
                  >
                    <FileDown className="h-3.5 w-3.5" />
                    <span>Export Verified CSV</span>
                  </Button>
                </Card>

                {/* Chart Breakdown */}
                <Card className="space-y-3 p-5">
                  <h3 className="text-[14px] font-semibold">Aggregated Breakdown</h3>
                  {analyticsRes.chart_series.length === 0 ? (
                    <p className="text-[13px] text-[var(--karya-text-muted)]">
                      No matching rows in the selected period.
                    </p>
                  ) : (
                    <div className="space-y-2.5">
                      {analyticsRes.chart_series.map((pt) => {
                        const pct = Math.min(
                          100,
                          Math.round(((Number(pt.value) || 0) / maxSeriesVal) * 100)
                        );
                        return (
                          <div key={pt.label} className="space-y-1 text-[12.5px]">
                            <div className="flex items-center justify-between">
                              <span className="font-medium">{pt.label}</span>
                              <span className="tabular-nums font-semibold">
                                {pt.unit === "inr" ? `₹${pt.value}` : `${pt.value} (${pt.unit})`}
                              </span>
                            </div>
                            <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--karya-bg-subtle)]">
                              <div
                                className="h-full bg-[var(--karya-brand)] transition-all"
                                style={{ width: `${pct}%` }}
                              />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </Card>

                {/* Source Data Table */}
                <DataTable
                  columns={dynamicTableColumns}
                  rows={analyticsRes.table_rows}
                  rowKey={(r) => JSON.stringify(r)}
                  emptyTitle="No source rows"
                  emptyDescription="No underlying records matched the validated report filter criteria."
                />
              </div>
            )}
          </div>
        )}

        {/* TAB 3: HUMAN-IN-THE-LOOP AI DRAFTS QUEUE */}
        {tab === "drafts" && canConfirmDrafts && (
          <Card className="divide-y divide-[var(--karya-border-default)]">
            {(draftsQ.data ?? []).length === 0 ? (
              <div className="p-8 text-center text-[13px] text-[var(--karya-text-muted)]">
                No AI communication drafts generated yet.
              </div>
            ) : (
              (draftsQ.data ?? []).map((d) => (
                <div key={d.id} className="space-y-2 px-4 py-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-medium text-[14px]">{d.title}</span>
                      <StatusBadge tone={guardrailTone[d.status] ?? "neutral"}>
                        {d.status.replace(/_/g, " ")}
                      </StatusBadge>
                    </div>
                    {d.status === "pending_confirmation" && (
                      <div className="flex items-center gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            draftDecisionMut.mutate({ draftId: d.id, action: "discard" })
                          }
                        >
                          Discard
                        </Button>
                        <Button
                          size="sm"
                          onClick={() =>
                            draftDecisionMut.mutate({ draftId: d.id, action: "confirm_publish" })
                          }
                        >
                          Confirm &amp; Publish
                        </Button>
                      </div>
                    )}
                  </div>
                  <p className="whitespace-pre-line text-[12.5px] text-[var(--karya-text-secondary)]">
                    {d.body}
                  </p>
                </div>
              ))
            )}
          </Card>
        )}
      </div>
    </AppShell>
  );
}
