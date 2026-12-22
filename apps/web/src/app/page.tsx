"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { LandingPage } from "@/components/marketing/landing-page";
import { Skeleton } from "@/components/ui/skeleton";

export default function HomePage() {
  const router = useRouter();
  const { token, isLoading } = useAuth();

  useEffect(() => {
    if (!isLoading && token) {
      router.replace("/dashboard");
    }
  }, [token, isLoading, router]);

  if (isLoading || token) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#12082a] p-6">
        <div className="w-full max-w-sm space-y-3">
          <Skeleton className="h-8 w-40 bg-white/10" />
          <Skeleton className="h-24 w-full bg-white/10" />
        </div>
      </main>
    );
  }

  return <LandingPage />;
}
