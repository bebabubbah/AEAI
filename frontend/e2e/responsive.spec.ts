import { expect, test } from "@playwright/test";
import { deleteOwnAccount } from "./helpers";

test("landing and auth pages render on mobile without horizontal scroll", async ({ page }) => {
  for (const path of ["/", "/login", "/register"]) {
    await page.goto(path);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow, path).toBeLessThanOrEqual(1);
  }
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.locator('[lang="ar"]').first()).toBeVisible();
});

test("signed-in mobile shell uses bottom navigation", async ({ page }) => {
  const email = `e2e-m-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@aeai-tests.dev`;
  await page.goto("/register");
  await page.getByLabel("Your name").fill("Mobile Tester");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("mobile tester password");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/onboarding/);
  // Skip ahead through onboarding using the API so this test focuses on layout.
  await page.evaluate(async () => {
    const csrf = document.cookie.match(/aeai_csrf=([^;]+)/)![1];
    await fetch("/api/me/onboarding", { method: "POST", headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
      body: JSON.stringify({ native_language: "en", explanation_language: "en", prior_arabic: "none", self_reported_level: "new", motivation: "travel", script_preference: "both", daily_goal_minutes: 5 }) });
  });
  await page.goto("/dashboard");
  const nav = page.getByRole("navigation", { name: "Main" }).last();
  await expect(nav).toBeVisible();
  await nav.getByRole("link", { name: "Learn" }).click();
  await expect(page).toHaveURL(/\/learn/);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
  if (process.env.E2E_CLEANUP === "1") await deleteOwnAccount(page);
});
