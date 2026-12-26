"use client";

import * as React from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { apiFetch, ApiError } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

function SsoCallbackInner() {
  const router = useRouter();
  const params = useSearchParams();
  const { setToken } = useAuth();
  const [error, setError] = React.useState<string | null>(null);
  const [challenge, setChallenge] = React.useState<string | null>(null);
  const [mfaCode, setMfaCode] = React.useState("");
  const [busy, setBusy] = React.useState(false);

  React.useEffect(() => {
    const code = params.get("code");
    const state = params.get("state");
    if (!code || !state) {
      setError("SSO callback is missing the authorization code.");
      return;
    }
    void (async () => {
      try {
        const res = await apiFetch<{
          status: string;
          access_token?: string;
          mfa_challenge_token?: string;
        }>("/integrations/public/sso/callback", {
          method: "POST",
          body: JSON.stringify({ code, state }),
        });
        if (res.status === "authenticated" && res.access_token) {
          setToken(res.access_token);
          router.replace("/dashboard");
          return;
        }
        if (res.mfa_challenge_token) {
          setChallenge(res.mfa_challenge_token);
          return;
        }
        setError("SSO sign-in could not be completed.");
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "SSO sign-in failed.");
      }
    })();
  }, [params, router, setToken]);

  const onVerifyMfa = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!challenge) return;
    setBusy(true);
    setError(null);
    try {
      const res = await apiFetch<{ access_token?: string }>("/auth/mfa/verify", {
        method: "POST",
        body: JSON.stringify({ code: mfaCode, mfa_challenge_token: challenge }),
      });
      if (!res.access_token) {
        throw new Error("MFA verification did not return a session.");
      }
      setToken(res.access_token);
      router.replace("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "MFA verification failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-[var(--absquare-bg-canvas)] px-4">
      <Card>
        {challenge ? (
          <form onSubmit={onVerifyMfa} className="space-y-3">
            <p className="text-[14px] text-[var(--absquare-text-primary)]">
              Enter your authenticator code to finish SSO.
            </p>
            <Input
              label="Authenticator code"
              value={mfaCode}
              onChange={(event) => setMfaCode(event.target.value)}
              required
            />
            {error && <p className="text-[13px] text-[var(--absquare-danger-fg)]">{error}</p>}
            <Button type="submit" loading={busy}>
              Verify
            </Button>
          </form>
        ) : (
          <p className="text-[14px] text-[var(--absquare-text-primary)]">
            {error ?? "Completing enterprise sign-in…"}
          </p>
        )}
      </Card>
    </main>
  );
}

export default function SsoCallbackPage() {
  return (
    <React.Suspense fallback={<p className="p-8 text-center text-[14px]">Completing enterprise sign-in…</p>}>
      <SsoCallbackInner />
    </React.Suspense>
  );
}
