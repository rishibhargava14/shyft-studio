import type { Spec } from "@dukaan/site-kit";
import { type LaunchInfo, OG_CSS, OgCard, POSTER_CSS, PosterPage, launchDocument } from "@dukaan/site-kit/launch";
import { mkdirSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import { htmlToPdf, htmlToPng } from "./browser";
import { SERVER_API_URL } from "./config";
import { renderStatic } from "./render-site";

export type PublicSite = {
  slug: string;
  version: number;
  url: string;
  spec: Spec;
  share: { whatsapp: string; instagram_bio: string; scan_line: string };
  hero_image: string | null;
  tagline: string | null;
};

/** null = not published (404); throws on other errors. */
export async function fetchPublicSite(slug: string): Promise<PublicSite | null> {
  const res = await fetch(`${SERVER_API_URL}/public/sites/${encodeURIComponent(slug)}`, { cache: "no-store" });
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`API ${res.status}`);
  return (await res.json()) as PublicSite;
}

async function info(site: PublicSite): Promise<LaunchInfo> {
  const qr = await fetch(`${SERVER_API_URL}/public/sites/${encodeURIComponent(site.slug)}/qr.svg`, { cache: "no-store" });
  const qrSvg = (await qr.text()).replace(/<\?xml[^>]*>/, "");
  return {
    url: site.url,
    displayUrl: site.url.replace(/^https?:\/\//, ""),
    scanLine: site.share.scan_line,
    tagline: site.tagline,
    qrSvg,
    heroImage: site.hero_image,
  };
}

const CACHE_DIR = join(process.cwd(), ".launch-cache");

/** Launch assets are pure functions of (slug, published version, URL): cache them on disk. */
async function cached(key: string, make: () => Promise<Buffer>): Promise<Buffer> {
  const file = join(CACHE_DIR, key.replace(/[^a-z0-9.-]/gi, "_"));
  if (existsSync(file)) return readFileSync(file);
  const buf = await make();
  mkdirSync(CACHE_DIR, { recursive: true });
  writeFileSync(file, buf);
  return buf;
}

const keyOf = (site: PublicSite, kind: string) => `${site.slug}-v${site.version}-${Buffer.from(site.url).toString("hex").slice(0, 24)}-${kind}`;

export async function posterPdf(site: PublicSite): Promise<Buffer> {
  return cached(keyOf(site, "poster.pdf"), async () => {
    const body = await renderStatic(<PosterPage spec={site.spec} info={await info(site)} />);
    return htmlToPdf(launchDocument(site.spec, body, POSTER_CSS));
  });
}

export async function ogPng(site: PublicSite): Promise<Buffer> {
  return cached(keyOf(site, "og.png"), async () => {
    const body = await renderStatic(<OgCard spec={site.spec} info={await info(site)} />);
    return htmlToPng(launchDocument(site.spec, body, OG_CSS), 1200, 630);
  });
}
