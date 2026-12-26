"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { apiFetch, ApiError } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { useToast } from "@/components/ui/toast";

export default function ChangePasswordPage() {
  const router = useRouter();
  const { token, logout } = useAuth();
  const { pushToast } = useToast();
  const [currentPassword, setCurrentPassword] = React.useState("");
  const [newPassword, setNewPassword] = React.useState("");
  const [confirmPassword, setConfirmPassword] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  return (
    <AppShell>
      <div className="mx-auto w-full max-w-lg space-y-4">
        <PageHeader
          title="Change password"
          description="Enter your current password, then set a new one. You will sign in again after the change."
        />
        <Card>
          {error && (
            <div
              role="alert"
              className="mb-4 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-danger-border)] bg-[var(--absquare-danger-bg)] p-3 text-[13px] text-[var(--absquare-danger-fg)]"
            >
              {error}
            </div>
          )}
          <form
            className="space-y-4"
            onSubmit={async (event) => {
              event.preventDefault();
              setError(null);
              if (newPassword !== confirmPassword) {
                setError("New password and confirmation do not match.");
                return;
              }
              setBusy(true);
              try {
                await apiFetch("/auth/change-password", {
                  method: "POST",
                  token,
                  body: JSON.stringify({
                    current_password: currentPassword,
                    new_password: newPassword,
                  }),
                });
                pushToast({
                  tone: "success",
                  title: "Password updated",
                  description: "Sign in again with your new password.",
                });
                await logout();
                router.replace("/login");
              } catch (err) {
                setError(err instanceof ApiError ? err.message : "Could not change the password.");
              } finally {
                setBusy(false);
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
            <Button type="submit" className="w-full" loading={busy}>
              Update password
            </Button>
          </form>
        </Card>
      </div>
    </AppShell>
  );
}
