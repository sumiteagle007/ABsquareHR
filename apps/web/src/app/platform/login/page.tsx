"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldWarning } from "@phosphor-icons/react";
import { BrandLogo } from "@/components/brand/logo";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  platformFetch,
  writePlatformAccessToken,
} from "@/lib/platform-auth";

interface PlatformAuthResponse {
  status: "authenticated" | "mfa_required" | "mfa_enrollment_required";
  access_token?: string | null;
  mfa_challenge_token?: string | null;
}

export default function PlatformLoginPage() {
  const router = useRouter();
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [code, setCode] = React.useState("");
  const [challenge, setChallenge] = React.useState<string | null>(null);
  const [enroll, setEnroll] = React.useState(false);
  const [secret, setSecret] = React.useState<string | null>(null);
  const [uri, setUri] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [step, setStep] = React.useState<"credentials" | "forgot_password" | "reset_password">(
    "credentials"
  );
  const [resetEmail, setResetEmail] = React.useState("");
  const [resetCode, setResetCode] = React.useState("");
  const [newPassword, setNewPassword] = React.useState("");
  const [resetNotice, setResetNotice] = React.useState<string | null>(null);

  const finish = (token: string | null | undefined) => {
    if (!token) {
      setError("Sign-in did not return a session.");
      return;
    }
    writePlatformAccessToken(token);
    router.replace("/platform");
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-[var(--absquare-bg-canvas)] px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <div className="mb-4 flex justify-center">
            <BrandLogo href="/" priority className="h-12" />
          </div>
          <h1 className="text-[24px] font-semibold tracking-tight">Platform owner login</h1>
          <p className="mt-1 text-[14px] text-[var(--absquare-text-secondary)]">
            Founder sign-in for workspace administration.
          </p>
        </div>
        <Card>
          {error && (
            <div
              role="alert"
              className="mb-4 flex items-start gap-2 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-danger-border)] bg-[var(--absquare-danger-bg)] p-3 text-[13px] text-[var(--absquare-danger-fg)]"
            >
              <ShieldWarning size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}
          {step === "forgot_password" ? (
            <form
              className="space-y-4"
              onSubmit={async (event) => {
                event.preventDefault();
                setBusy(true);
                setError(null);
                try {
                  const res = await platformFetch<{ message: string }>(
                    "/platform/auth/forgot-password",
                    {
                      method: "POST",
                      body: JSON.stringify({ email: resetEmail.trim() }),
                    }
                  );
                  setResetNotice(res.message);
                  setResetCode("");
                  setNewPassword("");
                  setStep("reset_password");
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Unable to request password reset.");
                } finally {
                  setBusy(false);
                }
              }}
            >
              <h2 className="text-[16px] font-semibold">Reset your password</h2>
              <p className="text-[13px] text-[var(--absquare-text-secondary)]">
                Enter the platform owner email to receive a 15-minute password reset code.
              </p>
              <Input
                label="Founder email"
                type="email"
                required
                value={resetEmail}
                onChange={(event) => setResetEmail(event.target.value)}
              />
              <div className="flex gap-2">
                <Button
                  type="button"
                  variant="outline"
                  className="flex-1"
                  onClick={() => {
                    setError(null);
                    setStep("credentials");
                  }}
                >
                  Back
                </Button>
                <Button type="submit" className="flex-1" loading={busy}>
                  Send reset code
                </Button>
              </div>
            </form>
          ) : step === "reset_password" ? (
            <form
              className="space-y-4"
              onSubmit={async (event) => {
                event.preventDefault();
                setBusy(true);
                setError(null);
                try {
                  await platformFetch("/platform/auth/reset-password", {
                    method: "POST",
                    body: JSON.stringify({
                      email: resetEmail.trim(),
                      reset_token: resetCode.trim(),
                      new_password: newPassword,
                    }),
                  });
                  setPassword("");
                  setResetCode("");
                  setNewPassword("");
                  setResetNotice(null);
                  setStep("credentials");
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Unable to reset password.");
                } finally {
                  setBusy(false);
                }
              }}
            >
              <h2 className="text-[16px] font-semibold">Set a new password</h2>
              {resetNotice && (
                <p className="rounded-[var(--absquare-radius-sm)] bg-[var(--absquare-bg-subtle)] p-2.5 text-[12px] text-[var(--absquare-text-secondary)]">
                  {resetNotice}
                </p>
              )}
              <Input
                label="Reset code"
                required
                value={resetCode}
                onChange={(event) => setResetCode(event.target.value)}
              />
              <Input
                label="New password"
                type="password"
                required
                minLength={10}
                helperText="At least 10 characters, with upper and lower case letters, a number, and a special character."
                value={newPassword}
                onChange={(event) => setNewPassword(event.target.value)}
              />
              <div className="flex gap-2">
                <Button
                  type="button"
                  variant="outline"
                  className="flex-1"
                  onClick={() => {
                    setError(null);
                    setStep("credentials");
                  }}
                >
                  Cancel
                </Button>
                <Button type="submit" className="flex-1" loading={busy}>
                  Update password
                </Button>
              </div>
            </form>
          ) : !challenge ? (
            <form
              className="space-y-4"
              onSubmit={async (event) => {
                event.preventDefault();
                setBusy(true);
                setError(null);
                try {
                  const res = await platformFetch<PlatformAuthResponse>("/platform/auth/login", {
                    method: "POST",
                    body: JSON.stringify({ email, password }),
                  });
                  if (res.status === "authenticated") {
                    finish(res.access_token);
                    return;
                  }
                  setChallenge(res.mfa_challenge_token ?? null);
                  if (res.status === "mfa_enrollment_required" && res.mfa_challenge_token) {
                    setEnroll(true);
                    const setup = await platformFetch<{ secret: string; otpauth_uri: string }>(
                      "/platform/auth/mfa/setup",
                      {
                        method: "POST",
                        body: JSON.stringify({ mfa_challenge_token: res.mfa_challenge_token }),
                      }
                    );
                    setSecret(setup.secret);
                    setUri(setup.otpauth_uri);
                  }
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Could not sign in.");
                } finally {
                  setBusy(false);
                }
              }}
            >
              <Input
                label="Founder email"
                type="email"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
              <Input
                label="Password"
                type="password"
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => {
                    setError(null);
                    setResetEmail(email);
                    setStep("forgot_password");
                  }}
                  className="text-[12px] font-medium text-[var(--absquare-brand)] hover:underline"
                >
                  Forgot password?
                </button>
              </div>
              <Button type="submit" className="w-full" loading={busy}>
                Continue
              </Button>
            </form>
          ) : (
            <form
              className="space-y-4"
              onSubmit={async (event) => {
                event.preventDefault();
                setBusy(true);
                setError(null);
                try {
                  const path = enroll ? "/platform/auth/mfa/confirm" : "/platform/auth/mfa/verify";
                  const res = await platformFetch<PlatformAuthResponse>(path, {
                    method: "POST",
                    body: JSON.stringify({ mfa_challenge_token: challenge, code }),
                  });
                  finish(res.access_token);
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Could not verify MFA.");
                } finally {
                  setBusy(false);
                }
              }}
            >
              {enroll && secret && (
                <div className="space-y-2 text-[13px] text-[var(--absquare-text-secondary)]">
                  <p>Add this secret to your authenticator app, then enter the 6-digit code.</p>
                  <p className="break-all font-mono text-[12px] text-[var(--absquare-text-primary)]">{secret}</p>
                  {uri && <p className="break-all font-mono text-[11px]">{uri}</p>}
                </div>
              )}
              <Input
                label="Authenticator code"
                required
                value={code}
                onChange={(event) => setCode(event.target.value)}
              />
              <Button type="submit" className="w-full" loading={busy}>
                Verify
              </Button>
            </form>
          )}
        </Card>
        <p className="text-center text-[13px] text-[var(--absquare-text-secondary)]">
          <Link href="/" className="font-medium text-[var(--absquare-brand)] hover:underline">
            Back to sign-in options
          </Link>
        </p>
      </div>
    </main>
  );
}
