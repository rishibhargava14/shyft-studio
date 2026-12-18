import { expect, test } from "@playwright/test";
import { join } from "node:path";
import { ASSETS, discover, login, runInterview } from "./helpers";

test("Sharma's Bakery: discovery + interview in ≤ 14 questions", async ({ page }) => {
  await login(page, "9000000101");
  await discover(page, "Sharma's Bakery", "Indore", [join(ASSETS, "sharmas_bakery", "menu.jpg")]);
  await expect(page.getByTestId("card-offerings")).toContainText("Pineapple Cake");
  await expect(page.getByTestId("card-contact.phone")).toContainText("from Google");
  await page.getByRole("button", { name: "Everything is right" }).click();
  await page.getByRole("button", { name: /All good, continue/ }).click();
  const asked = await runInterview(page, {
    goal: "💬 WhatsApp",
    whatsapp: "Yes, same number",
    story_customer:
      "My father started this bakery in 1987 with one oven and a bicycle for deliveries. We still bake everything fresh every morning, nothing from yesterday goes on the shelf.",
    differentiators: ["Fresh every day", "Custom cakes"],
    site_language: "English",
    look_pick: "a",
    tagline_pick: "a",
  });
  const questions = asked.filter((q) => q !== "confirm");
  expect(questions.length).toBeLessThanOrEqual(14);
  expect(questions).toContain("story_customer");
  await expect(page.getByTestId("interview-done")).toContainText("In your words");
});

test("QuickFix Plumbing: service areas and calls in ≤ 14 questions", async ({ page }) => {
  await login(page, "9000000103");
  await discover(page, "QuickFix Plumbing", "Bengaluru", [join(ASSETS, "quickfix_plumbing", "rate_card.jpg")]);
  await page.getByRole("button", { name: "Everything is right" }).click();
  await page.getByRole("button", { name: /All good, continue/ }).click();
  const asked = await runInterview(page, {
    goal: "📞 They call",
    whatsapp: "Yes, same number",
    service_area: ["HSR Layout", "Koramangala", "BTM Layout"],
    story_customer:
      "Most of our calls come at night when a pipe suddenly bursts. In HSR and Koramangala we reach within one hour.",
    site_language: "English",
    look_pick: "a",
  });
  const questions = asked.filter((q) => q !== "confirm");
  expect(questions.length).toBeLessThanOrEqual(14);
  expect(questions).toContain("service_area");
});
