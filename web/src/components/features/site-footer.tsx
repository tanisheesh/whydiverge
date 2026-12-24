"use client";

import { useEffect, useState } from "react";

type HealthState = "checking" | "ok" | "degraded";

const HEALTH_URL = "/api/health";
const TIMEOUT_MS = 5000;
const STATUS: Record<HealthState, { dot: string; label: string }> = {
  checking: { dot: "bg-quiet", label: "Checking status..." },
  ok: { dot: "bg-emerald-600", label: "All Systems Functional" },
  degraded: { dot: "bg-amber-500", label: "System Degraded" },
};
const LINK = "inline-flex min-h-10 items-center gap-1.5 transition-colors hover:text-ink";
const EXTERNAL = { target: "_blank", rel: "noopener noreferrer" } as const;

async function readHealth(signal: AbortSignal): Promise<HealthState> {
  const response = await fetch(HEALTH_URL, { cache: "no-store", signal });
  if (!response.ok) return "degraded";
  const body: unknown = await response.json();
  const status =
    typeof body === "object" && body !== null && "status" in body ? body.status : undefined;
  return status === "ok" || status === "healthy" ? "ok" : "degraded";
}

export function SiteFooter() {
  const [health, setHealth] = useState<HealthState>("checking");

  useEffect(() => {
    let mounted = true;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
    readHealth(controller.signal)
      .catch((): HealthState => "degraded")
      .then((state) => {
        if (mounted) setHealth(state);
      })
      .finally(() => clearTimeout(timer));
    return () => {
      mounted = false;
      clearTimeout(timer);
      controller.abort();
    };
  }, []);

  const { dot, label } = STATUS[health];
  return (
    <footer className="border-t border-line py-5 text-[13px] text-quiet">
      <div className="mx-auto flex max-w-5xl flex-col px-5 items-center justify-between gap-2 lg:flex-row">
        <p>
          © <span suppressHydrationWarning>{new Date().getFullYear()}</span> |{" "}
          <a
            href="https://tanisheesh.in"
            {...EXTERNAL}
            className="inline-flex min-h-10 items-center font-medium text-ink underline-offset-4 hover:underline"
          >
            Tanish Poddar
          </a>{" "}
          — crafted with{" "}
          <span aria-hidden="true" className="text-red-600">
            ❤
          </span>
        </p>
        <nav
          aria-label="Footer links and system status"
          className="flex flex-wrap items-center justify-center gap-x-5"
        >
          <a href={HEALTH_URL} {...EXTERNAL} aria-live="polite" className={LINK}>
            <span aria-hidden="true" className={`size-2 rounded-full ${dot}`} />
            {label}
          </a>
          <a href="/api-docs" className={LINK}>
            API Docs
          </a>
          <a href="/privacy" className={LINK}>
            Privacy
          </a>
          <a href="/terms" className={LINK}>
            Terms
          </a>
          <a href="https://github.com/sponsors/tanisheesh" {...EXTERNAL} className={LINK}>
            <span aria-hidden="true" className="text-pink-600">
              ♥
            </span>
            Sponsor
          </a>
          <a href="https://buymeacoffee.com/tanisheesh" {...EXTERNAL} className={LINK}>
            Buy Me a Coffee
          </a>
        </nav>
      </div>
    </footer>
  );
}
