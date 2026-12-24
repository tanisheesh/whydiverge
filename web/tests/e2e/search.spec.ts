import { expect, test } from "@playwright/test";

const SITE = "https://whydiverge.tanisheesh.in";

test.skip(({ isMobile }) => isMobile, "These answers do not depend on the screen size");

test("health answers without being cached", async ({ request }) => {
  const response = await request.get("/api/health");
  expect(response.status()).toBe(200);
  expect(response.headers()["cache-control"]).toContain("no-store");
  expect(await response.json()).toMatchObject({
    status: "ok",
    service: "whydiverge",
    checks: { app: "ok" },
  });
});

test("the API description covers every documented endpoint", async ({ request }) => {
  const spec = (await (await request.get("/api/openapi.json")).json()) as {
    openapi: string;
    paths: Record<string, unknown>;
  };
  expect(spec.openapi).toBe("3.1.0");
  for (const path of Object.keys(spec.paths)) expect((await request.get(path)).ok()).toBe(true);
});

test("crawlers find the sitemap, and every page in it works", async ({ request }) => {
  const robots = await (await request.get("/robots.txt")).text();
  expect(robots).toContain(`Sitemap: ${SITE}/sitemap.xml`);
  expect(robots).not.toMatch(/^Disallow:\s*\/\s*$/m);

  const sitemap = await (await request.get("/sitemap.xml")).text();
  const pages = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((match) => match[1] ?? "");
  expect(pages.length).toBe(4);
  for (const page of pages) {
    const { pathname } = new URL(page);
    expect((await request.get(pathname)).status()).toBe(200);
  }
  expect(await (await request.get("/llms.txt")).text()).toContain("# whydiverge");
});

test("the IndexNow route shows a key only if one is set", async ({ request }) => {
  const response = await request.get("/indexnow-key.txt");
  expect(response.status()).toBe(process.env.BASE_URL || process.env.INDEXNOW_KEY ? 200 : 404);
});

test("each page has its own title, description and address", async ({ page }) => {
  const seen = new Set<string>();
  for (const path of ["/", "/privacy", "/terms"]) {
    await page.goto(path);
    const title = await page.title();
    expect(title.length).toBeLessThan(60);
    seen.add(title);
    const canonical = await page.locator('link[rel="canonical"]').getAttribute("href");
    expect(canonical).toBe(path === "/" ? SITE : `${SITE}${path}`);
    const description = await page.locator('meta[name="description"]').getAttribute("content");
    expect(description?.length).toBeGreaterThanOrEqual(150);
    expect(description?.length).toBeLessThanOrEqual(160);
  }
  expect(seen.size).toBe(3);
});

test("the preview image and the structured data are valid", async ({ page, request }) => {
  await page.goto("/");
  const image = await page.locator('meta[property="og:image"]').getAttribute("content");
  const { pathname, search } = new URL(image ?? "");
  const response = await request.get(`${pathname}${search}`);
  expect(response.headers()["content-type"]).toBe("image/png");
  await expect(page.locator('meta[property="og:image:width"]')).toHaveAttribute("content", "1200");
  await expect(page.locator('meta[name="twitter:card"]')).toHaveAttribute(
    "content",
    "summary_large_image",
  );

  const raw = await page.locator('script[type="application/ld+json"]').textContent();
  const types = (JSON.parse(raw ?? "") as { "@graph": { "@type": string }[] })["@graph"];
  expect(types.map((entry) => entry["@type"])).toEqual([
    "WebSite",
    "SoftwareApplication",
    "SoftwareSourceCode",
    "Person",
  ]);
});

test("the content policy blocks foreign scripts", async ({ request }) => {
  const policy = (await request.get("/")).headers()["content-security-policy"] ?? "";
  expect(policy).toContain("default-src 'self'");
  expect(policy).toContain("frame-ancestors 'none'");
  expect(policy).not.toContain("jsdelivr");
  expect((await request.get("/")).headers()["x-powered-by"]).toBeUndefined();
});
