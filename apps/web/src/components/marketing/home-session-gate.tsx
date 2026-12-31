"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { Skeleton } from "@/components/ui/skeleton";

export function HomeSessionGate() {
  const router = useRouter();
  const { token, isLoading } = useAuth();

  useEffect(() => {
    if (!isLoading && token) {
      router.replace("/dashboard");
    }
  }, [token, isLoading, router]);

  if (isLoading || !token) {
    return null;
  }

  return (
    <main className="fixed inset-0 z-50 flex min-h-screen items-center justify-center bg-transparent p-6">
      <div className="w-full max-w-sm space-y-4">
        <Skeleton className="h-8 w-40 bg-[var(--glass-1-fill)]" />
        <Skeleton className="h-24 w-full bg-[var(--glass-1-fill)]" />
      </div>
    </main>
  );
}
