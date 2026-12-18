import { expect, test } from "@playwright/test";
import { join } from "node:path";
import { ASSETS, discover, login, runInterview } from "./helpers";

test("interview → build → tour → edit hours from the editor → undo", async ({ page }) => {
  await login(page, "9000000201");
  await discover(page, "Sharma's Bakery", "Indore", [join(ASSETS, "sharmas_bakery", "menu.jpg")]);
  await page.getByRole("button", { name: "Everything is right" }).click();
  await page.getByRole("button", { name: /All good, continue/ }).click();
  await runInterview(page, {
    goal: "💬 WhatsApp",
    whatsapp: "Yes, same number",
    story_customer:
      "My father started this bakery in 1987 with one oven and a bicycle for deliveries. We still bake everything fresh every morning, nothing from yesterday goes on the shelf.",
    differentiators: ["Fresh every day", "Custom cakes"],
    site_language: "English",
    look_pick: "a",
    tagline_pick: "a",
  });
  const consoleErrors: string[] = [];
  page.on("console", (m) => m.type() === "error" && consoleErrors.push(m.text()));
  page.on("pageerror", (e) => consoleErrors.push(String(e)));
  await page.getByRole("button", { name: /Build my website/ }).click();
  await expect(page.getByTestId("gen-steps")).toBeVisible();
  await page.waitForURL(/\/site/, { timeout: 60_000 });
  await expect(page.getByText("Your website is ready")).toBeVisible();
  await expect(page.getByText("facts checked, nothing made up")).toBeVisible();

  const site = page.frameLocator('[data-testid="site-preview"]');
  await expect(site.locator(".dk-s-hero h1")).toContainText(/fresh every morning/i);
  await expect(site.locator(".dk-s-hero .dk-quote-credit")).toBeVisible();
  await expect(site.locator(".dk-s-menu_list")).toContainText("₹650");
  await expect(site.locator(".dk-s-hours_location_map")).toContainText("Mon–Fri");

  // ---- guided tour: 5–7 steps from the rationale, each highlighting its section ----
  const tour = page.getByTestId("tour");
  await expect(tour).toContainText(/Step 1 of [5-7]/);
  await expect(page.getByTestId("tour-text")).toContainText("Order on WhatsApp");
  await expect(page.getByTestId("your-words")).toBeVisible(); // the hero reuses the owner's sentence
  await expect(site.locator(".dk-s-hero.is-tour")).toBeVisible();
  await page.getByTestId("tour-next").click();
  await expect(tour).toContainText(/Step 2 of/);
  if (process.env.SHOT_DIR) await page.screenshot({ path: `${process.env.SHOT_DIR}/tour-phone.png` });
  const total = Number((await tour.textContent())!.match(/of (\d)/)![1]);
  for (let i = 2; i < total; i++) await page.getByTestId("tour-next").click();
  await expect(site.locator(".dk-section.is-tour")).toHaveCount(1);
  await page.getByTestId("tour-next").click();
  await expect(page.getByTestId("tour-end")).toBeVisible();
  await expect(page.getByTestId("tour-end").getByRole("button", { name: "Publish" })).toBeVisible();
  await expect(page.getByTestId("different-look")).toBeVisible();
  await page.getByTestId("make-changes").click();
  await expect(page.getByTestId("edit-hint")).toBeVisible();

  // ---- prompt-free editor: tap the hours section, fix the hours under Facts ----
  const ldEl = site.locator('script[type="application/ld+json"]');
  const ld = () => expect.poll(async () => (await ldEl.textContent()) ?? "");
  await ld().toContain('"closes":"22:00"');
  await site.locator(".dk-s-hours_location_map").dispatchEvent("click");
  const sheet = page.getByTestId("section-sheet");
  await expect(sheet).toHaveAttribute("data-section", "hours_location_map");
  await expect(site.locator(".dk-s-hours_location_map.is-selected")).toBeVisible();
  await sheet.getByRole("button", { name: "Something's not right here" }).click();
  await page.getByTestId("not-right").getByRole("button", { name: "Wrong information" }).click();
  const hours = sheet.getByTestId("fact-hours.weekly");
  await hours.getByRole("button", { name: "Every day 9–9" }).click();
  if (process.env.SHOT_DIR) await page.screenshot({ path: `${process.env.SHOT_DIR}/editor-sheet.png` });
  await hours.getByRole("button", { name: "Save" }).click();
  await expect(page.getByTestId("toast")).toContainText("Done");
  // updated everywhere: hero status line, hours section and JSON-LD
  await expect(site.locator(".dk-s-hours_location_map")).toContainText("Mon–Sun");
  await expect(site.locator(".dk-s-hours_location_map")).toContainText("9am–9pm");
  await expect(site.locator(".dk-s-hero .dk-status")).toContainText("9am–9pm");
  await ld().toContain('"opens":"09:00"');
  await ld().not.toContain('"closes":"22:00"');
  await expect(page.getByTestId("toast")).toBeVisible();

  // undo restores the old hours everywhere
  await page.keyboard.press("Escape");
  await page.mouse.click(5, 5);
  await page.getByTestId("edit-toolbar").getByRole("button", { name: /Undo/ }).click();
  await expect(site.locator(".dk-s-hours_location_map")).toContainText("Mon–Fri");
  await expect(site.locator(".dk-s-hours_location_map")).not.toContainText("Mon–Sun");
  await ld().toContain('"closes":"22:00"');
  await expect(page.getByTestId("edit-toolbar").getByRole("button", { name: /Redo/ })).toBeEnabled();

  await page.getByRole("button", { name: "Computer" }).click();
  await expect(site.locator(".dk-s-hero h1")).toBeVisible();
  if (process.env.SHOT_DIR) await page.screenshot({ path: `${process.env.SHOT_DIR}/preview-desktop.png` });
  // the preview is plain HTML + runtime.js: nothing hydrates, so nothing can mismatch
  expect(consoleErrors).toEqual([]);
});
