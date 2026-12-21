"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ShieldAlert } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api-client";
import { useAuth, type WorkspaceSummary } from "@/lib/auth-context";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";

const loginSchema = z.object({
  email: z.string().email("Enter a valid work email address."),
  password: z.string().min(8, "Password must be at least 8 characters."),
  tenant_slug: z.string().optional(),
});

type LoginForm = z.infer<typeof loginSchema>;

interface LoginResponse {
  status: "authenticated" | "mfa_required" | "mfa_enrollment_required" | "select_workspace";
  access_token?: string;
  mfa_challenge_token?: string;
  workspaces: WorkspaceSummary[];
}

export default function LoginPage() {
  const router = useRouter();
  const { setToken } = useAuth();
  const { pushToast } = useToast();

  const [step, setStep] = React.useState<"credentials" | "workspace" | "mfa" | "enroll_mfa">(
    "credentials"
  );
  const [challengeToken, setChallengeToken] = React.useState<string | null>(null);
  const [workspaces, setWorkspaces] = React.useState<WorkspaceSummary[]>([]);
  const [mfaCode, setMfaCode] = React.useState("");
  const [mfaSecret, setMfaSecret] = React.useState<string | null>(null);
  const [mfaUri, setMfaUri] = React.useState<string | null>(null);
  const [mfaBusy, setMfaBusy] = React.useState(false);
  const [serverError, setServerError] = React.useState<string | null>(null);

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

    if (res.status === "select_workspace") {
      setStep("workspace");
      return;
    }
    if (res.status === "mfa_required") {
      setStep("mfa");
      return;
    }
    if (res.status === "mfa_enrollment_required" && res.mfa_challenge_token) {
      const setup = await apiFetch<{ secret: string; otpauth_uri: string }>(
        `/auth/mfa/setup?mfa_challenge_token=${encodeURIComponent(res.mfa_challenge_token)}`,
        { method: "POST" }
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
          tenant_slug: values.tenant_slug?.trim() || undefined,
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

  const onVerifyMfa = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!challengeToken) return;
    setServerError(null);
    setMfaBusy(true);
    try {
      if (step === "enroll_mfa") {
        await apiFetch(
          `/auth/mfa/confirm?mfa_challenge_token=${encodeURIComponent(challengeToken)}`,
          {
            method: "POST",
            body: JSON.stringify({ code: mfaCode }),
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

  return (
    <main className="flex min-h-screen items-center justify-center bg-[var(--karya-bg-canvas)] px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-[var(--karya-radius-md)] bg-[var(--karya-brand)] text-base font-semibold text-white">
            K
          </div>
          <h1 className="mt-4 text-[24px] font-semibold tracking-tight text-[var(--karya-text-primary)]">
            Sign in to KaryaHR
          </h1>
          <p className="mt-1 text-[14px] text-[var(--karya-text-secondary)]">
            Compliance-ready HR &amp; Payroll for growing SMEs
          </p>
        </div>

        <Card>
          {serverError && (
            <div
              role="alert"
              className="mb-4 flex items-start gap-2 rounded-[var(--karya-radius-sm)] border border-[var(--karya-danger-border)] bg-[var(--karya-danger-bg)] p-3 text-[13px] text-[var(--karya-danger-fg)]"
            >
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{serverError}</span>
            </div>
          )}

          {step === "credentials" && (
            <form onSubmit={handleSubmit(onSubmitCredentials)} className="space-y-4" noValidate>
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
              <Input
                label="Workspace Slug (Optional)"
                placeholder="acme-india"
                helperText="Leave blank to choose from your linked workspaces."
                {...register("tenant_slug")}
              />
              <Button type="submit" size="lg" className="w-full" loading={isSubmitting}>
                Continue
              </Button>
            </form>
          )}

          {step === "workspace" && (
            <div className="space-y-3">
              <h2 className="text-[16px] font-semibold">Select a workspace</h2>
              {workspaces.map((ws) => (
                <button
                  key={ws.tenant_id}
                  type="button"
                  onClick={() => void onSelectWorkspace(ws.tenant_slug)}
                  className="flex w-full items-center justify-between rounded-[var(--karya-radius-sm)] border border-[var(--karya-border-default)] p-3 text-left hover:bg-[var(--karya-bg-subtle)]"
                >
                  <div>
                    <p className="text-[14px] font-medium">{ws.tenant_name}</p>
                    <p className="font-mono text-[12px] text-[var(--karya-text-muted)]">
                      {ws.tenant_slug}
                    </p>
                  </div>
                  <span className="text-[12px] font-medium text-[var(--karya-brand)]">Open</span>
                </button>
              ))}
            </div>
          )}

          {(step === "mfa" || step === "enroll_mfa") && (
            <form onSubmit={onVerifyMfa} className="space-y-4">
              {step === "enroll_mfa" && mfaSecret && (
                <div className="rounded-[var(--karya-radius-sm)] border border-[var(--karya-info-border)] bg-[var(--karya-info-bg)] p-3 text-[13px] text-[var(--karya-info-fg)]">
                  <p className="font-medium">Mandatory Role MFA Enrollment</p>
                  <p className="mt-1">
                    Add this secret key to your authenticator app (Google Authenticator / 1Password):
                  </p>
                  <p className="mt-2 break-all rounded bg-white/80 p-2 font-mono text-[12px] text-[var(--karya-text-primary)]">
                    {mfaSecret}
                  </p>
                  {mfaUri && (
                    <p className="mt-1 break-all text-[11px] opacity-80">URI: {mfaUri}</p>
                  )}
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
            </form>
          )}
        </Card>

        <p className="text-center text-[13px] text-[var(--karya-text-secondary)]">
          New company?{" "}
          <Link href="/signup" className="font-medium text-[var(--karya-brand)] hover:underline">
            Create your SME workspace
          </Link>
        </p>
      </div>
    </main>
  );
}
