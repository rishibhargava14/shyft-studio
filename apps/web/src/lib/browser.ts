/**
 * Headless Chromium (playwright-core) for the launch kit: poster PDF and share image. One browser per server
 * process, one page per job. Loaded by Node at runtime so it never enters the Next.js bundle.
 */
type Browser = { newPage: (o?: object) => Promise<any>; close: () => Promise<void> };
let browserP: Promise<Browser> | null = null;

export class BrowserUnavailable extends Error {}

async function browser(): Promise<Browser> {
  if (!browserP) {
    browserP = (async () => {
      const pw = await import(/* webpackIgnore: true */ "playwright-core");
      const chromium = pw.chromium ?? pw.default.chromium;
      return chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
    })().catch((e: unknown) => {
      browserP = null;
      throw new BrowserUnavailable(
        `Headless Chromium is not available (${(e as Error).message?.split("\n")[0]}). Run: pnpm --filter web exec playwright install chromium`,
      );
    });
  }
  return browserP;
}

async function withPage<T>(html: string, viewport: { width: number; height: number }, fn: (page: any) => Promise<T>): Promise<T> {
  const page = await (await browser()).newPage({ viewport, deviceScaleFactor: 1 });
  try {
    await page.setContent(html, { waitUntil: "load", timeout: 20_000 });
    // web fonts: wait for them, but never hang on a slow or offline font server
    await Promise.race([page.evaluate(() => document.fonts.ready.then(() => true)), new Promise((r) => setTimeout(r, 4000))]);
    return await fn(page);
  } finally {
    await page.close();
  }
}

export function htmlToPdf(html: string): Promise<Buffer> {
  return withPage(html, { width: 560, height: 794 }, (page) => page.pdf({ preferCSSPageSize: true, printBackground: true }));
}

export function htmlToPng(html: string, width: number, height: number): Promise<Buffer> {
  return withPage(html, { width, height }, (page) => page.screenshot({ type: "png", clip: { x: 0, y: 0, width, height } }));
}
