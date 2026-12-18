/** Writes a standalone static demo site (index.html + images) for each theme family.
 *  Usage: tsx scripts/build-demo.tsx <outDir> */
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { renderDocument } from "../src/document";
import { DEMO_THEMES, demoSpec } from "../src/fixtures";

const here = dirname(fileURLToPath(import.meta.url));
const out = resolve(process.argv[2] ?? join(here, "..", "dist-demo"));
const css = readFileSync(join(here, "..", "src", "site-kit.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/\s*\n\s*/g, "\n");
const runtime = readFileSync(join(here, "..", "src", "runtime.js"), "utf8");
const images = join(here, "..", "..", "..", "apps", "web", "public", "demo");
const HERO: Record<string, string> = { "warm-artisan": "photo-left", "clean-modern": "split-card", "bold-local": "full-bleed", "calm-premium": "split-card" };

for (const family of Object.keys(DEMO_THEMES) as (keyof typeof DEMO_THEMES)[]) {
  const dir = join(out, family);
  mkdirSync(join(dir, "img"), { recursive: true });
  const spec = demoSpec(family, HERO[family]);
  const html = renderDocument(spec, { mode: "published" }, { css, runtime, canonical: `https://demo.dukaan.site/${family}/`, imageMap: (s) => s.replace(/\/demo\//g, "img/") });
  writeFileSync(join(dir, "index.html"), html);
  if (existsSync(images)) for (const f of readdirSync(images)) copyFileSync(join(images, f), join(dir, "img", f));
  console.log(`${family}: ${join(dir, "index.html")} (${(Buffer.byteLength(html) / 1024).toFixed(1)} KB)`);
}
