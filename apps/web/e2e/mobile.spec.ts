import { expect, test, type Page } from "@playwright/test";
import { API } from "../playwright.config";
import { login } from "./helpers";

// 360px is the narrowest common Android width (§12). Every owner screen must fit it without sideways scrolling.
test.use({ viewport: { width: 360, height: 740 } });

async function noOverflow(page: Page, path: string) {
  await page.goto(path);
  await page.waitForLoadState("networkidle");
  await expect(page.getByRole("status", { name: "Loading" })).toHaveCount(0, { timeout: 30_000 });
  const wide = await page.evaluate(() => {
    const vw = document.documentElement.clientWidth;
    const out = [...document.querySelectorAll("body *")]
      .filter((el) => {
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.right > vw + 1 && getComputedStyle(el).position !== "fixed" && !el.closest("iframe, [data-allow-overflow], .overflow-x-auto, .overflow-auto");
      })
      .map((el) => `${el.tagName.toLowerCase()}.${String(el.className).slice(0, 60)}`);
    return { scroll: document.documentElement.scrollWidth - vw, out: out.slice(0, 5) };
  });
  expect(wide.scroll, `${path} scrolls sideways: ${wide.out.join(", ")}`).toBeLessThanOrEqual(0);
}

test("every owner screen fits 360px; settings keys are masked; admin log lists calls", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await noOverflow(page, "/");
  await noOverflow(page, "/login");
  test.setTimeout(240_000); // first visits compile each route in dev
  await login(page, "9000000101"); // the seeded demo admin (Sharma's Bakery)
  await page.waitForURL(/\/b\/[a-f0-9]+$/);
  const id = page.url().split("/b/")[1];
  for (const p of ["", "/site", "/publish", "/updates", "/inbox", "/insights", "/discover", "/interview"]) await noOverflow(page, `/b/${id}${p}`);
  await noOverflow(page, "/start");
  await noOverflow(page, "/settings");

  // bring your own key: saved encrypted, shown only as its last 4 characters, resettable to the server default
  const llm = page.getByTestId("provider-llm");
  await expect(llm).toContainText("Demo mode");
  await llm.getByRole("button", { name: "Change" }).click();
  await page.getByTestId("provider-select-llm").selectOption("anthropic");
  await page.getByTestId("model-llm").fill("claude-haiku-4-5");
  await page.getByTestId("key-llm").fill("sk-ant-test-key-9876");
  await llm.getByRole("button", { name: "Save" }).click();
  await expect(llm).toContainText("Your key ••••9876");
  await expect(llm).toContainText("claude-haiku-4-5");
  const token = await page.evaluate(() => localStorage.getItem("dukaan.token"));
  const raw = await (await page.request.get(`${API}/settings`, { headers: { Authorization: `Bearer ${token}` } })).text();
  expect(raw).not.toContain("sk-ant-test-key-9876");
  await llm.getByRole("button", { name: "Change" }).click();
  await llm.getByRole("button", { name: "Use server default" }).click();
  await expect(llm).toContainText("Demo mode");
  await page.getByTestId("llm-test").click();
  await expect(page.getByTestId("llm-test-result")).toContainText("Works");

  // the internal LLM log (admins only; the seed makes the demo owner an admin)
  await page.getByRole("button", { name: "AI call log (admin)" }).click();
  await expect(page.getByTestId("llm-calls").locator("li").first()).toBeVisible();
  await page.getByTestId("llm-calls").locator("li button").first().click();
  await expect(page.locator("pre").first()).toBeVisible();
  await noOverflow(page, "/admin/llm");
  expect(errors).toEqual([]);
});
