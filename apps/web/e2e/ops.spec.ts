import { expect, test, type Page } from "@playwright/test";
import { join } from "node:path";
import { API } from "../playwright.config";
import { ASSETS, login } from "./helpers";

// Seeded + published by the API's --seed. Chai Adda (a Hindi site) is not touched by the other specs.
const SLUG = "chai-adda-cafe";

async function bizId(page: Page): Promise<string> {
  const token = await page.evaluate(() => localStorage.getItem("dukaan.token"));
  const r = await page.request.get(`${API}/businesses`, { headers: { Authorization: `Bearer ${token}` } });
  return (await r.json())[0].id;
}

async function say(page: Page, text: string) {
  const before = await page.getByTestId("msg-out").count();
  await page.getByTestId("chat-input").fill(text);
  await page.getByTestId("chat-send").click();
  await expect(page.getByTestId("msg-out")).toHaveCount(before + 1, { timeout: 60_000 });
  return page.getByTestId("msg-out").last();
}

test("owner updates by chat: preview, YES, live site, closure banner, leads in inbox + chat", async ({ page, context }) => {
  await login(page, "9000000106");
  await page.waitForURL(/\/b\/[a-f0-9]+$/);
  const id = await bizId(page);
  await expect(page.getByTestId("site-status")).toBeVisible();
  await page.getByTestId("nav-updates").click();
  await expect(page).toHaveURL(new RegExp(`/b/${id}/updates`));

  // photo + "new item mango cheesecake 250" → summary + preview link; nothing live until YES
  await page.getByTestId("chat-photo").setInputFiles(join(ASSETS, "chai_adda", "counter.jpg"));
  await expect(page.getByTestId("chat-send")).toBeVisible();
  const reply = await say(page, "new item mango cheesecake 250");
  await expect(reply).toContainText("Mango Cheesecake");
  await expect(reply).toContainText("250");
  await expect(page.getByTestId("msg-in").last().locator("img")).toBeVisible();
  let live = await page.request.get(`/s/${SLUG}`);
  expect(await live.text()).not.toContain("Mango Cheesecake");

  const link = reply.getByTestId("preview-link");
  await expect(link).toHaveAttribute("target", "_blank");
  const preview = await context.newPage();
  await preview.goto((await link.getAttribute("href"))!);
  await expect(preview.getByTestId("preview-bar")).toContainText("Reply YES");
  await expect(preview.getByText("Mango Cheesecake").first()).toBeVisible();
  await preview.close();

  await page.getByTestId("quick-replies").getByRole("button", { name: "YES" }).click();
  await expect(page.getByTestId("msg-out").last()).toContainText("live", { timeout: 60_000 });
  live = await page.request.get(`/s/${SLUG}`);
  expect(await live.text()).toContain("Mango Cheesecake");

  // "closed Monday for Diwali" → YES → banner on the live site (auto-expiry: covered by the API tests)
  const closed = await say(page, "closed Monday for Diwali");
  await expect(closed).toContainText("Diwali");
  await page.getByTestId("quick-replies").getByRole("button", { name: "YES" }).click();
  await expect(page.getByTestId("msg-out").last()).toContainText("live", { timeout: 60_000 });

  const site = await context.newPage();
  await site.goto(`/s/${SLUG}`);
  await expect(site.locator(".dk-banner")).toContainText("Diwali");
  await expect(site.getByText("Mango Cheesecake").first()).toBeVisible();

  // a visitor leaves an enquiry → it lands in the inbox and in the owner's chat
  const form = site.locator("form[data-dk-form='contact'], form[data-dk-form='callback']").first();
  await form.scrollIntoViewIfNeeded();
  await form.locator("input[name=name]").fill("Ravi Verma");
  await form.locator("input[name=phone]").fill("98765 43210");
  const msg = form.locator("textarea[name=message]");
  if (await msg.count()) await msg.fill("Do you take party orders for 20 people?");
  await form.locator("button[type=submit]").click();
  await expect(form.locator(".dk-form-status")).not.toBeEmpty();
  await site.close();

  await expect(page.getByTestId("msg-out").last()).toContainText("Ravi Verma", { timeout: 20_000 }); // chat polls
  await page.getByTestId("nav-inbox").click();
  const lead = page.getByTestId("lead").first();
  await expect(lead).toContainText("Ravi Verma");
  await lead.getByRole("button", { name: /Mark done|पूरा हुआ/ }).click();
  await expect(lead).toContainText(/Done|पूरा/);

  // visits from this test show up in insights
  await page.getByTestId("nav-insights").click();
  await expect(page.getByTestId("stat-visits")).toBeVisible();
  await expect(page.getByRole("button", { name: "Show as table" }).first()).toBeVisible();
});
