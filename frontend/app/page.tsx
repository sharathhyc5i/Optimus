"use client";

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { env } from "@/lib/env";

type ApiStatus = "checking" | "online" | "offline";

export default function HomePage() {
  const [status, setStatus] = useState<ApiStatus>("checking");

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${env.NEXT_PUBLIC_API_URL}/health`, { signal: controller.signal })
      .then((response) => setStatus(response.ok ? "online" : "offline"))
      .catch(() => {
        if (!controller.signal.aborted) setStatus("offline");
      });
    return () => controller.abort();
  }, []);

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-xl flex-col justify-center gap-8 px-4 py-12">
      <header className="flex flex-col gap-3">
        <p className="text-sm text-[var(--text-muted)]">Phase 1 · skeleton</p>
        <h1 className="font-[family-name:var(--font-display)] text-[clamp(2rem,1.5rem+2vw,3.25rem)] leading-tight font-bold">
          Hello, I&apos;m Optimus.
        </h1>
        <p className="text-[var(--text-muted)]">
          This is the foundation. Chat, memory and voice arrive in the next phases.
        </p>
      </header>

      <section
        aria-live="polite"
        className="glass-panel flex items-center justify-between gap-4 rounded-[var(--radius-lg)] border border-[var(--glass-border)] bg-[var(--glass)] p-5 shadow-[var(--shadow-2)] backdrop-blur-xl"
      >
        <div>
          <p className="text-sm font-medium">API connection</p>
          <p data-testid="api-status" className="text-sm text-[var(--text-muted)]">
            {status === "checking" && "Checking…"}
            {status === "online" && "Online"}
            {status === "offline" && "Offline. Start the backend with docker compose up."}
          </p>
        </div>
        <Button variant="glass" onClick={() => window.location.reload()}>
          Retry
        </Button>
      </section>
    </main>
  );
}
