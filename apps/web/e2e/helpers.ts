import { expect, type Page } from "@playwright/test";
import { join } from "node:path";

export const ASSETS = join(__dirname, "..", "..", "..", "evals", "businesses", "assets");

export async function login(page: Page, phone: string) {
  await page.goto("/login");
  await page.getByLabel("Phone number").fill(phone);
  await page.getByRole("button", { name: "Send code" }).click();
  await page.getByLabel("Enter the 6-digit code").fill("123456");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.waitForURL(/\/(start|dashboard|b\/[a-f0-9]+)/);
}

export async function discover(page: Page, name: string, city: string, photos: string[]) {
  await page.goto("/start");
  await page.locator('input[name="name"]').fill(name);
  await page.locator('input[name="city"]').fill(city);
  if (photos.length) await page.getByTestId("photo-input").setInputFiles(photos);
  await page.getByRole("button", { name: /Find my business/ }).click();
  await page.waitForURL(/\/discover/, { timeout: 60_000 });
  await expect(page.getByText("Here's what we found").first()).toBeVisible();
}

type Script = Record<string, unknown>;

/** Answers whatever the engine asks, using the golden script; falls back to confirming prefilled data or skipping. */
export async function runInterview(page: Page, script: Script, maxSteps = 30) {
  const asked: string[] = [];
  for (let i = 0; i < maxSteps; i++) {
    const done = page.getByTestId("interview-done");
    const q = page.locator("[data-testid^='q-']");
    await expect(done.or(q).first()).toBeVisible({ timeout: 30_000 });
    if (await done.isVisible()) return asked;
    const testId = (await q.getAttribute("data-testid"))!;
    const qid = testId.slice(2);
    const format = (await q.getAttribute("data-format"))!;
    asked.push(qid);
    const v = script[qid];
    const skip = () => page.getByRole("button", { name: "Skip" }).click();
    if (format === "confirm_card") await page.getByRole("button", { name: /Yes, that's right/ }).click();
    else if (v === "skip") await skip();
    else if (format === "chips_single") await q.getByRole("button", { name: String(v ?? "") }).first().click();
    else if (format === "chips_multi") {
      for (const label of (v as string[]) ?? []) await q.getByRole("button", { name: label }).click();
      if (!v) await q.getByRole("button").first().click();
      await page.getByRole("button", { name: "Next", exact: true }).click();
    } else if (format === "this_or_that") await page.getByTestId(`tot-${v ?? "a"}`).click();
    else if (format === "slider") await page.getByRole("button", { name: "Next", exact: true }).click();
    else if (format === "voice_or_text") {
      if (!v) { await skip(); continue; }
      const typeInstead = page.getByRole("button", { name: "Type instead" });
      if (await typeInstead.isVisible()) await typeInstead.click();
      await q.locator("textarea, input").first().fill(String(v));
      await page.getByRole("button", { name: "Next", exact: true }).click();
    } else if (format === "list_builder") {
      for (const item of (v as string[]) ?? []) {
        await q.getByRole("textbox").fill(item);
        await q.getByRole("button", { name: "Add", exact: true }).click();
      }
      const ok = page.getByRole("button", { name: "These are right" });
      if (await ok.isEnabled()) await ok.click();
      else await skip();
    } else if (format === "hours_picker") await page.getByRole("button", { name: "Save hours" }).click();
    else await skip();
    await expect(page.locator(`[data-testid='${testId}']`)).toHaveCount(0, { timeout: 30_000 }).catch(() => {});
  }
  throw new Error(`interview did not finish: ${asked.join(", ")}`);
}
