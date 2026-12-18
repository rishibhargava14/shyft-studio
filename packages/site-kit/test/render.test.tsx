import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { SiteRenderer } from "../src/SiteRenderer";
import { contrastRatio } from "../src/contrast";
import { renderDocument } from "../src/document";
import { DEMO_THEMES, demoSpec, galleryVariants } from "../src/fixtures";
import { SECTIONS } from "../src/sections";
import type { Spec } from "../src/types";

const render = (spec: Spec, mode: "editor" | "published" = "published") =>
  renderToStaticMarkup(<SiteRenderer spec={spec} opts={{ mode, slug: "demo", apiUrl: "http://api" }} />);

function strings(v: unknown, out: string[] = []): string[] {
  if (typeof v === "string") out.push(v);
  else if (typeof v === "number") out.push(String(v));
  else if (Array.isArray(v)) v.forEach((x) => strings(x, out));
  else if (v && typeof v === "object") Object.values(v).forEach((x) => strings(x, out));
  return out;
}

function textContent(html: string): string {
  return html
    .replace(/<script[\s\S]*?<\/script>/g, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&#x27;|&#39;/g, "'")
    .replace(/&quot;/g, '"');
}

describe("site-kit", () => {
  it("has a component for all 16 section types", () => {
    expect(Object.keys(SECTIONS).sort()).toEqual(
      ["about_story", "contact_cta", "faq", "footer", "gallery", "hero", "hours_location_map", "menu_list", "offerings_grid", "owner_quote", "price_table", "reviews", "service_area", "services_with_booking", "sticky_call_bar", "whatsapp_float_button"].sort(),
    );
  });

  it("renders every section x variant x theme", () => {
    for (const family of Object.keys(DEMO_THEMES) as (keyof typeof DEMO_THEMES)[]) {
      for (const g of galleryVariants()) {
        const spec = { ...demoSpec(family), pages: [{ slug: "/", title: "x", sections: [g.section] }] };
        const html = render(spec);
        expect(html).toContain(`dk-theme-${family}`);
        expect(html.length).toBeGreaterThan(100);
      }
    }
  });

  it("contains no hard-coded copy: all visible text comes from props", () => {
    for (const hero of ["photo-left", "full-bleed", "split-card"]) {
      const spec = demoSpec("warm-artisan", hero);
      let text = textContent(render(spec, "published"));
      const known = strings(spec.pages[0].sections.map((s) => s.props)).concat([spec.business_name]);
      for (const s of known.sort((a, b) => b.length - a.length)) text = text.split(s).join(" ");
      expect(text.replace(/[\s·“”"'.,:–—\-]+/g, "")).toBe("");
    }
  });

  it("renders placeholders highlighted in the editor and as fallbacks when published", () => {
    const spec = demoSpec();
    const editor = render(spec, "editor");
    const pub = render(spec, "published");
    expect(editor).toContain('class="dk-row-price dk-ph"');
    expect(editor).toContain("Add a price");
    expect(pub).toContain("Ask at the counter");
    expect(pub).not.toContain("Add a price");
    expect(pub).not.toMatch(/lorem ipsum/i);
  });

  it("escapes any HTML that sneaks into props", () => {
    const spec = demoSpec();
    (spec.pages[0].sections[0].props as any).headline = '<img src=x onerror="alert(1)">';
    const html = render(spec);
    expect(html).not.toContain("<img src=x");
    expect(html).toContain("&lt;img src=x");
  });

  it("omits hidden sections when published but shows them dimmed in the editor", () => {
    const spec = demoSpec();
    spec.pages[0].sections.find((s) => s.type === "faq")!.hidden = true;
    expect(render(spec, "published")).not.toContain('data-section-type="faq"');
    expect(render(spec, "editor")).toContain("is-hidden");
  });

  it("demo palettes meet WCAG AA for text pairs", () => {
    for (const t of Object.values(DEMO_THEMES)) {
      const p = t.palette;
      for (const [fg, bg] of [["text", "bg"], ["muted", "bg"], ["on_primary", "primary"], ["primary_text", "bg"], ["on_accent", "accent"], ["text_on_soft", "primary_soft"], ["on_dark", "dark"]]) {
        expect(contrastRatio(p[fg], p[bg]), `${t.family} ${fg}/${bg}`).toBeGreaterThanOrEqual(4.5);
      }
    }
  });

  it("renders a standalone document with JSON-LD and inlined assets", () => {
    const html = renderDocument(demoSpec(), { mode: "published" }, { css: ".dk-site{}", runtime: "/*rt*/", imageMap: (s) => s.replace("/demo/", "assets/") });
    expect(html.startsWith("<!DOCTYPE html>")).toBe(true);
    expect(html).toContain('<script type="application/ld+json">{"@context":"https://schema.org"');
    expect(html).toContain('src="assets/storefront-960.webp"');
    expect(html).toContain("/*rt*/");
  });
});

describe("launch kit", () => {
  it("renders the poster and share card in the site's theme, with the QR and scan line", async () => {
    const { PosterPage, OgCard, launchDocument, POSTER_CSS, OG_CSS } = await import("../src/launch");
    const spec = demoSpec("warm-artisan", "photo-left");
    const info = { url: "https://x.example/s/demo", displayUrl: "x.example/s/demo", scanLine: "Scan to see our menu",
      tagline: "Fresh every morning", qrSvg: '<svg id="qr"></svg>', heroImage: "/demo/cake-960.webp" };
    const poster = renderToStaticMarkup(<PosterPage spec={spec} info={info} />);
    expect(poster).toContain(spec.business_name);
    expect(poster).toContain('<svg id="qr"></svg>');
    expect(poster).toContain("Scan to see our menu");
    expect(poster).toContain("--dk-primary:" + spec.theme.palette.primary);
    const doc = launchDocument(spec, poster, POSTER_CSS);
    expect(doc).toContain("@page { size: A5");
    const og = renderToStaticMarkup(<OgCard spec={spec} info={info} />);
    expect(og).toContain("og-photo");
    expect(og).toContain(spec.primary_cta.label);
    expect(renderToStaticMarkup(<OgCard spec={spec} info={{ ...info, heroImage: null }} />)).toContain("og-text-full");
    expect(OG_CSS).toContain("1200px");
  });
});
