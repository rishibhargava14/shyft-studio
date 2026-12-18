import { SECTIONS } from "./sections";
import type { Banner, RenderOptions, SectionSpec, Spec, ThemeSpec } from "./types";

const OUTSIDE_MAIN = new Set(["whatsapp_float_button", "sticky_call_bar", "footer"]);

export function themeVars(theme: ThemeSpec): Record<string, string> {
  const vars: Record<string, string> = {};
  for (const [k, v] of Object.entries(theme.palette)) vars[`--dk-${k.replace(/_/g, "-")}`] = v;
  vars["--dk-radius"] = theme.radius;
  vars["--dk-font-heading"] = `${theme.fonts.heading}, 'Noto Sans Devanagari', system-ui, sans-serif`;
  vars["--dk-font-body"] = `${theme.fonts.body}, 'Noto Sans Devanagari', system-ui, sans-serif`;
  return vars;
}

export function fontsHref(theme: ThemeSpec, language: string): string | null {
  const fams = [theme.fonts.google, language === "hi" ? "family=Noto+Sans+Devanagari:wght@400;600;700" : null].filter(Boolean);
  return fams.length ? `https://fonts.googleapis.com/css2?${fams.join("&")}&display=swap` : null;
}

/** A tiny SVG favicon: the business initial on the brand colour (no extra request, no 404). */
export function faviconDataUri(spec: Spec): string {
  const p = spec.theme.palette;
  const initial = Array.from(spec.business_name.trim())[0]?.toUpperCase() ?? "•";
  const letter = initial.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="${p.primary}"/><text x="32" y="44" font-family="system-ui,sans-serif" font-size="36" font-weight="700" text-anchor="middle" fill="${p.on_primary}">${letter}</text></svg>`;
  return `data:image/svg+xml,${encodeURIComponent(svg)}`;
}

function SectionView({ s, opts }: { s: SectionSpec; opts: RenderOptions }) {
  const C = SECTIONS[s.type];
  if (!C) return null;
  if (s.hidden && opts.mode === "published") return null;
  const inner = <C p={s.props as any} variant={s.variant} mode={opts.mode} />;
  if (s.type === "whatsapp_float_button" || s.type === "sticky_call_bar") return inner;
  const Tag = s.type === "footer" ? "div" : "section";
  return (
    <Tag
      id={s.type === "footer" ? undefined : s.id}
      className={`dk-section dk-s-${s.type} ${s.hidden ? "is-hidden" : ""} ${opts.selectedSection === s.id ? "is-selected" : ""}`.trim()}
      data-section-id={s.id}
      data-section-type={s.type}
      aria-label={s.type === "hero" ? undefined : undefined}
    >
      {inner}
    </Tag>
  );
}

export function BannerView({ banner }: { banner: Banner }) {
  if (!banner) return null;
  return (
    <div className={`dk-banner dk-banner--${banner.tone ?? "info"}`} role="status">
      {banner.text}
    </div>
  );
}

/** Renders one page of a SiteSpec. Server-rendered; interactivity comes from runtime.js. */
export function SiteRenderer({ spec, opts, pageSlug = "/" }: { spec: Spec; opts: RenderOptions; pageSlug?: string }) {
  const page = spec.pages.find((p) => p.slug === pageSlug) ?? spec.pages[0];
  const sections = page.sections;
  const inMain = sections.filter((s) => !OUTSIDE_MAIN.has(s.type));
  const outside = sections.filter((s) => OUTSIDE_MAIN.has(s.type));
  const hasSticky = sections.some((s) => s.type === "sticky_call_bar" && !(s.hidden && opts.mode === "published"));
  const config = { api: opts.apiUrl ?? spec.api_url ?? "", slug: opts.slug ?? "", mode: opts.mode };
  return (
    <div
      className={`dk-site dk-theme-${spec.theme.family} dk-density-${spec.theme.density} ${hasSticky ? "has-sticky" : ""} dk-mode-${opts.mode}`}
      style={themeVars(spec.theme) as React.CSSProperties}
      lang={spec.language}
    >
      <a className="dk-skip" href="#dk-main">
        {spec.business_name}
      </a>
      <BannerView banner={opts.banner ?? spec.banner ?? null} />
      <main id="dk-main">
        {inMain.map((s) => (
          <SectionView key={s.id} s={s} opts={opts} />
        ))}
      </main>
      {outside
        .sort((a, b) => (a.type === "footer" ? -1 : b.type === "footer" ? 1 : 0))
        .map((s) => (
          <SectionView key={s.id} s={s} opts={opts} />
        ))}
      <script type="application/json" id="dk-config" dangerouslySetInnerHTML={{ __html: safeJson(config) }} />
    </div>
  );
}

/** JSON for <script> tags: escape characters that could close the tag or start a comment. */
export function safeJson(v: unknown): string {
  return JSON.stringify(v).replace(/</g, "\\u003c").replace(/>/g, "\\u003e").replace(/&/g, "\\u0026").replace(/\u2028/g, "\\u2028").replace(/\u2029/g, "\\u2029");
}
