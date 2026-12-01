/**
 * The critical learner journey, driven through the real UI against the real API and database:
 * register → onboarding → dashboard → lesson → exercises (incl. a deliberate mistake and writing)
 * → corrections → tutor roleplay → progress saved → logout → login → progress persists.
 */
import { expect, request, test, type APIRequestContext, type Page } from "@playwright/test";
import { ADMIN } from "./global-setup";
import { deleteOwnAccount } from "./helpers";

type Answer = { kind: string; text: string; script: string };
type Ex = { id: number; type: string; payload: Record<string, unknown>; grading: Record<string, unknown>; answers: Answer[] };

async function adminApi(baseURL: string): Promise<APIRequestContext> {
  const ctx = await request.newContext({ baseURL });
  const r = await ctx.post("/api/auth/login", { data: ADMIN });
  expect(r.ok()).toBeTruthy();
  return ctx;
}

const fingerprint = (e: { type: string; payload: Record<string, unknown> }) => `${e.type}|${JSON.stringify(e.payload)}`;

/**
 * Answer keys come from the admin API of the stack under test, or, when testing a deployed site
 * without a production admin account (E2E_KEYS_BASE_URL set), from a local copy with identical seed
 * content, matched by exercise type + payload.
 */
async function answerKey(admin: APIRequestContext, lessonSlug: string, sessionExercises: Ex[]): Promise<Ex[]> {
  const lessons = (await (await admin.get("/api/admin/content/lessons?limit=500")).json()).items as { id: number; slug: string }[];
  const lesson = lessons.find((l) => l.slug === lessonSlug)!;
  const items = (await (await admin.get(`/api/admin/content/exercises?parent_id=${lesson.id}`)).json()).items as Ex[];
  const byPrint = new Map(items.map((e) => [fingerprint(e), e]));
  return sessionExercises.map((e) => {
    const k = byPrint.get(fingerprint(e));
    if (!k) throw new Error(`No answer key for exercise ${e.id} (${e.type})`);
    return { ...k, id: e.id };
  });
}


async function answer(page: Page, ex: Ex, wrong = false) {
  const canonical = ex.answers.find((a) => a.kind === "canonical");
  const choice = ex.type === "multiple_choice" || ex.payload.answer_format === "choice";
  if (ex.type === "matching") {
    const pairs = ex.grading.pairs as Record<string, string>;
    const left = ex.payload.left as { id: string }[];
    const right = ex.payload.right as { id: string }[];
    for (const [i, l] of left.entries()) {
      await page.getByTestId("match-left").getByRole("button").nth(i).click();
      const target = wrong ? right[(right.findIndex((r) => r.id === pairs[l.id]) + 1) % right.length].id : pairs[l.id];
      await page.getByTestId("match-right").getByRole("button").nth(right.findIndex((r) => r.id === target)).click();
    }
  } else if (choice) {
    const options = ex.payload.options as { id: string }[];
    const correct = new Set(ex.answers.filter((a) => a.kind === "canonical" || a.kind === "accepted").map((a) => a.text));
    const pick = wrong ? options.find((o) => !correct.has(o.id))! : options.find((o) => o.id === canonical!.text)!;
    await page.getByRole("radio").nth(options.indexOf(pick)).click();
  } else if (ex.type === "word_order" || ex.type === "sentence_construction") {
    const tokens = wrong ? [...(ex.payload.tiles as string[])].reverse() : canonical!.text.split(" ");
    for (const t of tokens) await page.getByTestId("tile-bank").locator("button:not([disabled])", { hasText: t }).first().click();
  } else if (ex.type === "writing") {
    await page.getByLabel("Your writing").fill(wrong ? "xyz" : canonical!.text);
  } else {
    await page.getByLabel("Your answer").fill(wrong ? "xyz" : canonical!.text);
  }
}

test("learner journey end to end", async ({ page, baseURL }) => {
  const admin = await adminApi(process.env.E2E_KEYS_BASE_URL ?? baseURL!);
  const email = `e2e-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@aeai-tests.dev`;
  const password = "e2e learner password";

  // 1. Register
  await page.goto("/");
  await page.getByRole("link", { name: "Get started" }).click();
  await page.getByLabel("Your name").fill("Layla Tester");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Create account" }).click();

  // 2. Onboarding
  await expect(page).toHaveURL(/\/onboarding/);
  await page.getByLabel("Native language").selectOption("en");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Continue" }).click(); // English explanations preselected
  await page.getByRole("button", { name: /first time/ }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: /Complete beginner/ }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: /I live in the UAE/ }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: /Both together/ }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: /10 minutes a day/ }).click();
  await page.getByRole("button", { name: "Start learning" }).click();

  // 3. Dashboard
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByRole("heading", { name: /Layla/ })).toBeVisible();
  await expect(page.getByText("of 40 XP")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Greetings" })).toBeVisible();

  // 4. Start the beginner lesson
  await page.getByRole("link", { name: /Start lesson/ }).click();
  await expect(page.getByRole("heading", { name: "Greetings", level: 1 })).toBeVisible();
  await expect(page.getByText("صباح الخير").first()).toBeVisible();
  const lessonId = Number(page.url().match(/learn\/(\d+)/)![1]);
  const sessionPromise = page.waitForResponse((r) => r.url().includes(`/api/lessons/${lessonId}/sessions`));
  await page.getByRole("link", { name: /Start exercises/ }).click();
  const session = await (await sessionPromise).json();
  const order: Ex[] = await answerKey(admin, "greetings", session.exercises);

  // 5. Complete exercises: first one wrong (then retried at the end), rest right.
  const queue = [...order, order[0]];
  for (const [i, ex] of queue.entries()) {
    await answer(page, ex, i === 0);
    await page.getByRole("button", { name: "Check" }).click();
    await expect(page.getByRole("status").filter({ hasText: /Correct|Not quite|Almost|pairs/ }).first()).toBeVisible();
    await page.getByRole("button", { name: i === queue.length - 1 ? "Finish" : "Continue" }).click();
  }

  // 7. Review corrections on the results screen
  await expect(page.getByText("Lesson complete")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Review your corrections" })).toBeVisible();
  await expect(page.getByText(/Achievement unlocked: First steps/)).toBeVisible();

  // 6. Writing practice with corrections in the writing lab
  await page.goto("/practice/writing");
  await page.getByLabel("Your text").fill("أريد قهوه لو سمحت");
  await page.getByRole("button", { name: "Check writing" }).click();
  await expect(page.getByText(/Modern Standard Arabic/).first()).toBeVisible();
  await page.getByRole("button", { name: "Convert script" }).click();
  await expect(page.getByText("Arabic → Latin")).toBeVisible();

  // 8–9. Tutor roleplay
  await page.goto("/tutor");
  const card = page.locator("div").filter({ has: page.getByRole("heading", { name: "Meeting someone new" }) }).last();
  await card.getByRole("button", { name: "Start" }).click();
  await expect(page).toHaveURL(/\/tutor\/[0-9a-f-]+/);
  for (const msg of ["وعليكم السلام", "bkhair il7amdulillah", "اسمي ليلى", "أنا من الهند"]) {
    await page.getByLabel("Message").fill(msg);
    await page.getByRole("button", { name: "Send" }).click();
    await expect(page.getByLabel("Message")).toHaveValue("");
  }
  await expect(page.getByText(/Scene complete/)).toBeVisible();

  // 10. Saved progress on the dashboard
  await page.goto("/dashboard");
  await expect(page.getByText("Total XP")).toBeVisible();
  const totalXp = Number(await page.getByText("Total XP").locator("xpath=preceding-sibling::p[1]").innerText());
  expect(totalXp).toBeGreaterThan(30);
  await expect(page.getByRole("heading", { name: "How are you?" })).toBeVisible(); // next lesson

  // 11. Log out from the Profile page (available on mobile and desktop)
  await page.goto("/profile");
  await page.getByRole("main").getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login/);

  // 12. Log back in: progress persists
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  const again = Number(await page.getByText("Total XP").locator("xpath=preceding-sibling::p[1]").innerText());
  expect(again).toBe(totalXp);
  await page.goto("/learn");
  // The best-score label is shown from the sm breakpoint up; on phones completion shows as a check icon.
  await expect(page.getByText(/Best \d+%/).first()).toBeAttached();
  await admin.dispose();
  if (process.env.E2E_CLEANUP === "1") await deleteOwnAccount(page);
});
