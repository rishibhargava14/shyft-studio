import { type Spec, fontsHref } from "@dukaan/site-kit";
import { collectImageUrls } from "@dukaan/site-kit/shell";
import JSZip from "jszip";
import { renderSiteDocument } from "./render-site";

// Google Fonts serves woff2 only to modern browsers
const FONT_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36";

async function bytes(url: string): Promise<ArrayBuffer | null> {
  try {
    const r = await fetch(url, { cache: "no-store", headers: { "User-Agent": FONT_UA } });
    return r.ok ? await r.arrayBuffer() : null;
  } catch {
    return null;
  }
}

/** Download the site's web fonts into the zip; null if the font server can't be reached (then system fonts). */
async function bundleFonts(zip: JSZip, href: string | null): Promise<string | null | undefined> {
  if (!href) return null;
  const css = await bytes(href);
  if (!css) return undefined; // keep the online stylesheet: it still works whenever the visitor is online
  let text = new TextDecoder().decode(css);
  const urls = [...new Set([...text.matchAll(/url\((https:[^)]+)\)/g)].map((m) => m[1]))];
  let i = 0;
  for (const u of urls) {
    const data = await bytes(u);
    if (!data) return undefined;
    const name = `f${i++}.${u.split(".").pop()?.split("?")[0] ?? "woff2"}`;
    zip.file(`fonts/${name}`, data);
    text = text.split(u).join(name);
  }
  zip.file("fonts/fonts.css", text);
  return "fonts/fonts.css";
}

const README = (name: string, url: string | null) => `${name} — your website, ready to host anywhere
${"=".repeat(Math.min(60, name.length + 40))}

Open index.html in any browser to see it — it works offline.

To put it online yourself, upload this folder (index.html, img/ and fonts/) to any static host,
for example Netlify Drop, Cloudflare Pages, GitHub Pages or your own web server. Nothing else is needed.
${url ? `\nYour live site: ${url}\n` : ""}
Forms and the booking widget keep sending to your Dukaan inbox while your account is active.
`;

/** "Download my website": one static, self-contained folder rendered by site-kit (same HTML as the live site). */
export async function buildExportZip(spec: Spec, opts: { origin: string; slug?: string; url?: string | null }): Promise<Buffer> {
  const zip = new JSZip();
  const map = new Map<string, string>();
  let n = 0;
  for (const u of collectImageUrls(spec)) {
    const abs = new URL(u, opts.origin).toString();
    const data = await bytes(abs);
    if (!data) continue;
    const base = (abs.split("?")[0].split("/").pop() || "image").replace(/[^a-zA-Z0-9._-]/g, "_");
    const name = `img/${String(++n).padStart(2, "0")}-${base}`;
    zip.file(name, data);
    map.set(u, name);
  }
  const fonts = await bundleFonts(zip, fontsHref(spec.theme, spec.language));
  const html = await renderSiteDocument(
    spec,
    { mode: "published", slug: opts.slug, apiUrl: spec.api_url },
    { imageMap: (src) => map.get(src) ?? src, canonical: opts.url ?? undefined, ...(fonts !== undefined ? { fontsHref: fonts } : {}) },
  );
  zip.file("index.html", html);
  zip.file("README.txt", README(spec.business_name, opts.url ?? null));
  return zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" });
}
