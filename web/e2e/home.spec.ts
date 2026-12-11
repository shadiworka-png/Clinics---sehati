import { expect, test } from "@playwright/test";
import ar from "../messages/ar.json";

test("home page renders in Arabic, right-to-left", async ({ page }) => {
  await page.goto("/");

  const html = page.locator("html");
  await expect(html).toHaveAttribute("dir", "rtl");
  await expect(html).toHaveAttribute("lang", "ar");
  await expect(page).toHaveTitle(ar.meta.title);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(ar.home.title);

  const direction = await page.evaluate(() => getComputedStyle(document.body).direction);
  expect(direction).toBe("rtl");
});

test("home page uses the Arabic font", async ({ page }) => {
  await page.goto("/");
  const family = await page.evaluate(() => getComputedStyle(document.body).fontFamily);
  expect(family).toContain("IBM Plex Sans Arabic");
});

test("system status card is shown", async ({ page }) => {
  await page.goto("/");
  const card = page.getByTestId("system-status");
  await expect(card).toBeVisible();
  await expect(card.getByRole("heading")).toHaveText(ar.status.title);
});

test("no horizontal scroll on small screens", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/");
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
  );
  expect(overflow).toBe(false);
});

test("security headers are sent", async ({ request }) => {
  const response = await request.get("/");
  const csp = response.headers()["content-security-policy"] ?? "";
  expect(csp).toContain("default-src 'self'");
  expect(csp).toContain("frame-ancestors 'none'");
  expect(response.headers()["x-frame-options"]).toBe("DENY");
});

test("doctor page has no horizontal scroll on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await page.goto("/search");
  await page.waitForLoadState("networkidle");
  const card = page.getByTestId("doctor-card").first();
  test.skip((await card.count()) === 0, "needs demo data");
  await card.click();
  await page.getByTestId("booking-panel").waitFor();
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
});
