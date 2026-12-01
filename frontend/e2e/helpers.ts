import { expect, type Page } from "@playwright/test";

/** Remove the test learner through the normal "delete my account" endpoint (used against live sites). */
export async function deleteOwnAccount(page: Page) {
  const status = await page.evaluate(async () => {
    const csrf = document.cookie.match(/aeai_csrf=([^;]+)/)?.[1] ?? "";
    return (await fetch("/api/me", { method: "DELETE", headers: { "X-CSRF-Token": csrf } })).status;
  });
  expect(status).toBe(204);
}
