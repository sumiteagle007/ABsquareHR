"use client";

import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api-client";
import { generateId } from "@/lib/utils";
import { useAuth } from "@/lib/auth-context";
import { AppShell } from "@/components/layout/app-shell";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { DataTable, type DataColumn } from "@/components/ui/data-table";
import { Drawer } from "@/components/ui/drawer";
import { Input } from "@/components/ui/input";
import { Tabs } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";

interface Branch {
  id: string;
  name: string;
  state_code: string;
  country_code: string;
  timezone: string;
}

interface Department {
  id: string;
  name: string;
  code: string;
}

interface Designation {
  id: string;
  name: string;
  code: string;
}

interface PayGroup {
  id: string;
  name: string;
  pay_day_of_month: number;
  attendance_cutoff_start_day: number;
  attendance_cutoff_end_day: number;
  day_calc_basis: string;
}

interface OrgSettings {
  multi_entity_enabled: boolean;
  enable_grades: boolean;
  enable_cost_centers: boolean;
  enable_dotted_manager: boolean;
  enable_employee_categories: boolean;
}

export default function OrganizationPage() {
  const { token, me } = useAuth();
  const queryClient = useQueryClient();
  const { pushToast } = useToast();

  const [tab, setTab] = React.useState("branches");
  const [drawerOpen, setDrawerOpen] = React.useState(false);

  const [name, setName] = React.useState("");
  const [codeOrState, setCodeOrState] = React.useState("");
  const [dayBasis, setDayBasis] = React.useState<"calendar_days" | "fixed_30" | "working_days">(
    "calendar_days"
  );

  const branchesQ = useQuery({
    queryKey: ["org", "branches", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<Branch[]>("/org/branches", { token }),
  });
  const deptsQ = useQuery({
    queryKey: ["org", "departments", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<Department[]>("/org/departments", { token }),
  });
  const desigsQ = useQuery({
    queryKey: ["org", "designations", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<Designation[]>("/org/designations", { token }),
  });
  const payGroupsQ = useQuery({
    queryKey: ["org", "pay-groups", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<PayGroup[]>("/org/pay-groups", { token }),
  });
  const settingsQ = useQuery({
    queryKey: ["org", "settings", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<OrgSettings>("/org/settings", { token }),
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      if (tab === "branches") {
        return apiFetch("/org/branches", {
          method: "POST",
          token,
          idempotencyKey: generateId(),
          body: JSON.stringify({ name, state_code: codeOrState }),
        });
      }
      if (tab === "departments") {
        return apiFetch("/org/departments", {
          method: "POST",
          token,
          idempotencyKey: generateId(),
          body: JSON.stringify({ name, code: codeOrState }),
        });
      }
      if (tab === "designations") {
        return apiFetch("/org/designations", {
          method: "POST",
          token,
          idempotencyKey: generateId(),
          body: JSON.stringify({ name, code: codeOrState }),
        });
      }
      return apiFetch("/org/pay-groups", {
        method: "POST",
        token,
        idempotencyKey: generateId(),
        body: JSON.stringify({ name, day_calc_basis: dayBasis }),
      });
    },
    onSuccess: () => {
      setDrawerOpen(false);
      setName("");
      setCodeOrState("");
      void queryClient.invalidateQueries({ queryKey: ["org"] });
      pushToast({ tone: "success", title: "Organization record saved" });
    },
    onError: (err) => {
      pushToast({
        tone: "error",
        title: "Could not save organization record",
        description: err instanceof ApiError ? err.message : undefined,
      });
    },
  });

  const toggleSetting = useMutation({
    mutationFn: (patch: Partial<OrgSettings>) =>
      apiFetch<OrgSettings>("/org/settings", {
        method: "PATCH",
        token,
        body: JSON.stringify(patch),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["org", "settings"] });
      pushToast({ tone: "success", title: "Organization setting updated" });
    },
  });

  const branchCols: DataColumn<Branch>[] = [
    { key: "name", header: "Branch Name", sortable: true, sortValue: (r) => r.name, render: (r) => r.name },
    {
      key: "state",
      header: "State",
      sortable: true,
      sortValue: (r) => r.state_code,
      render: (r) => <span className="font-mono text-[12px]">{r.state_code}</span>,
    },
    { key: "country", header: "Country", render: (r) => r.country_code },
    { key: "tz", header: "Timezone", render: (r) => r.timezone },
  ];

  const deptCols: DataColumn<Department>[] = [
    { key: "name", header: "Department", sortable: true, sortValue: (r) => r.name, render: (r) => r.name },
    { key: "code", header: "Code", render: (r) => <span className="font-mono text-[12px]">{r.code}</span> },
  ];

  const desigCols: DataColumn<Designation>[] = [
    { key: "name", header: "Designation", sortable: true, sortValue: (r) => r.name, render: (r) => r.name },
    { key: "code", header: "Code", render: (r) => <span className="font-mono text-[12px]">{r.code}</span> },
  ];

  const pgCols: DataColumn<PayGroup>[] = [
    { key: "name", header: "Pay Group", render: (r) => r.name },
    { key: "cutoff", header: "Cutoff Window", render: (r) => `Day ${r.attendance_cutoff_start_day}–${r.attendance_cutoff_end_day}` },
    { key: "basis", header: "Day Basis", render: (r) => <StatusBadge tone="info">{r.day_calc_basis}</StatusBadge> },
  ];

  return (
    <AppShell>
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-[24px] font-semibold tracking-tight">Organization Structure</h1>
            <p className="text-[14px] text-[var(--karya-text-secondary)]">
              Branches (state-mapped for PT/LWF), departments, designations, pay groups, and progressive toggles.
            </p>
          </div>
          {tab !== "settings" && (
            <Button onClick={() => setDrawerOpen(true)}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add {tab === "branches" ? "Branch" : tab === "departments" ? "Department" : tab === "designations" ? "Designation" : "Pay Group"}
            </Button>
          )}
        </div>

        <Tabs
          activeId={tab}
          onChange={setTab}
          items={[
            { id: "branches", label: "Branches", count: branchesQ.data?.length },
            { id: "departments", label: "Departments", count: deptsQ.data?.length },
            { id: "designations", label: "Designations", count: desigsQ.data?.length },
            { id: "pay_groups", label: "Pay Groups", count: payGroupsQ.data?.length },
            { id: "settings", label: "Optional Toggles" },
          ]}
        />

        {tab === "branches" && (
          <DataTable
            columns={branchCols}
            rows={branchesQ.data ?? []}
            rowKey={(r) => r.id}
            isLoading={branchesQ.isLoading}
            emptyTitle="No branches added yet"
            emptyDescription="Add your first branch with its Indian State code to drive PT, LWF, and Holiday Calendars."
            emptyAction={<Button onClick={() => setDrawerOpen(true)}>Add Branch</Button>}
          />
        )}

        {tab === "departments" && (
          <DataTable
            columns={deptCols}
            rows={deptsQ.data ?? []}
            rowKey={(r) => r.id}
            isLoading={deptsQ.isLoading}
            emptyTitle="No departments added yet"
            emptyDescription="Create departments to organize reporting teams and policy overrides."
            emptyAction={<Button onClick={() => setDrawerOpen(true)}>Add Department</Button>}
          />
        )}

        {tab === "designations" && (
          <DataTable
            columns={desigCols}
            rows={desigsQ.data ?? []}
            rowKey={(r) => r.id}
            isLoading={desigsQ.isLoading}
            emptyTitle="No designations added yet"
            emptyDescription="Define job titles before importing or creating employees."
            emptyAction={<Button onClick={() => setDrawerOpen(true)}>Add Designation</Button>}
          />
        )}

        {tab === "pay_groups" && (
          <DataTable
            columns={pgCols}
            rows={payGroupsQ.data ?? []}
            rowKey={(r) => r.id}
            isLoading={payGroupsQ.isLoading}
            emptyTitle="No pay groups configured"
            emptyDescription="Create pay groups for different cutoffs (e.g., 1st–31st Salaried vs. 25th–24th Contract)."
            emptyAction={<Button onClick={() => setDrawerOpen(true)}>Add Pay Group</Button>}
          />
        )}

        {tab === "settings" && settingsQ.data && (
          <Card>
            <h2 className="text-[16px] font-semibold">Optional Organizational Dimensions</h2>
            <p className="mt-1 text-[13px] text-[var(--karya-text-secondary)]">
              Keep your workspace lean on Day 1, and unlock extra hierarchy fields as you scale.
            </p>
            <div className="mt-4 divide-y divide-[var(--karya-border-default)]">
              {(
                [
                  ["enable_grades", "Grades / Bands", "Enable job grades for leave and expense limits"],
                  ["enable_cost_centers", "Cost Centers", "Enable project/department payroll JV grouping"],
                  ["enable_dotted_manager", "Dotted-Line Manager", "Track matrix / project reporting managers"],
                  ["enable_employee_categories", "Employee Categories", "Classify Office, Field Sales, and Shift workers"],
                ] as const
              ).map(([key, title, desc]) => (
                <div key={key} className="flex items-center justify-between py-3">
                  <div>
                    <p className="text-[14px] font-medium">{title}</p>
                    <p className="text-[12px] text-[var(--karya-text-secondary)]">{desc}</p>
                  </div>
                  <input
                    type="checkbox"
                    aria-label={title}
                    checked={settingsQ.data[key]}
                    onChange={(e) => toggleSetting.mutate({ [key]: e.target.checked })}
                    className="h-5 w-5 accent-[var(--karya-brand)]"
                  />
                </div>
              ))}
            </div>
          </Card>
        )}
      </div>

      <Drawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title={`Add ${tab === "branches" ? "Branch" : tab === "departments" ? "Department" : tab === "designations" ? "Designation" : "Pay Group"}`}
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="space-y-4"
        >
          <Input
            label="Name"
            required
            placeholder={tab === "branches" ? "Mumbai HQ" : tab === "departments" ? "Engineering" : "Software Engineer"}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          {tab !== "pay_groups" ? (
            <Input
              label={tab === "branches" ? "State Code (e.g. MH, KA, TN)" : "Code"}
              required
              placeholder={tab === "branches" ? "MH" : "ENG"}
              value={codeOrState}
              onChange={(e) => setCodeOrState(e.target.value)}
            />
          ) : (
            <div className="flex flex-col gap-1.5">
              <label htmlFor="day_calc_basis" className="text-[13px] font-medium">
                Daily Rate Denominator
              </label>
              <select
                id="day_calc_basis"
                value={dayBasis}
                onChange={(e) =>
                  setDayBasis(e.target.value as "calendar_days" | "fixed_30" | "working_days")
                }
                className="h-10 rounded-[var(--karya-radius-sm)] border border-[var(--karya-border-default)] px-3 text-[14px]"
              >
                <option value="calendar_days">Calendar Days (28/29/30/31)</option>
                <option value="fixed_30">Fixed 30 Days</option>
                <option value="working_days">Working Days (Excl. Weekly Offs)</option>
              </select>
            </div>
          )}
          <div className="flex justify-end gap-2 pt-4">
            <Button variant="outline" onClick={() => setDrawerOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={createMutation.isPending}>
              Save
            </Button>
          </div>
        </form>
      </Drawer>
    </AppShell>
  );
}
