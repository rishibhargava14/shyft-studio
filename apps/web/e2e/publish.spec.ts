import { expect, test, type Page } from "@playwright/test";
import JSZip from "jszip";
import { mkdtempSync, mkdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { pathToFileURL } from "node:url";
import { API } from "../playwright.config";
import { login } from "./helpers";

// The API starts with --seed: every golden business is already generated and published.
const SLUG = "sharmas-bakery";

async function bizId(page: Page): Promise<string> {
  const token = await page.evaluate(() => localStorage.getItem("dukaan.token"));
  const r = await page.request.get(`${API}/businesses`, { headers: { Authorization: `Bearer ${token}` } });
  return (await r.json())[0].id;
}

/** Share of differing pixels between two PNG screenshots, computed in the browser. */
async function pixelDiff(page: Page, a: Buffer, b: Buffer): Promise<number> {
  return page.evaluate(
    async ([x, y]) => {
      const load = (src: string) => new Promise<HTMLImageElement>((ok) => { const i = new Image(); i.onload = () => ok(i); i.src = src; });
      const [ia, ib] = await Promise.all([load(x), load(y)]);
      if (ia.width !== ib.width || ia.height !== ib.height) return 1;
      const data = (img: HTMLImageElement) => {
        const c = document.createElement("canvas");
        c.width = img.width; c.height = img.height;
        const ctx = c.getContext("2d")!;
        ctx.drawImage(img, 0, 0);
        return ctx.getImageData(0, 0, c.width, c.height).data;
      };
      const da = data(ia), db = data(ib);
      let diff = 0;
      for (let i = 0; i < da.length; i += 4) if (Math.abs(da[i] - db[i]) + Math.abs(da[i + 1] - db[i + 1]) + Math.abs(da[i + 2] - db[i + 2]) > 30) diff++;
      return diff / (da.length / 4);
    },
    [`data:image/png;base64,${a.toString("base64")}`, `data:image/png;base64,${b.toString("base64")}`],
  );
}

test("publish page, live site, custom domain, launch kit and offline export", async ({ page, browser, request }) => {
  await login(page, "9000000101");
  const id = await bizId(page);
  await page.goto(`/b/${id}/publish`);
  await expect(page.getByText("You're live!").first()).toBeVisible();
  await expect(page.getByTestId("live-url")).toContainText(`/s/${SLUG}`);
  await expect(page.getByTestId("share-whatsapp")).toContainText("Sharma's Bakery now has a website");

  // custom domain: DNS records → check → connected (MOCK_MODE DNS)
  await page.getByTestId("domain-input").fill("sharmabakery.in");
  await page.getByRole("button", { name: "Connect" }).click();
  await expect(page.getByTestId("dns-records")).toContainText("CNAME");
  await expect(page.getByTestId("dns-records")).toContainText("www");
  if (process.env.SHOT_DIR) await page.screenshot({ path: `${process.env.SHOT_DIR}/publish.png`, fullPage: true });
  await page.getByTestId("domain-verify").click();
  await expect(page.getByTestId("domain-status")).toContainText("Connected");
  await expect(page.getByTestId("live-url")).toContainText("www.sharmabakery.in");
  await expect(page.getByTestId("og-preview")).toHaveJSProperty("complete", true);

  // ---- the live site at /s/{slug} ----
  const errors: string[] = [];
  const live = await browser.newPage({ viewport: { width: 412, height: 915 } });
  live.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await live.goto(`/s/${SLUG}`);
  await expect(live.locator(".dk-s-hero h1")).toContainText(/fresh every morning/i);
  await expect(live.locator('link[rel="canonical"]')).toHaveAttribute("href", "https://www.sharmabakery.in");
  await expect(live.locator('meta[property="og:image"]')).toHaveAttribute("content", new RegExp(`/s/${SLUG}/og.png$`));
  expect(await live.locator('script[type="application/ld+json"]').textContent()).toContain('"@type":"Bakery"');
  await expect(live.locator(".dk-mode-editor")).toHaveCount(0);

  // the same site on its subdomain ({slug}.dukaan.localhost resolves to this machine) and its custom domain
  const sub = await browser.newPage();
  await sub.goto(`http://${SLUG}.dukaan.localhost:3001/`);
  await expect(sub.locator(".dk-s-hero h1")).toContainText(/fresh every morning/i);
  const viaDomain = await request.get("http://localhost:3001/", { headers: { Host: "www.sharmabakery.in" } });
  expect(await viaDomain.text()).toContain("dk-s-hero");
  expect((await request.get(`/s/not-a-site`)).status()).toBe(404);

  // ---- launch kit: QR poster PDF (A5) and share image (1200×630) ----
  const pdf = await request.get(`/s/${SLUG}/poster.pdf`);
  expect(pdf.status()).toBe(200);
  expect(pdf.headers()["content-type"]).toBe("application/pdf");
  const pdfBytes = await pdf.body();
  expect(pdfBytes.subarray(0, 5).toString()).toBe("%PDF-");
  const box = pdfBytes.toString("latin1").match(/\/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]/);
  expect(box, "PDF has a MediaBox").not.toBeNull();
  expect(Math.abs(Number(box![1]) - 419.5)).toBeLessThan(2); // A5 = 148 × 210 mm = 419.5 × 595.3 pt
  expect(Math.abs(Number(box![2]) - 595.3)).toBeLessThan(2);
  expect(pdfBytes.toString("latin1").match(/\/Type\s*\/Page\b/g)).toHaveLength(1);
  const png = await request.get(`/s/${SLUG}/og.png`);
  expect(png.headers()["content-type"]).toBe("image/png");
  const pngBytes = await png.body();
  expect([pngBytes.readUInt32BE(16), pngBytes.readUInt32BE(20)]).toEqual([1200, 630]);
  if (process.env.SHOT_DIR) {
    writeFileSync(join(process.env.SHOT_DIR, "poster.pdf"), pdfBytes);
    writeFileSync(join(process.env.SHOT_DIR, "og.png"), pngBytes);
  }

  // ---- export zip: unzip, open offline, compare with the live page ----
  const dl = page.waitForEvent("download");
  await page.getByTestId("export-zip").click();
  const zipPath = await (await dl).path();
  const zip = await JSZip.loadAsync(require("node:fs").readFileSync(zipPath));
  expect(Object.keys(zip.files)).toEqual(expect.arrayContaining(["index.html", "README.txt"]));
  expect(Object.keys(zip.files).some((f) => f.startsWith("img/"))).toBe(true);
  const dir = mkdtempSync(join(tmpdir(), "dukaan-export-"));
  for (const [name, f] of Object.entries(zip.files)) {
    if (f.dir) continue;
    mkdirSync(dirname(join(dir, name)), { recursive: true });
    writeFileSync(join(dir, name), await f.async("nodebuffer"));
  }
  const offline = await browser.newContext({ viewport: { width: 412, height: 915 } });
  await offline.route("**/*", (r) => (r.request().url().startsWith("file:") ? r.continue() : r.abort()));
  const off = await offline.newPage();
  await off.goto(pathToFileURL(join(dir, "index.html")).toString());
  await expect(off.locator(".dk-s-hero h1")).toContainText(/fresh every morning/i);
  const broken = await off.locator("img").evaluateAll((imgs) => (imgs as HTMLImageElement[]).filter((i) => !i.complete || i.naturalWidth === 0).length);
  expect(broken).toBe(0);
  expect(await off.locator("main").innerText()).toBe(await live.locator("main").innerText());

  // looks identical: same viewport, same pixels (fonts and images bundled in the zip)
  const settle = async (p: Page) => {
    await p.evaluate(() => document.fonts.ready);
    await p.waitForTimeout(300);
    return p.screenshot({ animations: "disabled" });
  };
  const liveNet = await browser.newPage({ viewport: { width: 412, height: 915 } });
  await liveNet.goto(`/s/${SLUG}`);
  const diff = await pixelDiff(page, await settle(liveNet), await settle(off));
  expect(diff).toBeLessThan(0.01);
  if (process.env.SHOT_DIR) await off.screenshot({ path: `${process.env.SHOT_DIR}/export-offline.png` });
  expect(errors).toEqual([]);
});
