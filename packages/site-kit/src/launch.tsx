/**
 * Launch kit: the printable QR poster (A5) and the social share card (1200×630), in the site's own theme.
 * Plain components; the web app renders them to HTML and prints/screenshots them with a headless browser.
 */
import { fontsHref, themeVars } from "./SiteRenderer";
import { textOf } from "./text";
import type { HeroProps, Spec } from "./types";

export type LaunchInfo = {
  url: string;
  /** Short display form of the URL ("sharmas-bakery.dukaan.site"). */
  displayUrl: string;
  scanLine: string;
  tagline?: string | null;
  qrSvg: string;
  heroImage?: string | null;
};

function hero(spec: Spec): HeroProps | null {
  const s = spec.pages.flatMap((p) => p.sections).find((x) => x.type === "hero");
  return (s?.props as HeroProps) ?? null;
}

const base = (spec: Spec): React.CSSProperties =>
  ({
    ...themeVars(spec.theme),
    margin: 0,
    background: "var(--dk-bg)",
    color: "var(--dk-text)",
    fontFamily: "var(--dk-font-body)",
  }) as React.CSSProperties;

export function PosterPage({ spec, info }: { spec: Spec; info: LaunchInfo }) {
  const h = hero(spec);
  const eyebrow = textOf(h?.eyebrow, "published");
  const phone = spec.pages
    .flatMap((p) => p.sections)
    .find((s) => s.type === "footer")?.props as { phone?: unknown } | undefined;
  const phoneText = typeof phone?.phone === "string" ? phone.phone : null;
  return (
    <div className="poster" style={base(spec)}>
      <div className="poster-top">
        {eyebrow && <p className="poster-eyebrow">{eyebrow}</p>}
        <h1 className="poster-name">{spec.business_name}</h1>
        {info.tagline && <p className="poster-tagline">{info.tagline}</p>}
      </div>
      <div className="poster-mid">
        <div className="poster-qr" dangerouslySetInnerHTML={{ __html: info.qrSvg }} />
        <p className="poster-scan">{info.scanLine}</p>
        <p className="poster-url">{info.displayUrl}</p>
      </div>
      <div className="poster-bottom">
        <span>{spec.primary_cta.label}</span>
        {phoneText && <span>☎ {phoneText}</span>}
      </div>
    </div>
  );
}

export const POSTER_CSS = `
@page { size: A5; margin: 0; }
html, body { margin: 0; padding: 0; }
.poster { width: 148mm; height: 210mm; box-sizing: border-box; display: flex; flex-direction: column; overflow: hidden; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.poster-top { background: var(--dk-primary); color: var(--dk-on-primary); padding: 14mm 12mm 10mm; text-align: center; }
.poster-eyebrow { margin: 0 0 3mm; font-size: 11pt; letter-spacing: .08em; text-transform: uppercase; opacity: .9; }
.poster-name { margin: 0; font-family: var(--dk-font-heading); font-size: 30pt; line-height: 1.1; }
.poster-tagline { margin: 4mm 0 0; font-size: 13pt; line-height: 1.35; }
.poster-mid { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 8mm 12mm; text-align: center; }
.poster-qr { width: 78mm; height: 78mm; background: #fff; border-radius: var(--dk-radius); padding: 4mm; box-shadow: 0 0 0 1.2mm var(--dk-accent); }
.poster-qr svg { width: 100%; height: 100%; display: block; }
.poster-scan { margin: 8mm 0 2mm; font-family: var(--dk-font-heading); font-size: 20pt; font-weight: 700; line-height: 1.2; }
.poster-url { margin: 0; font-size: 12pt; color: var(--dk-muted); word-break: break-all; }
.poster-bottom { display: flex; justify-content: center; gap: 8mm; flex-wrap: wrap; padding: 6mm 12mm 10mm; font-size: 13pt; font-weight: 600; border-top: .6mm solid var(--dk-border); }
`;

export function OgCard({ spec, info }: { spec: Spec; info: LaunchInfo }) {
  const h = hero(spec);
  const eyebrow = textOf(h?.eyebrow, "published");
  const rating = h?.rating;
  const img = info.heroImage;
  return (
    <div className="og" style={base(spec)}>
      {img && <div className="og-photo" style={{ backgroundImage: `url("${img}")` }} />}
      <div className={`og-text ${img ? "" : "og-text-full"}`}>
        {eyebrow && <p className="og-eyebrow">{eyebrow}</p>}
        <h1 className="og-name">{spec.business_name}</h1>
        {rating && (
<p className="og-rating">★ {rating.label}</p>
        )}
        <p className="og-cta">{spec.primary_cta.label}</p>
        <p className="og-url">{info.displayUrl}</p>
      </div>
    </div>
  );
}

export const OG_CSS = `
html, body { margin: 0; padding: 0; }
.og { width: 1200px; height: 630px; display: flex; overflow: hidden; }
.og-photo { width: 540px; height: 630px; background-size: cover; background-position: center; flex: none; }
.og-text { flex: 1; display: flex; flex-direction: column; justify-content: center; padding: 56px 64px; background: var(--dk-surface); }
.og-text-full { background: var(--dk-primary); color: var(--dk-on-primary); align-items: flex-start; }
.og-eyebrow { margin: 0 0 16px; font-size: 26px; letter-spacing: .06em; text-transform: uppercase; opacity: .8; }
.og-name { margin: 0; font-family: var(--dk-font-heading); font-size: 76px; line-height: 1.05; }
.og-rating { margin: 22px 0 0; font-size: 30px; font-weight: 600; }
.og-cta { display: inline-block; align-self: flex-start; margin: 34px 0 0; padding: 14px 28px; border-radius: 999px; background: var(--dk-primary); color: var(--dk-on-primary); font-size: 30px; font-weight: 700; }
.og-text-full .og-cta { background: var(--dk-on-primary); color: var(--dk-primary); }
.og-url { margin: 22px 0 0; font-size: 24px; opacity: .75; }
`;

/** A complete HTML document for one launch asset (fonts load normally: the browser waits for them before printing). */
export function launchDocument(spec: Spec, body: string, css: string): string {
  const fonts = fontsHref(spec.theme, spec.language);
  return `<!DOCTYPE html><html lang="${spec.language}"><head><meta charset="utf-8">${
    fonts ? `<link rel="stylesheet" href="${fonts.replace(/"/g, "&quot;")}">` : ""
  }<style>${css}</style></head><body>${body}</body></html>`;
}
