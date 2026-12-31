import type { Metadata } from "next";
import { Suspense } from "react";
import { headers } from "next/headers";
import localFont from "next/font/local";
import { NuqsAdapter } from "nuqs/adapters/next/app";
import "./globals.css";
import { AppProviders } from "@/lib/auth-context";
import { ToastProvider } from "@/components/ui/toast";
import { MotionProvider } from "@/components/providers/motion-provider";

const inter = localFont({
  src: "./fonts/inter-latin-wght-normal.woff2",
  variable: "--font-inter",
  display: "swap",
  weight: "100 900",
});

const jetbrainsMono = localFont({
  src: "./fonts/jetbrains-mono-latin-wght-normal.woff2",
  variable: "--font-mono",
  display: "swap",
  weight: "100 800",
});

export const metadata: Metadata = {
  title: "ABsquareHR",
  description: "ABsquareHR is the HRMS for ABsquare Solutions Pvt Ltd. People operations, attendance, leave, and India payroll.",
  icons: {
    icon: "/favicon.png",
    apple: "/apple-touch-icon.png",
  },
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  // Nonce CSP is applied during SSR. Reading request headers opts every route
  // into dynamic rendering so Next can stamp the per-request nonce on scripts.
  const nonce = (await headers()).get("x-nonce") ?? undefined;
  return (
    <html lang="en" data-theme="dark" className={`${inter.variable} ${jetbrainsMono.variable}`}>
      <body className="font-sans">
        <script
          nonce={nonce}
          dangerouslySetInnerHTML={{
            __html:
              "try{var t=localStorage.getItem('absquarehr-theme');if(t==='light'||t==='dark'){document.documentElement.setAttribute('data-theme',t)}}catch(e){}",
          }}
        />
        <Suspense fallback={null}>
          <NuqsAdapter>
            <MotionProvider>
              <AppProviders>
                <ToastProvider>{children}</ToastProvider>
              </AppProviders>
            </MotionProvider>
          </NuqsAdapter>
        </Suspense>
      </body>
    </html>
  );
}
