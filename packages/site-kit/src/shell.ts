import { faviconDataUri, fontsHref, safeJson } from "./SiteRenderer";
import type { RenderOptions, Spec } from "./types";

function esc(s: string): string {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

export type DocAssets = {
  css: string;
  runtime: string;
  canonical?: string;
  imageMap?: (src: string) => string;
  /** Override the web-font stylesheet (the offline export points at bundled fonts; null = system fonts). */
  fontsHref?: string | null;
};

/**
 * Wrap a rendered site body into a complete, standalone HTML document (head, SEO, JSON-LD, inlined CSS and
 * runtime). Kept free of react-dom/server so Next.js route handlers can use it; see document.tsx for Node.
 */
export function wrapDocument(spec: Spec, opts: RenderOptions, body: string, assets: DocAssets): string {
  const fonts = assets.fontsHref !== undefined ? assets.fontsHref : fontsHref(spec.theme, spec.language);
  const remoteFonts = !!fonts && /^https?:/.test(fonts);
  const og = spec.seo.og_image ? (assets.imageMap ? assets.imageMap(spec.seo.og_image) : spec.seo.og_image) : null;
  const head = [
    `<meta charset="utf-8">`,
    `<meta name="viewport" content="width=device-width, initial-scale=1">`,
    `<title>${esc(spec.seo.title)}</title>`,
    `<meta name="description" content="${esc(spec.seo.description)}">`,
    `<meta name="theme-color" content="${esc(spec.theme.palette.primary ?? "#333")}">`,
    `<link rel="icon" href="${esc(faviconDataUri(spec))}">`,
    `<meta property="og:title" content="${esc(spec.seo.title)}">`,
    `<meta property="og:description" content="${esc(spec.seo.description)}">`,
    `<meta property="og:type" content="website">`,
    og ? `<meta property="og:image" content="${esc(og)}">` : "",
    assets.canonical ? `<link rel="canonical" href="${esc(assets.canonical)}">` : "",
    // Brand fonts are requested by runtime.js after the load event, so first paint never waits on them.
    fonts && remoteFonts ? `<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>` : "",
    fonts ? `<noscript><link rel="stylesheet" href="${esc(fonts)}"></noscript>` : "",
    `<style>${assets.css}</style>`,
    `<script type="application/ld+json">${safeJson(spec.seo.jsonld)}</script>`,
  ].join("\n");
  return `<!DOCTYPE html>\n<html lang="${spec.language}"${fonts ? ` data-dk-fonts="${esc(fonts)}"` : ""}>\n<head>\n${head}\n</head>\n<body>\n${body}\n<script>${assets.runtime}</script>\n</body>\n</html>\n`;
}

/** Rewrite every image URL (used by export to point at bundled files). */
export function mapImages(spec: Spec, fn?: (src: string) => string): Spec {
  if (!fn) return spec;
  const walk = (v: any): any => {
    if (Array.isArray(v)) return v.map(walk);
    if (v && typeof v === "object") {
      const out: any = {};
      for (const [k, x] of Object.entries(v)) {
        if (k === "src" && typeof x === "string") out[k] = fn(x);
        else if (k === "srcset" && typeof x === "string")
          out[k] = x
            .split(",")
            .map((part) => {
              const [u, w] = part.trim().split(/\s+/);
              return `${fn(u)} ${w ?? ""}`.trim();
            })
            .join(", ");
        else out[k] = walk(x);
      }
      return out;
    }
    return v;
  };
  return { ...spec, pages: walk(spec.pages) };
}

export function collectImageUrls(spec: Spec): string[] {
  const urls = new Set<string>();
  const walk = (v: any) => {
    if (Array.isArray(v)) v.forEach(walk);
    else if (v && typeof v === "object") {
      for (const [k, x] of Object.entries(v)) {
        if (k === "src" && typeof x === "string") urls.add(x);
        else if (k === "srcset" && typeof x === "string") x.split(",").forEach((p) => urls.add(p.trim().split(/\s+/)[0]));
        else walk(x);
      }
    }
  };
  walk(spec.pages);
  if (spec.seo.og_image) urls.add(spec.seo.og_image);
  return [...urls];
}
