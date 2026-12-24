import { NextResponse } from "next/server";
import { SITE_NAME } from "@/lib/site";

export const dynamic = "force-dynamic";

const startedAt = Date.now();

type CheckResult = "ok" | "error";

// The site has no database or other service behind it.
function runHealthChecks(): Record<string, CheckResult> {
  return { app: "ok" };
}

export function GET() {
  const checks = runHealthChecks();
  const isHealthy = Object.values(checks).every((state) => state === "ok");

  return NextResponse.json(
    {
      status: isHealthy ? "ok" : "degraded",
      service: SITE_NAME,
      uptimeSeconds: Math.floor((Date.now() - startedAt) / 1000),
      timestamp: new Date().toISOString(),
      checks,
    },
    { status: isHealthy ? 200 : 503, headers: { "Cache-Control": "no-store, max-age=0" } },
  );
}
