import { NextResponse } from "next/server";
import { CONTACT_EMAIL, SITE_NAME } from "@/lib/site";

const HEALTH_SCHEMA = {
  type: "object",
  properties: {
    status: { type: "string", enum: ["ok", "degraded"] },
    service: { type: "string" },
    uptimeSeconds: { type: "integer" },
    timestamp: { type: "string", format: "date-time" },
    checks: {
      type: "object",
      additionalProperties: { type: "string", enum: ["ok", "error"] },
    },
  },
  required: ["status", "service", "uptimeSeconds", "timestamp", "checks"],
};

const HEALTH_CONTENT = { "application/json": { schema: HEALTH_SCHEMA } };

const OPENAPI_SPEC = {
  openapi: "3.1.0",
  info: {
    title: `${SITE_NAME} website API`,
    version: "1.1.0",
    description:
      "The API of this website. whydiverge itself is a command line tool that runs on your machine and has no web API.",
    contact: { name: "Tanish Poddar", url: "https://tanisheesh.in", email: CONTACT_EMAIL },
  },
  servers: [{ url: "/", description: "This site" }],
  tags: [{ name: "Health", description: "Shows whether the website is up" }],
  paths: {
    "/api/health": {
      get: {
        operationId: "getHealth",
        tags: ["Health"],
        summary: "Status of the website",
        description: "Returns the status and the uptime of the instance that answered.",
        security: [],
        responses: {
          "200": { description: "The site works", content: HEALTH_CONTENT },
          "503": { description: "A check failed", content: HEALTH_CONTENT },
        },
      },
    },
  },
};

export const dynamic = "force-static";

export function GET() {
  return NextResponse.json(OPENAPI_SPEC, { headers: { "Cache-Control": "public, max-age=300" } });
}
