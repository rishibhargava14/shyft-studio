import { expect, test } from "@playwright/test";

test("site-kit gallery renders every section variant in every theme without errors", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.goto("/dev/site-kit?theme=all");
  const items = page.getByTestId("gallery-item");
  await expect(items.first()).toBeVisible();
  // 28 section variants + the floating buttons demo
  await expect(items).toHaveCount(29);
  for (const fam of ["warm-artisan", "clean-modern", "bold-local", "calm-premium"]) {
    expect(await page.locator(`.dk-theme-${fam}`).count()).toBeGreaterThanOrEqual(28);
  }
  expect(errors).toEqual([]);
});

test("editor mode highlights placeholders; published mode shows the fallback", async ({ page }) => {
  await page.goto("/dev/site-kit?theme=warm-artisan&mode=editor");
  await expect(page.locator(".dk-ph").first()).toBeVisible();
  await page.goto("/dev/site-kit?theme=warm-artisan&mode=published");
  await expect(page.locator(".dk-ph")).toHaveCount(0);
  await expect(page.getByText("Ask at the counter").first()).toBeVisible();
});
