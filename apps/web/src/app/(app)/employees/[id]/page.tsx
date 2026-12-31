"use client";

import * as React from "react";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, ApiError } from "@/lib/api-client";
import { generateId } from "@/lib/utils";
import { useAuth } from "@/lib/auth-context";
import { AppShell } from "@/components/layout/app-shell";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Drawer } from "@/components/ui/drawer";
import { Input } from "@/components/ui/input";
import { SearchableSelect } from "@/components/ui/searchable-select";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { formatLabel } from "@/lib/format-label";
import { useUrlTab } from "@/lib/url-state";
import {
  assignableWorkspaceRoles,
  preservedAssignedRoles,
  WorkspaceRoleChecklist,
  type AssignableRole,
} from "@/components/employees/workspace-role-checklist";

interface CompHistory {
  id: string;
  effective_from: string;
  effective_to: string | null;
  annual_ctc: string;
  monthly_gross: string;
  revision_reason: string;
  arrears_processed: boolean;
}

interface JobHistory {
  id: string;
  effective_from: string;
  effective_to: string | null;
  change_reason: string;
}

interface OrgRef {
  id: string;
  name: string;
}

interface EmployeeDetail {
  id: string;
  emp_code: string;
  first_name: string;
  last_name: string;
  work_email: string;
  phone: string | null;
  dob: string | null;
  gender: string | null;
  branch_id: string;
  dept_id: string;
  designation_id: string;
  employment_type: string;
  employee_category: string | null;
  status: string;
  doj: string;
  probation_end_date: string | null;
  contract_end_date: string | null;
  membership_id: string | null;
  assigned_roles: string[];
  manager_id: string | null;
  manager_name: string | null;
  manager_needs_reassignment: boolean;
  shift_id: string | null;
  shift_name: string | null;
  sensitive_data: {
    pan?: string | null;
    aadhaar_last4?: string | null;
    uan?: string | null;
    bank_account_masked?: string | null;
    bank_ifsc?: string | null;
  } | null;
  job_history: JobHistory[];
  compensation_history: CompHistory[] | null;
  documents: { id: string; doc_type: string; file_name: string; scan_status: string }[];
}

export default function Employee360Page() {
  const params = useParams<{ id: string }>();
  const { token, me } = useAuth();
  const queryClient = useQueryClient();
  const { pushToast } = useToast();

  const [tab, setTab] = useUrlTab("overview");
  const [revDrawer, setRevDrawer] = React.useState(false);
  const [revDate, setRevDate] = React.useState("");
  const [revCtc, setRevCtc] = React.useState("");
  const [revReason, setRevReason] = React.useState("Annual Increment");

  const [accessDrawer, setAccessDrawer] = React.useState(false);
  const [accessPassword, setAccessPassword] = React.useState("");
  const [selectedRoles, setSelectedRoles] = React.useState<string[]>(["employee"]);
  const [editOpen, setEditOpen] = React.useState(false);
  const [editCode, setEditCode] = React.useState("");
  const [editManagerId, setEditManagerId] = React.useState("");
  const [editShiftId, setEditShiftId] = React.useState("");
  const [editShiftFrom, setEditShiftFrom] = React.useState("");
  const [editFirstName, setEditFirstName] = React.useState("");
  const [editLastName, setEditLastName] = React.useState("");
  const [editEmail, setEditEmail] = React.useState("");
  const [editPhone, setEditPhone] = React.useState("");
  const [editDob, setEditDob] = React.useState("");
  const [editGender, setEditGender] = React.useState("");
  const [editBranchId, setEditBranchId] = React.useState("");
  const [editDeptId, setEditDeptId] = React.useState("");
  const [editDesignationId, setEditDesignationId] = React.useState("");
  const [editEmploymentType, setEditEmploymentType] = React.useState("full_time");
  const [editCategory, setEditCategory] = React.useState("");
  const [editStatus, setEditStatus] = React.useState("active");
  const [editDoj, setEditDoj] = React.useState("");
  const [editProbationEnd, setEditProbationEnd] = React.useState("");
  const [editContractEnd, setEditContractEnd] = React.useState("");
  const [editJobFrom, setEditJobFrom] = React.useState("");
  const [editChangeReason, setEditChangeReason] = React.useState("restructure");

  const canEditMaster = Boolean(
    me?.role_codes.some((role) =>
      ["company_owner", "company_admin", "hr_head", "hr_executive"].includes(role)
    )
  );
  const canEditManager = Boolean(
    canEditMaster || me?.role_codes.includes("dept_head")
  );
  const managersQ = useQuery({
    queryKey: ["employees", "picker", me?.tenant_id],
    enabled: Boolean(token && editOpen && canEditManager),
    queryFn: () =>
      apiFetch<{ id: string; emp_code: string; first_name: string; last_name: string }[]>(
        "/employees/picker?active_only=true",
        { token }
      ),
  });
  const shiftsQ = useQuery({
    queryKey: ["attendance", "shifts", me?.tenant_id],
    enabled: Boolean(token && editOpen && canEditManager),
    queryFn: () => apiFetch<{ id: string; name: string }[]>("/attendance/shifts", { token }),
  });
  const branchesQ = useQuery({
    queryKey: ["org", "branches", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<OrgRef[]>("/org/branches", { token }),
  });
  const deptsQ = useQuery({
    queryKey: ["org", "departments", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<OrgRef[]>("/org/departments", { token }),
  });
  const desigsQ = useQuery({
    queryKey: ["org", "designations", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<OrgRef[]>("/org/designations", { token }),
  });
  const saveEdit = useMutation({
    mutationFn: () =>
      apiFetch(`/employees/${params.id}`, {
        method: "PATCH",
        token,
        body: JSON.stringify({
          emp_code: editCode,
          ...(canEditManager ? { manager_id: editManagerId || null } : {}),
          ...(canEditManager && editShiftId
            ? { shift_id: editShiftId, shift_effective_from: editShiftFrom || undefined }
            : {}),
          ...(canEditMaster
            ? {
                first_name: editFirstName,
                last_name: editLastName,
                work_email: editEmail,
                phone: editPhone.trim() || null,
                dob: editDob || null,
                gender: editGender || null,
                branch_id: editBranchId,
                dept_id: editDeptId,
                designation_id: editDesignationId,
                employment_type: editEmploymentType,
                employee_category: editCategory.trim() || null,
                status: editStatus,
                doj: editDoj,
                probation_end_date: editProbationEnd || null,
                contract_end_date: editContractEnd || null,
                job_effective_from: editJobFrom || undefined,
                change_reason: editChangeReason,
              }
            : {}),
        }),
      }),
    onSuccess: () => {
      setEditOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["employees", "detail", params.id] });
      pushToast({ tone: "success", title: "Employee updated" });
    },
    onError: (err) => {
      pushToast({
        tone: "error",
        title: "Could not update employee",
        description: err instanceof ApiError ? err.message : undefined,
      });
    },
  });

  const detailQ = useQuery({
    queryKey: ["employees", "detail", params.id],
    enabled: Boolean(token && params.id),
    queryFn: () => apiFetch<EmployeeDetail>(`/employees/${params.id}`, { token }),
  });
  const canManageAccess = Boolean(
    me?.permissions.includes("emp.create") || me?.permissions.includes("roles.edit")
  );
  const rolesQ = useQuery({
    queryKey: ["builders", "roles", me?.tenant_id],
    enabled: Boolean(token && canManageAccess && me?.permissions.includes("roles.view")),
    queryFn: () => apiFetch<AssignableRole[]>("/builders/roles", { token }),
  });
  const assignableRoles = assignableWorkspaceRoles(rolesQ.data, me?.role_codes);

  const reviseComp = useMutation({
    mutationFn: () =>
      apiFetch(`/employees/${params.id}/compensation-revisions`, {
        method: "POST",
        token,
        idempotencyKey: generateId(),
        body: JSON.stringify({
          effective_from: revDate,
          annual_ctc: revCtc,
          revision_reason: revReason,
        }),
      }),
    onSuccess: () => {
      setRevDrawer(false);
      void queryClient.invalidateQueries({ queryKey: ["employees", "detail", params.id] });
      pushToast({ tone: "success", title: "Salary revision recorded" });
    },
    onError: (err) => {
      pushToast({
        tone: "error",
        title: "Revision rejected",
        description: err instanceof ApiError ? err.message : undefined,
      });
    },
  });

  const provisionAccessMut = useMutation({
    mutationFn: () =>
      apiFetch(`/employees/${params.id}/provision-access`, {
        method: "POST",
        token,
        body: JSON.stringify({
          password: accessPassword.trim() || null,
          role_codes: Array.from(
            new Set([
              "employee",
              ...selectedRoles.filter((code) => code !== "company_owner"),
              ...preservedAssignedRoles(detailQ.data?.assigned_roles, me?.role_codes).filter(
                (code) => code !== "company_owner"
              ),
            ])
          ),
        }),
      }),
    onSuccess: () => {
      setAccessDrawer(false);
      setAccessPassword("");
      void queryClient.invalidateQueries({ queryKey: ["employees", "detail", params.id] });
      pushToast({ tone: "success", title: "Workspace login & RBAC role updated" });
    },
    onError: (err) => {
      pushToast({
        tone: "error",
        title: "Could not update workspace access",
        description: err instanceof ApiError ? err.message : undefined,
      });
    },
  });

  if (detailQ.isLoading) {
    return (
      <AppShell>
        <div className="space-y-4">
          <Skeleton className="h-10 w-72" />
          <Skeleton className="h-64 w-full" />
        </div>
      </AppShell>
    );
  }

  if (detailQ.isError || !detailQ.data) {
    const status = detailQ.error instanceof ApiError ? detailQ.error.status : 0;
    const title =
      status === 403
        ? "You do not have access to this employee"
        : status === 404
          ? "Employee not found"
          : "Could not load this employee";
    return (
      <AppShell>
        <div className="rounded-[var(--absquare-radius-md)] border border-[var(--absquare-border-default)] p-6">
          <h1 className="type-heading font-semibold">{title}</h1>
          <p className="mt-2 type-body text-[var(--absquare-text-secondary)]">
            {detailQ.error instanceof ApiError
              ? detailQ.error.message
              : "The employee profile could not be loaded."}
          </p>
        </div>
      </AppShell>
    );
  }

  const emp = detailQ.data;
  const orgName = (rows: OrgRef[] | undefined, id: string | null | undefined) =>
    rows?.find((row) => row.id === id)?.name ?? "—";
  const canViewComp = emp.compensation_history !== null;
  const canCreateComp = Boolean(me?.permissions.includes("emp.compensation.create"));

  const tabs = [
    { id: "overview", label: "Overview & Job" },
    ...(canViewComp ? [{ id: "compensation", label: "Compensation", count: emp.compensation_history?.length }] : []),
    { id: "documents", label: "Documents", count: emp.documents.length },
    { id: "history", label: "Job History", count: emp.job_history.length },
  ];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <h1 className="type-display font-semibold tracking-tight">
                {emp.first_name} {emp.last_name}
              </h1>
              <span className="rounded bg-[var(--absquare-bg-subtle)] px-2 py-1 font-mono type-caption">
                {emp.emp_code}
              </span>
              <StatusBadge tone={emp.status === "active" ? "success" : "warning"}>
                {formatLabel(emp.status)}
              </StatusBadge>
            </div>
            <p className="mt-1 type-body text-[var(--absquare-text-secondary)]">
              {emp.work_email} • Joined {emp.doj} •{" "}
              {emp.membership_id
                ? `Roles: ${(emp.assigned_roles || []).map((role) => formatLabel(role)).join(", ") || "Employee"}`
                : "No workspace login"}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {canEditManager && (
              <Button
                variant="outline"
                onClick={() => {
                  setEditCode(emp.emp_code);
                  setEditManagerId(emp.manager_id ?? "");
                  setEditShiftId(emp.shift_id ?? "");
                  setEditShiftFrom(new Date().toISOString().slice(0, 10));
                  setEditFirstName(emp.first_name);
                  setEditLastName(emp.last_name);
                  setEditEmail(emp.work_email);
                  setEditPhone(emp.phone ?? "");
                  setEditDob(emp.dob ?? "");
                  setEditGender(emp.gender ?? "");
                  setEditBranchId(emp.branch_id);
                  setEditDeptId(emp.dept_id);
                  setEditDesignationId(emp.designation_id);
                  setEditEmploymentType(emp.employment_type);
                  setEditCategory(emp.employee_category ?? "");
                  setEditStatus(emp.status);
                  setEditDoj(emp.doj);
                  setEditProbationEnd(emp.probation_end_date ?? "");
                  setEditContractEnd(emp.contract_end_date ?? "");
                  setEditJobFrom(new Date().toISOString().slice(0, 10));
                  setEditChangeReason("restructure");
                  setEditOpen(true);
                }}
              >
                Edit Employee
              </Button>
            )}
            {canManageAccess && (
              <Button
                variant="outline"
                onClick={() => {
                  const current = Array.from(
                    new Set(["employee", ...(emp.assigned_roles || [])])
                  );
                  setSelectedRoles(current);
                  setAccessDrawer(true);
                }}
              >
                {emp.membership_id ? "Manage Login & Roles" : "Provision Login"}
              </Button>
            )}
            {canCreateComp && (
              <Button variant="outline" onClick={() => setRevDrawer(true)}>
                Revise Salary
              </Button>
            )}
          </div>
        </div>

        <Tabs items={tabs} activeId={tab} onChange={setTab} />

        {tab === "overview" && (
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <h2 className="type-body font-semibold">Employment Details</h2>
              <dl className="mt-4 space-y-2 type-body">
                <div className="flex justify-between">
                  <dt className="text-[var(--absquare-text-secondary)]">Employee Code</dt>
                  <dd className="font-mono font-medium">{emp.emp_code}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-[var(--absquare-text-secondary)]">Phone</dt>
                  <dd className="text-right font-medium">{emp.phone ?? "—"}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-[var(--absquare-text-secondary)]">Date of Birth</dt>
                  <dd className="tabular-nums font-medium">{emp.dob ?? "—"}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-[var(--absquare-text-secondary)]">Gender</dt>
                  <dd className="text-right font-medium">{emp.gender ? formatLabel(emp.gender) : "—"}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-[var(--absquare-text-secondary)]">Branch</dt>
                  <dd className="text-right font-medium">{orgName(branchesQ.data, emp.branch_id)}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-[var(--absquare-text-secondary)]">Department</dt>
                  <dd className="text-right font-medium">{orgName(deptsQ.data, emp.dept_id)}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-[var(--absquare-text-secondary)]">Designation</dt>
                  <dd className="text-right font-medium">{orgName(desigsQ.data, emp.designation_id)}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-[var(--absquare-text-secondary)]">Reporting Manager</dt>
                  <dd className="text-right font-medium">{emp.manager_name ?? "Not assigned"}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-[var(--absquare-text-secondary)]">Default Shift</dt>
                  <dd className="text-right font-medium">{emp.shift_name ?? "Policy / unassigned"}</dd>
                </div>
                {emp.manager_needs_reassignment && (
                  <p className="rounded bg-[var(--absquare-warning-bg)] px-2 py-1 type-caption text-[var(--absquare-warning-fg)]">
                    Reporting manager is inactive. Reassign this employee.
                  </p>
                )}
                <div className="flex justify-between">
                  <dt className="text-[var(--absquare-text-secondary)]">Employment Type</dt>
                  <dd className="font-medium">{formatLabel(emp.employment_type)}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--absquare-text-secondary)]">Date of Joining</dt>
                  <dd className="tabular-nums font-medium">{emp.doj}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--absquare-text-secondary)]">Probation Ends</dt>
                  <dd className="tabular-nums font-medium">{emp.probation_end_date ?? "Confirmed"}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--absquare-text-secondary)]">Contract Ends</dt>
                  <dd className="tabular-nums font-medium">{emp.contract_end_date ?? "—"}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-[var(--absquare-text-secondary)]">Category</dt>
                  <dd className="text-right font-medium">{emp.employee_category ?? "—"}</dd>
                </div>
              </dl>
            </Card>

            {emp.sensitive_data && (
              <Card>
                <h2 className="type-body font-semibold">Statutory &amp; Bank Vault</h2>
                <dl className="mt-4 space-y-2 type-body">
                  <div className="flex justify-between">
                    <dt className="text-[var(--absquare-text-secondary)]">PAN</dt>
                    <dd className="font-mono">{emp.sensitive_data.pan ?? "—"}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-[var(--absquare-text-secondary)]">Aadhaar (Masked)</dt>
                    <dd className="font-mono">
                      {emp.sensitive_data.aadhaar_last4
                        ? `XXXX-XXXX-${emp.sensitive_data.aadhaar_last4}`
                        : "—"}
                    </dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-[var(--absquare-text-secondary)]">Bank Account</dt>
                    <dd className="font-mono">{emp.sensitive_data.bank_account_masked ?? "—"}</dd>
                  </div>
                </dl>
              </Card>
            )}
          </div>
        )}

        {tab === "compensation" && emp.compensation_history && (
          <Card>
            <h2 className="type-body font-semibold">Effective-Dated Compensation Timeline</h2>
            <ul className="mt-4 divide-y divide-[var(--absquare-border-default)] type-body">
              {emp.compensation_history.map((c) => (
                <li key={c.id} className="flex flex-wrap items-center justify-between gap-2 py-4">
                  <div>
                    <p className="font-medium">{c.revision_reason}</p>
                    <p className="type-caption text-[var(--absquare-text-secondary)]">
                      {c.effective_from} → {c.effective_to ?? "Present"}
                    </p>
                  </div>
                  <div className="text-right tabular-nums">
                    <p className="font-semibold">₹{c.annual_ctc} / yr</p>
                    <p className="type-caption text-[var(--absquare-text-muted)]">
                      Gross ₹{c.monthly_gross} / mo
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          </Card>
        )}

        {tab === "documents" && (
          <Card>
            <h2 className="type-body font-semibold">Document Vault (RBAC Scoped)</h2>
            {emp.documents.length === 0 ? (
              <p className="mt-4 type-body text-[var(--absquare-text-muted)]">
                No accessible documents on record.
              </p>
            ) : (
              <ul className="mt-4 divide-y divide-[var(--absquare-border-default)] type-body">
                {emp.documents.map((d) => (
                  <li key={d.id} className="flex items-center justify-between py-2">
                    <span>{d.file_name}</span>
                    <StatusBadge tone={d.scan_status === "clean" ? "success" : "warning"}>
                      {formatLabel(d.scan_status)}
                    </StatusBadge>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        )}

        {tab === "history" && (
          <Card>
            <h2 className="type-body font-semibold">Job History</h2>
            <ul className="mt-4 divide-y divide-[var(--absquare-border-default)] type-body">
              {emp.job_history.map((j) => (
                <li key={j.id} className="flex justify-between py-2">
                  <span className="capitalize font-medium">{j.change_reason.replace("_", " ")}</span>
                  <span className="tabular-nums text-[var(--absquare-text-secondary)]">
                    {j.effective_from} → {j.effective_to ?? "Present"}
                  </span>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </div>

      <Drawer
        open={editOpen}
        onClose={() => setEditOpen(false)}
        title="Edit Employee"
        width={canEditMaster ? "lg" : "md"}
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            saveEdit.mutate();
          }}
          className="space-y-4"
        >
          {canEditMaster && (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                <Input label="First Name" required value={editFirstName} onChange={(e) => setEditFirstName(e.target.value)} />
                <Input label="Last Name" required value={editLastName} onChange={(e) => setEditLastName(e.target.value)} />
              </div>
              <Input label="Work Email" type="email" required value={editEmail} onChange={(e) => setEditEmail(e.target.value)} />
              <div className="grid gap-4 sm:grid-cols-2">
                <Input label="Phone" value={editPhone} onChange={(e) => setEditPhone(e.target.value)} />
                <Input label="Date of Birth" type="date" value={editDob} onChange={(e) => setEditDob(e.target.value)} />
              </div>
              <div className="flex flex-col gap-2">
                <label htmlFor="edit-gender" className="type-body font-medium">Gender</label>
                <select
                  id="edit-gender"
                  value={editGender}
                  onChange={(e) => setEditGender(e.target.value)}
                  className="h-12 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] px-2 type-body md:h-10"
                >
                  <option value="">Not specified</option>
                  <option value="female">Female</option>
                  <option value="male">Male</option>
                  <option value="other">Other</option>
                  <option value="prefer_not_to_say">Prefer not to say</option>
                  {editGender && !["female", "male", "other", "prefer_not_to_say"].includes(editGender) && (
                    <option value={editGender}>{formatLabel(editGender)}</option>
                  )}
                </select>
              </div>
            </>
          )}
          <Input label="Employee Code" required value={editCode} onChange={(e) => setEditCode(e.target.value)} />
          {canEditMaster && (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="flex flex-col gap-2">
                  <label htmlFor="edit-branch" className="type-body font-medium">Branch</label>
                  <select
                    id="edit-branch"
                    required
                    value={editBranchId}
                    onChange={(e) => setEditBranchId(e.target.value)}
                    className="h-12 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] px-2 type-body md:h-10"
                  >
                    {(branchesQ.data ?? []).map((branch) => (
                      <option key={branch.id} value={branch.id}>{branch.name}</option>
                    ))}
                  </select>
                </div>
                <div className="flex flex-col gap-2">
                  <label htmlFor="edit-dept" className="type-body font-medium">Department</label>
                  <select
                    id="edit-dept"
                    required
                    value={editDeptId}
                    onChange={(e) => setEditDeptId(e.target.value)}
                    className="h-12 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] px-2 type-body md:h-10"
                  >
                    {(deptsQ.data ?? []).map((dept) => (
                      <option key={dept.id} value={dept.id}>{dept.name}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="flex flex-col gap-2">
                <label htmlFor="edit-designation" className="type-body font-medium">Designation</label>
                <select
                  id="edit-designation"
                  required
                  value={editDesignationId}
                  onChange={(e) => setEditDesignationId(e.target.value)}
                  className="h-12 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] px-2 type-body md:h-10"
                >
                  {(desigsQ.data ?? []).map((designation) => (
                    <option key={designation.id} value={designation.id}>{designation.name}</option>
                  ))}
                </select>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="flex flex-col gap-2">
                  <label htmlFor="edit-employment-type" className="type-body font-medium">Employment Type</label>
                  <select
                    id="edit-employment-type"
                    value={editEmploymentType}
                    onChange={(e) => setEditEmploymentType(e.target.value)}
                    className="h-12 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] px-2 type-body md:h-10"
                  >
                    <option value="full_time">Full Time</option>
                    <option value="part_time">Part Time</option>
                    <option value="contract">Contract</option>
                    <option value="intern">Intern</option>
                    <option value="consultant">Consultant</option>
                  </select>
                </div>
                <div className="flex flex-col gap-2">
                  <label htmlFor="edit-status" className="type-body font-medium">Status</label>
                  <select
                    id="edit-status"
                    value={editStatus}
                    onChange={(e) => setEditStatus(e.target.value)}
                    className="h-12 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] px-2 type-body md:h-10"
                  >
                    <option value="probation">Probation</option>
                    <option value="active">Active</option>
                    <option value="notice">Notice Period</option>
                    <option value="exited">Exited</option>
                  </select>
                </div>
              </div>
              <Input label="Category" value={editCategory} onChange={(e) => setEditCategory(e.target.value)} />
              <div className="grid gap-4 sm:grid-cols-2">
                <Input label="Date of Joining" type="date" required value={editDoj} onChange={(e) => setEditDoj(e.target.value)} />
                <Input label="Probation Ends" type="date" value={editProbationEnd} onChange={(e) => setEditProbationEnd(e.target.value)} />
              </div>
              <Input label="Contract Ends" type="date" value={editContractEnd} onChange={(e) => setEditContractEnd(e.target.value)} />
              <div className="grid gap-4 sm:grid-cols-2">
                <Input label="Job Change Effective From" type="date" value={editJobFrom} onChange={(e) => setEditJobFrom(e.target.value)} />
                <div className="flex flex-col gap-2">
                  <label htmlFor="edit-change-reason" className="type-body font-medium">Job Change Reason</label>
                  <select
                    id="edit-change-reason"
                    value={editChangeReason}
                    onChange={(e) => setEditChangeReason(e.target.value)}
                    className="h-12 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] px-2 type-body md:h-10"
                  >
                    <option value="promotion">Promotion</option>
                    <option value="transfer">Transfer</option>
                    <option value="restructure">Restructure</option>
                    <option value="pay_group_change">Pay Group Change</option>
                  </select>
                </div>
              </div>
            </>
          )}
          {canEditManager ? (
            <SearchableSelect
              label="Reporting Manager"
              value={editManagerId}
              placeholder="Search employee"
              options={(managersQ.data ?? [])
                .filter((item) => item.id !== emp.id)
                .map((item) => ({
                  id: item.id,
                  label: `${item.emp_code} — ${item.first_name} ${item.last_name}`,
                }))}
              onChange={setEditManagerId}
            />
          ) : (
            <p className="type-body text-[var(--absquare-text-secondary)]">
              Reporting manager: {emp.manager_name ?? "Not assigned"}
            </p>
          )}
          {canEditManager && (
            <>
              <div className="flex flex-col gap-2">
                <label htmlFor="edit-shift" className="type-body font-medium">
                  Default Shift
                </label>
                <select
                  id="edit-shift"
                  value={editShiftId}
                  onChange={(e) => setEditShiftId(e.target.value)}
                  className="h-10 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] px-2 type-body"
                >
                  <option value="">Keep current / policy shift</option>
                  {(shiftsQ.data ?? []).map((shift) => (
                    <option key={shift.id} value={shift.id}>
                      {shift.name}
                    </option>
                  ))}
                </select>
              </div>
              <Input
                label="Shift effective from"
                type="date"
                value={editShiftFrom}
                onChange={(e) => setEditShiftFrom(e.target.value)}
              />
            </>
          )}
          <div className="flex justify-end gap-2 pt-4">
            <Button variant="outline" onClick={() => setEditOpen(false)}>Cancel</Button>
            <Button type="submit" loading={saveEdit.isPending}>Save</Button>
          </div>
        </form>
      </Drawer>

      <Drawer open={revDrawer} onClose={() => setRevDrawer(false)} title="Record Salary Revision">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            reviseComp.mutate();
          }}
          className="space-y-4"
        >
          <Input
            label="Effective From"
            type="date"
            required
            value={revDate}
            onChange={(e) => setRevDate(e.target.value)}
          />
          <Input
            label="New Annual CTC (INR)"
            type="number"
            min="1"
            required
            value={revCtc}
            onChange={(e) => setRevCtc(e.target.value)}
          />
          <Input
            label="Revision Reason"
            required
            value={revReason}
            onChange={(e) => setRevReason(e.target.value)}
          />
          <div className="flex justify-end gap-2 pt-4">
            <Button variant="outline" onClick={() => setRevDrawer(false)}>Cancel</Button>
            <Button type="submit" loading={reviseComp.isPending}>Save Revision</Button>
          </div>
        </form>
      </Drawer>

      <Drawer
        open={accessDrawer}
        onClose={() => setAccessDrawer(false)}
        title="Manage Login & Roles"
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            provisionAccessMut.mutate();
          }}
          className="space-y-4"
        >
          <Input
            label={emp.membership_id ? "Reset Password (Optional)" : "Initial Login Password"}
            type="password"
            required={!emp.membership_id}
            minLength={8}
            placeholder={
              emp.membership_id
                ? "Leave blank to keep existing password"
                : "Minimum 8 characters"
            }
            value={accessPassword}
            onChange={(e) => setAccessPassword(e.target.value)}
          />
          <WorkspaceRoleChecklist
            roles={assignableRoles}
            selected={selectedRoles}
            locked={(emp.assigned_roles || []).includes("company_owner") ? ["company_owner"] : []}
            onChange={setSelectedRoles}
          />
          {(emp.assigned_roles || []).includes("company_owner") && (
            <p className="type-caption text-[var(--absquare-text-muted)]">
              Company Owner stays assigned and cannot be added or removed here.
            </p>
          )}
          <div className="flex justify-end gap-2 pt-4">
            <Button variant="outline" onClick={() => setAccessDrawer(false)}>Cancel</Button>
            <Button type="submit" loading={provisionAccessMut.isPending}>
              Save Access
            </Button>
          </div>
        </form>
      </Drawer>
    </AppShell>
  );
}
