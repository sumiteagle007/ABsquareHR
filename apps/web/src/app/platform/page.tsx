"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { BrandLogo } from "@/components/brand/logo";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/lib/auth-context";
import {
  platformFetch,
  readPlatformAccessToken,
  refreshPlatformAccessToken,
  writePlatformAccessToken,
} from "@/lib/platform-auth";

interface ConsoleMe {
  email: string;
  full_name: string;
}

interface WorkspaceRow {
  tenant_id: string;
  slug: string;
  name: string;
  status: string;
  plan_code: string | null;
  member_count: number;
}

export default function PlatformConsolePage() {
  const router = useRouter();
  const { setToken } = useAuth();
  const [ready, setReady] = React.useState(false);
  const [me, setMe] = React.useState<ConsoleMe | null>(null);
  const [workspaces, setWorkspaces] = React.useState<WorkspaceRow[]>([]);
  const [error, setError] = React.useState<string | null>(null);
  const [busyId, setBusyId] = React.useState<string | null>(null);
  const [creating, setCreating] = React.useState(false);
  const [changingPassword, setChangingPassword] = React.useState(false);
  const [currentPassword, setCurrentPassword] = React.useState("");
  const [newPassword, setNewPassword] = React.useState("");
  const [confirmPassword, setConfirmPassword] = React.useState("");
  const [passwordBusy, setPasswordBusy] = React.useState(false);
  const [form, setForm] = React.useState({
    company_name: "",
    company_slug: "",
    owner_name: "",
    owner_email: "",
    password: "",
    plan_code: "growth",
  });

  const load = React.useCallback(async () => {
    const [profile, rows] = await Promise.all([
      platformFetch<ConsoleMe>("/platform/console/me"),
      platformFetch<WorkspaceRow[]>("/platform/console/workspaces"),
    ]);
    setMe(profile);
    setWorkspaces(rows);
  }, []);

  React.useEffect(() => {
    void (async () => {
      const token = readPlatformAccessToken() ?? (await refreshPlatformAccessToken());
      if (!token) {
        router.replace("/platform/login");
        return;
      }
      try {
        await load();
        setReady(true);
      } catch {
        router.replace("/platform/login");
      }
    })();
  }, [load, router]);

  const run = async (tenantId: string, work: () => Promise<void>) => {
    setBusyId(tenantId);
    setError(null);
    try {
      await work();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "The workspace action failed.");
    } finally {
      setBusyId(null);
    }
  };

  if (!ready) {
    return (
      <main className="flex min-h-screen items-center justify-center text-[14px] text-[var(--absquare-text-secondary)]">
        Loading platform console…
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[var(--absquare-bg-canvas)] px-4 py-8">
      <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <BrandLogo href="/platform" className="h-10" />
            <div>
              <h1 className="text-[22px] font-semibold">Platform console</h1>
              <p className="text-[13px] text-[var(--absquare-text-secondary)]">
                {me?.full_name} · {me?.email}
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="outline" onClick={() => setChangingPassword((value) => !value)}>
              {changingPassword ? "Close password form" : "Change password"}
            </Button>
            <Button
              variant="outline"
              onClick={async () => {
                await platformFetch("/platform/auth/logout", { method: "POST" });
                writePlatformAccessToken(null);
                try {
                  await fetch(`${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8001/api/v1"}/auth/logout`, {
                    method: "POST",
                    credentials: "include",
                  });
                } catch {
                  // Console sign-out still continues if the workspace session is already gone.
                }
                setToken(null);
                router.replace("/platform/login");
              }}
            >
              Sign out
            </Button>
          </div>
        </header>

        {changingPassword && (
          <Card>
            <h2 className="mb-1 text-[16px] font-semibold">Change password</h2>
            <p className="mb-4 text-[13px] text-[var(--absquare-text-secondary)]">
              Enter your current password, then set a new one. You will sign in again after the change.
            </p>
            <form
              className="grid max-w-lg gap-4"
              onSubmit={async (event) => {
                event.preventDefault();
                setError(null);
                if (newPassword !== confirmPassword) {
                  setError("New password and confirmation do not match.");
                  return;
                }
                setPasswordBusy(true);
                try {
                  await platformFetch("/platform/auth/change-password", {
                    method: "POST",
                    body: JSON.stringify({
                      current_password: currentPassword,
                      new_password: newPassword,
                    }),
                  });
                  writePlatformAccessToken(null);
                  setToken(null);
                  router.replace("/platform/login");
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Could not change the password.");
                } finally {
                  setPasswordBusy(false);
                }
              }}
            >
              <Input
                label="Current password"
                type="password"
                required
                autoComplete="current-password"
                value={currentPassword}
                onChange={(event) => setCurrentPassword(event.target.value)}
              />
              <Input
                label="New password"
                type="password"
                required
                minLength={10}
                autoComplete="new-password"
                helperText="At least 10 characters, with upper and lower case letters, a number, and a special character."
                value={newPassword}
                onChange={(event) => setNewPassword(event.target.value)}
              />
              <Input
                label="Confirm new password"
                type="password"
                required
                minLength={10}
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)}
              />
              <Button type="submit" loading={passwordBusy}>
                Update password
              </Button>
            </form>
          </Card>
        )}

        {error && (
          <div role="alert" className="rounded-lg border border-[var(--absquare-danger-border)] bg-[var(--absquare-danger-bg)] p-3 text-[13px] text-[var(--absquare-danger-fg)]">
            {error}
          </div>
        )}

        <Card>
          <div className="mb-4 flex items-center justify-between gap-3">
            <h2 className="text-[16px] font-semibold">Create workspace</h2>
            <Button variant="outline" onClick={() => setCreating((value) => !value)}>
              {creating ? "Close" : "New workspace"}
            </Button>
          </div>
          {creating && (
            <form
              className="grid gap-4 md:grid-cols-2"
              onSubmit={async (event) => {
                event.preventDefault();
                setError(null);
                try {
                  await platformFetch("/platform/console/workspaces", {
                    method: "POST",
                    body: JSON.stringify(form),
                  });
                  setCreating(false);
                  setForm({
                    company_name: "",
                    company_slug: "",
                    owner_name: "",
                    owner_email: "",
                    password: "",
                    plan_code: "growth",
                  });
                  await load();
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Could not create the workspace.");
                }
              }}
            >
              <Input label="Company name" required value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} />
              <Input label="Workspace ID/name" required value={form.company_slug} onChange={(e) => setForm({ ...form, company_slug: e.target.value })} />
              <Input label="Owner name" required value={form.owner_name} onChange={(e) => setForm({ ...form, owner_name: e.target.value })} />
              <Input label="Owner email" type="email" required value={form.owner_email} onChange={(e) => setForm({ ...form, owner_email: e.target.value })} />
              <Input label="Owner password" type="password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
              <div className="flex flex-col gap-1.5">
                <label htmlFor="plan_code" className="text-[13px] font-medium">Plan</label>
                <select
                  id="plan_code"
                  className="h-10 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] px-3 text-[14px]"
                  value={form.plan_code}
                  onChange={(e) => setForm({ ...form, plan_code: e.target.value })}
                >
                  <option value="starter">Starter</option>
                  <option value="growth">Growth</option>
                  <option value="scale">Scale</option>
                </select>
              </div>
              <div className="md:col-span-2">
                <Button type="submit">Provision workspace</Button>
              </div>
            </form>
          )}
        </Card>

        <Card>
          <h2 className="mb-4 text-[16px] font-semibold">Workspaces</h2>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-[13px]">
              <thead>
                <tr className="border-b border-[var(--absquare-border-default)] text-[var(--absquare-text-secondary)]">
                  <th className="py-2 pr-3 font-medium">Workspace</th>
                  <th className="py-2 pr-3 font-medium">Status</th>
                  <th className="py-2 pr-3 font-medium">Plan</th>
                  <th className="py-2 pr-3 font-medium">Members</th>
                  <th className="py-2 font-medium">Actions</th>
                </tr>
              </thead>
              <tbody>
                {workspaces.map((workspace) => (
                  <tr key={workspace.tenant_id} className="border-b border-[var(--absquare-border-default)]">
                    <td className="py-3 pr-3">
                      <div className="font-medium">{workspace.name}</div>
                      <div className="text-[12px] text-[var(--absquare-text-muted)]">{workspace.slug}</div>
                    </td>
                    <td className="py-3 pr-3 capitalize">{workspace.status}</td>
                    <td className="py-3 pr-3">{workspace.plan_code ?? "—"}</td>
                    <td className="py-3 pr-3">{workspace.member_count}</td>
                    <td className="py-3">
                      <div className="flex flex-wrap gap-2">
                        <Button
                          size="sm"
                          loading={busyId === workspace.tenant_id}
                          onClick={() =>
                            void run(workspace.tenant_id, async () => {
                              const entered = await platformFetch<{ access_token: string }>(
                                `/platform/console/workspaces/${workspace.tenant_id}/enter`,
                                { method: "POST" }
                              );
                              setToken(entered.access_token);
                              router.push("/dashboard");
                            })
                          }
                        >
                          Manage
                        </Button>
                        {workspace.status === "disabled" ? (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              void run(workspace.tenant_id, async () => {
                                await platformFetch(`/platform/console/workspaces/${workspace.tenant_id}/enable`, {
                                  method: "POST",
                                });
                              })
                            }
                          >
                            Enable
                          </Button>
                        ) : (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              void run(workspace.tenant_id, async () => {
                                await platformFetch(`/platform/console/workspaces/${workspace.tenant_id}/disable`, {
                                  method: "POST",
                                });
                              })
                            }
                          >
                            Disable
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant="destructive"
                          onClick={() => {
                            if (!window.confirm(`Delete workspace ${workspace.name}? Users will lose access.`)) {
                              return;
                            }
                            void run(workspace.tenant_id, async () => {
                              await platformFetch(`/platform/console/workspaces/${workspace.tenant_id}`, {
                                method: "DELETE",
                              });
                            });
                          }}
                        >
                          Delete
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {workspaces.length === 0 && (
              <p className="py-6 text-center text-[13px] text-[var(--absquare-text-secondary)]">
                No workspaces yet. Create the first one above.
              </p>
            )}
          </div>
        </Card>
      </div>
    </main>
  );
}
