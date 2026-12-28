import { expect, test } from "@playwright/test";

test("the runs agree only when both sources are held", async ({ page }) => {
  await page.goto("/");
  const summary = page.getByText(/recorded pairs differ/);
  await expect(summary).not.toContainText(/, 0 of 12/);

  await page.getByRole("checkbox", { name: /clock/ }).check();
  await expect(summary).not.toContainText(/, 0 of 12/);

  await page.getByRole("checkbox", { name: /hashseed/ }).check();
  await expect(summary).toContainText(/, 0 of 12/);
  await expect(page.getByText("These two runs agree.")).toBeVisible();
  await expect(page.getByText("held fixed")).toHaveCount(2);
});

test("the demo works with the keyboard and starts over after the last pair", async ({ page }) => {
  await page.goto("/");
  const next = page.getByRole("button", { name: /Show next pair/ });
  await expect(next).toContainText("1 of 12");
  await next.focus();
  for (let press = 0; press < 11; press += 1) await page.keyboard.press("Enter");
  await expect(next).toContainText("12 of 12");
  await page.keyboard.press("Enter");
  await expect(next).toContainText("1 of 12");
});

test("the install commands can be copied", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto("/");
  await page.getByRole("button", { name: "Copy" }).last().click();
  await expect(page.getByRole("button", { name: "Copied" })).toBeVisible();
  const text = await page.evaluate(() => navigator.clipboard.readText());
  expect(text).toContain("uv tool install git+https://github.com/tanisheesh/whydiverge");
});

test("a refused copy tells the user what to do", async ({ page }) => {
  await page.addInitScript(() => {
    navigator.clipboard.writeText = () => Promise.reject(new Error("refused"));
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Copy" }).first().click();
  await expect(page.getByText("Select the text to copy it")).toBeVisible();
});
