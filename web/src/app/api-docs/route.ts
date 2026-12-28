import { SITE_NAME, SITE_URL } from "@/lib/site";

// Changing the version also needs a new hash:
// curl -sL <url> | openssl dgst -sha384 -binary | openssl base64 -A
const SCRIPT_URL =
  "https://cdn.jsdelivr.net/npm/@scalar/api-reference@1.89.0/dist/browser/standalone.js";
const SCRIPT_HASH = "sha384-xe2T/vWpnA8/GyHv6E94/qAF/Ajwj9UzVI2Q5fRon0voFzu5RRIIc+3+XDsFp5zB";
const OPTIONS = JSON.stringify({
  layout: "modern",
  withDefaultFonts: false,
  telemetry: false,
  showDeveloperTools: "never",
  agent: { disabled: true },
});

const HTML = `<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>API Docs | ${SITE_NAME}</title>
    <meta name="description" content="Reference for the small API of the ${SITE_NAME} website: one endpoint that reports whether the site is up. The command line tool runs locally and has no web API." />
    <meta property="og:title" content="API Docs | ${SITE_NAME}" />
    <meta property="og:url" content="${SITE_URL}/api-docs" />
    <meta property="og:image" content="${SITE_URL}/opengraph-image" />
    <link rel="canonical" href="${SITE_URL}/api-docs" />
    <link rel="icon" href="/icon.svg" type="image/svg+xml" />
  </head>
  <body>
    <noscript>
      <h1>${SITE_NAME} website API</h1>
      <p>${SITE_NAME} is a command line tool that runs on your machine and has no web API. This page describes the API of its website, which has one endpoint.</p>
      <h2>GET /api/health</h2>
      <p>Returns the status and the uptime of the instance that answered, as JSON with the fields status, service, uptimeSeconds, timestamp and checks. The answer is 200 if the site works and 503 if a check failed. It needs no key.</p>
      <p><a href="/api/openapi.json">OpenAPI description</a> · <a href="/">Home page of ${SITE_NAME}</a> · <a href="https://github.com/tanisheesh/whydiverge/blob/main/docs/USAGE.md">Commands of the tool</a></p>
    </noscript>
    <script id="api-reference" data-url="/api/openapi.json" data-configuration='${OPTIONS}'></script>
    <script src="${SCRIPT_URL}" integrity="${SCRIPT_HASH}" crossorigin="anonymous"></script>
  </body>
</html>`;

export const dynamic = "force-static";

export function GET() {
  return new Response(HTML, {
    headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "public, max-age=300" },
  });
}
