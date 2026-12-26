"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ShieldWarning } from "@phosphor-icons/react";
import { apiFetch, ApiError } from "@/lib/api-client";
import { useAuth, type WorkspaceSummary } from "@/lib/auth-context";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { BrandLogo } from "@/components/brand/logo";

const loginSchema = z.object({
  email: z.string().email("Enter a valid work email address."),
  password: z.string().min(8, "Password must be at least 8 characters."),
  tenant_slug: z.string().trim().min(1, "Enter the workspace ID or name."),
});

type LoginForm = z.infer<typeof loginSchema>;

interface AccountChoice {
  role_code: string;
  label: string;
}

interface LoginResponse {
  status:
    | "authenticated"
    | "mfa_required"
    | "mfa_enrollment_required"
    | "select_workspace"
    | "select_role";
  access_token?: string;
  mfa_challenge_token?: string;
  workspaces: WorkspaceSummary[];
  accounts?: AccountChoice[];
}

export default function LoginPage() {
  const router = useRouter();
  const { token, isLoading, setToken } = useAuth();
  const { pushToast } = useToast();

  React.useEffect(() => {
    if (!isLoading && token) {
      router.replace("/dashboard");
    }
  }, [isLoading, token, router]);

  const [step, setStep] = React.useState<
    | "credentials"
    | "workspace"
    | "account"
    | "mfa"
    | "enroll_mfa"
    | "forgot_password"
    | "reset_password"
  >("credentials");
  const [challengeToken, setChallengeToken] = React.useState<string | null>(null);
  const [workspaces, setWorkspaces] = React.useState<WorkspaceSummary[]>([]);
  const [accounts, setAccounts] = React.useState<AccountChoice[]>([]);
  const [selectedSlug, setSelectedSlug] = React.useState<string | null>(null);
  const [mfaCode, setMfaCode] = React.useState("");
  const [mfaSecret, setMfaSecret] = React.useState<string | null>(null);
  const [mfaUri, setMfaUri] = React.useState<string | null>(null);
  const [mfaBusy, setMfaBusy] = React.useState(false);
  const [serverError, setServerError] = React.useState<string | null>(null);

  const [resetEmail, setResetEmail] = React.useState("");
  const [resetCode, setResetCode] = React.useState("");
  const [newPassword, setNewPassword] = React.useState("");
  const [resetNotice, setResetNotice] = React.useState<string | null>(null);
  const [resetBusy, setResetBusy] = React.useState(false);

  const {
    register,
    handleSubmit,
    getValues,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
  });

  const handleAuthResult = async (res: LoginResponse) => {
    if (res.status === "authenticated" && res.access_token) {
      setToken(res.access_token);
      router.replace("/dashboard");
      return;
    }
    setChallengeToken(res.mfa_challenge_token ?? null);
    setWorkspaces(res.workspaces);
    setAccounts(res.accounts ?? []);
    if (res.workspaces[0]?.tenant_slug) {
      setSelectedSlug(res.workspaces[0].tenant_slug);
    }

    if (res.status === "select_workspace") {
      setStep("workspace");
      return;
    }
    if (res.status === "select_role") {
      setStep("account");
      return;
    }
    if (res.status === "mfa_required") {
      setStep("mfa");
      return;
    }
    if (res.status === "mfa_enrollment_required" && res.mfa_challenge_token) {
      const setup = await apiFetch<{ secret: string; otpauth_uri: string }>(
        "/auth/mfa/setup",
        {
          method: "POST",
          body: JSON.stringify({ mfa_challenge_token: res.mfa_challenge_token }),
        }
      );
      setMfaSecret(setup.secret);
      setMfaUri(setup.otpauth_uri);
      setStep("enroll_mfa");
    }
  };

  const onSubmitCredentials = async (values: LoginForm) => {
    setServerError(null);
    try {
      const res = await apiFetch<LoginResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email: values.email,
          password: values.password,
          tenant_slug: values.tenant_slug.trim(),
        }),
      });
      await handleAuthResult(res);
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Unable to sign in right now.";
      setServerError(msg);
    }
  };

  const onSelectWorkspace = async (slug: string) => {
    setServerError(null);
    setSelectedSlug(slug);
    const values = getValues();
    try {
      const res = await apiFetch<LoginResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email: values.email,
          password: values.password,
          tenant_slug: slug,
        }),
      });
      await handleAuthResult(res);
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Unable to open workspace.");
    }
  };

  const onSelectAccount = async (roleCode: string) => {
    setServerError(null);
    const values = getValues();
    try {
      const res = await apiFetch<LoginResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email: values.email,
          password: values.password,
          tenant_slug: selectedSlug || values.tenant_slug.trim(),
          role_code: roleCode,
        }),
      });
      await handleAuthResult(res);
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Unable to open that account.");
    }
  };

  const restartSignIn = () => {
    setStep("credentials");
    setChallengeToken(null);
    setAccounts([]);
    setSelectedSlug(null);
    setMfaCode("");
    setMfaSecret(null);
    setMfaUri(null);
    setServerError(null);
  };

  const onVerifyMfa = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!challengeToken) return;
    setServerError(null);
    setMfaBusy(true);
    try {
      if (step === "enroll_mfa") {
        await apiFetch(
          "/auth/mfa/confirm",
          {
            method: "POST",
            body: JSON.stringify({ code: mfaCode, mfa_challenge_token: challengeToken }),
          }
        );
        pushToast({ tone: "success", title: "Authenticator MFA enabled" });
      }
      const res = await apiFetch<LoginResponse>("/auth/mfa/verify", {
        method: "POST",
        body: JSON.stringify({
          mfa_challenge_token: challengeToken,
          code: mfaCode,
        }),
      });
      await handleAuthResult(res);
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Invalid authentication code.");
    } finally {
      setMfaBusy(false);
    }
  };

  const onRequestPasswordReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setServerError(null);
    setResetBusy(true);
    try {
      const res = await apiFetch<{
        status: string;
        message: string;
      }>("/auth/forgot-password", {
        method: "POST",
        body: JSON.stringify({ email: resetEmail.trim() }),
      });
      setResetNotice(res.message);
      setResetCode("");
      setStep("reset_password");
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Unable to request password reset.");
    } finally {
      setResetBusy(false);
    }
  };

  const onConfirmPasswordReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setServerError(null);
    setResetBusy(true);
    try {
      await apiFetch("/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({
          email: resetEmail.trim(),
          reset_token: resetCode.trim(),
          new_password: newPassword,
        }),
      });
      pushToast({
        tone: "success",
        title: "Password reset complete",
        description: "Sign in using your updated password.",
      });
      setResetCode("");
      setNewPassword("");
      setResetNotice(null);
      setStep("credentials");
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Unable to reset password.");
    } finally {
      setResetBusy(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-[var(--absquare-bg-canvas)] px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <div className="flex justify-center">
            <BrandLogo href="/" priority className="h-12" />
          </div>
          <h1 className="mt-4 text-[24px] font-semibold tracking-tight text-[var(--absquare-text-primary)]">
            Employee login
          </h1>
          <p className="mt-1 text-[14px] text-[var(--absquare-text-secondary)]">
            Enter your work email, password, and workspace ID or name.
          </p>
        </div>

        <Card>
          {serverError && (
            <div
              role="alert"
              className="mb-4 flex items-start gap-2 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-danger-border)] bg-[var(--absquare-danger-bg)] p-3 text-[13px] text-[var(--absquare-danger-fg)]"
            >
              <ShieldWarning size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
              <span>{serverError}</span>
            </div>
          )}

          {step === "credentials" && (
            <form method="post" onSubmit={handleSubmit(onSubmitCredentials)} className="space-y-4" noValidate>
              <Input
                label="Work Email"
                type="email"
                required
                autoComplete="email"
                placeholder="founder@acmeservices.in"
                error={errors.email?.message}
                {...register("email")}
              />
              <Input
                label="Password"
                type="password"
                required
                autoComplete="current-password"
                error={errors.password?.message}
                {...register("password")}
              />
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => {
                    setServerError(null);
                    setResetEmail(getValues("email") ?? "");
                    setStep("forgot_password");
                  }}
                  className="text-[12px] font-medium text-[var(--absquare-brand)] hover:underline"
                >
                  Forgot password?
                </button>
              </div>
              <Input
                label="Workspace ID/name"
                required
                placeholder="Workspace ID or name"
                helperText="The workspace slug is the workspace ID. You can also enter the workspace name."
                error={errors.tenant_slug?.message}
                {...register("tenant_slug")}
              />
              <Button type="submit" size="lg" className="w-full" loading={isSubmitting}>
                Continue
              </Button>
              <Button
                type="button"
                variant="outline"
                className="w-full"
                onClick={async () => {
                  setServerError(null);
                  const values = getValues();
                  const slug = values.tenant_slug?.trim();
                  if (!values.email || !slug) {
                    setServerError("Enter your work email and workspace ID or name to use SSO.");
                    return;
                  }
                  try {
                    const discovered = await apiFetch<{ authorization_url: string }>(
                      "/integrations/public/sso/discover",
                      {
                        method: "POST",
                        body: JSON.stringify({
                          tenant_slug: slug,
                          email: values.email,
                          redirect_uri: `${window.location.origin}/auth/sso/callback`,
                        }),
                      }
                    );
                    window.location.assign(discovered.authorization_url);
                  } catch (err) {
                    setServerError(
                      err instanceof ApiError ? err.message : "Unable to start SSO right now."
                    );
                  }
                }}
              >
                Continue with SSO
              </Button>
            </form>
          )}

          {step === "account" && (
            <div className="space-y-3">
              <h2 className="text-[16px] font-semibold">Choose an account</h2>
              <p className="text-[13px] text-[var(--absquare-text-secondary)]">
                This email is linked to more than one account. Select the one you want to use.
              </p>
              {accounts.map((account) => (
                <button
                  key={account.role_code}
                  type="button"
                  onClick={() => void onSelectAccount(account.role_code)}
                  className="flex w-full items-center justify-between rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] p-3 text-left hover:bg-[var(--absquare-bg-subtle)]"
                >
                  <div>
                    <p className="text-[14px] font-medium">{account.label}</p>
                    <p className="text-[12px] text-[var(--absquare-text-muted)]">
                      {workspaces[0]?.tenant_name ?? "Workspace"}
                    </p>
                  </div>
                  <span className="text-[12px] font-medium text-[var(--absquare-brand)]">Open</span>
                </button>
              ))}
            </div>
          )}

          {step === "workspace" && (
            <div className="space-y-3">
              <h2 className="text-[16px] font-semibold">Select a workspace</h2>
              {workspaces.map((ws) => (
                <button
                  key={ws.tenant_id}
                  type="button"
                  onClick={() => void onSelectWorkspace(ws.tenant_slug)}
                  className="flex w-full items-center justify-between rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] p-3 text-left hover:bg-[var(--absquare-bg-subtle)]"
                >
                  <div>
                    <p className="text-[14px] font-medium">{ws.tenant_name}</p>
                    <p className="font-mono text-[12px] text-[var(--absquare-text-muted)]">
                      {ws.tenant_slug}
                    </p>
                  </div>
                  <span className="text-[12px] font-medium text-[var(--absquare-brand)]">Open</span>
                </button>
              ))}
            </div>
          )}

          {(step === "mfa" || step === "enroll_mfa") && (
            <form method="post" onSubmit={onVerifyMfa} className="space-y-4">
              {step === "enroll_mfa" && mfaSecret && (
                <div className="rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-info-border)] bg-[var(--absquare-info-bg)] p-3 text-[13px] text-[var(--absquare-info-fg)]">
                  <p className="font-medium">Mandatory Role MFA Enrollment</p>
                  <p className="mt-1">
                    Add this secret key to your authenticator app (Google Authenticator / 1Password):
                  </p>
                  <p className="mt-2 break-all rounded bg-white/80 p-2 font-mono text-[12px] text-[var(--absquare-text-primary)]">
                    {mfaSecret}
                  </p>
                  {mfaUri && (
                    <p className="mt-1 break-all text-[11px] opacity-80">URI: {mfaUri}</p>
                  )}
                  <p className="mt-2">
                    Keep this screen open until the code is accepted. Signing in again creates a new
                    key, and the previous key will stop working.
                  </p>
                </div>
              )}

              <Input
                label="6-Digit Authenticator Code"
                inputMode="numeric"
                maxLength={6}
                required
                placeholder="123456"
                value={mfaCode}
                onChange={(e) => setMfaCode(e.target.value)}
              />
              <Button type="submit" size="lg" className="w-full" loading={mfaBusy}>
                Verify &amp; Sign In
              </Button>
              {step === "enroll_mfa" && (
                <button
                  type="button"
                  onClick={restartSignIn}
                  className="w-full text-center text-[12px] font-medium text-[var(--absquare-brand)] hover:underline"
                >
                  Sign in again to start over
                </button>
              )}
            </form>
          )}

          {step === "forgot_password" && (
            <form method="post" onSubmit={onRequestPasswordReset} className="space-y-4">
              <h2 className="text-[16px] font-semibold">Reset your password</h2>
              <p className="text-[13px] text-[var(--absquare-text-secondary)]">
                Enter your work email address to receive a 15-minute password reset code.
              </p>
              <Input
                label="Work Email"
                type="email"
                required
                placeholder="founder@acmeservices.in"
                value={resetEmail}
                onChange={(e) => setResetEmail(e.target.value)}
              />
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  className="flex-1"
                  onClick={() => {
                    setServerError(null);
                    setStep("credentials");
                  }}
                >
                  Back
                </Button>
                <Button type="submit" className="flex-1" loading={resetBusy}>
                  Send Reset Code
                </Button>
              </div>
            </form>
          )}

          {step === "reset_password" && (
            <form method="post" onSubmit={onConfirmPasswordReset} className="space-y-4">
              <h2 className="text-[16px] font-semibold">Set a new password</h2>
              {resetNotice && (
                <p className="rounded-[var(--absquare-radius-sm)] bg-[var(--absquare-bg-subtle)] p-2.5 text-[12px] text-[var(--absquare-text-secondary)]">
                  {resetNotice}
                </p>
              )}
              <Input
                label="Reset Code"
                required
                placeholder="Paste reset code"
                value={resetCode}
                onChange={(e) => setResetCode(e.target.value)}
              />
              <Input
                label="New Password"
                type="password"
                required
                minLength={10}
                helperText="Minimum 10 characters. All active sessions will be re-authenticated."
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
              />
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  className="flex-1"
                  onClick={() => {
                    setServerError(null);
                    setStep("credentials");
                  }}
                >
                  Cancel
                </Button>
                <Button type="submit" className="flex-1" loading={resetBusy}>
                  Update Password
                </Button>
              </div>
            </form>
          )}
        </Card>

        <p className="text-center text-[13px] text-[var(--absquare-text-secondary)]">
          Need to verify a new workspace email?{" "}
          <Link href="/signup" className="font-medium text-[var(--absquare-brand)] hover:underline">
            Enter the verification code
          </Link>
        </p>
        <p className="text-center text-[13px] text-[var(--absquare-text-secondary)]">
          <Link href="/" className="font-medium text-[var(--absquare-brand)] hover:underline">
            Back to sign-in options
          </Link>
        </p>
      </div>
    </main>
  );
}
