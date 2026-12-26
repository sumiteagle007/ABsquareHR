"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldWarning } from "@phosphor-icons/react";
import { apiFetch, ApiError } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { BrandLogo } from "@/components/brand/logo";

export default function SignupPage() {
  const router = useRouter();
  const { setToken } = useAuth();
  const { pushToast } = useToast();
  const [email, setEmail] = React.useState("");
  const [verifyCode, setVerifyCode] = React.useState("");
  const [serverError, setServerError] = React.useState<string | null>(null);
  const [verifyBusy, setVerifyBusy] = React.useState(false);

  return (
    <main className="flex min-h-screen items-center justify-center bg-[var(--absquare-bg-canvas)] px-4 py-12">
      <div className="w-full max-w-lg space-y-6">
        <div className="text-center">
          <div className="mb-4 flex justify-center">
            <BrandLogo href="/" priority className="h-12" />
          </div>
          <h1 className="text-[24px] font-semibold tracking-tight text-[var(--absquare-text-primary)]">
            Verify your workspace email
          </h1>
          <p className="mt-1 text-[14px] text-[var(--absquare-text-secondary)]">
            Workspace creation is limited to the ABsquareHR platform founder. Enter the code sent to
            the owner email after a workspace is provisioned.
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

          <form
            className="space-y-4"
            onSubmit={async (event) => {
              event.preventDefault();
              setServerError(null);
              setVerifyBusy(true);
              try {
                const res = await apiFetch<{ access_token?: string; tenant_slug: string }>(
                  "/platform/signup/verify",
                  {
                    method: "POST",
                    body: JSON.stringify({ email: email.trim().toLowerCase(), code: verifyCode.trim() }),
                  }
                );
                if (!res.access_token) {
                  throw new Error("Verification did not return a session.");
                }
                setToken(res.access_token);
                pushToast({
                  tone: "success",
                  title: "Workspace verified",
                  description: `You can now open ${res.tenant_slug}.`,
                });
                router.replace("/dashboard");
              } catch (err) {
                setServerError(err instanceof ApiError ? err.message : "Could not verify this email.");
              } finally {
                setVerifyBusy(false);
              }
            }}
          >
            <Input
              label="Owner work email"
              type="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
            <Input
              label="Verification code"
              required
              value={verifyCode}
              onChange={(event) => setVerifyCode(event.target.value)}
              helperText="Enter the code sent to the owner email."
            />
            <Button type="submit" size="lg" className="w-full" loading={verifyBusy}>
              Verify email
            </Button>
          </form>
        </Card>

        <p className="text-center text-[13px] text-[var(--absquare-text-secondary)]">
          Already have a workspace?{" "}
          <Link href="/login" className="font-medium text-[var(--absquare-brand)] hover:underline">
            Employee login
          </Link>
        </p>
      </div>
    </main>
  );
}
