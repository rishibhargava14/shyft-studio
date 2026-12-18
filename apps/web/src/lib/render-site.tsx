import { SiteRenderer, type RenderOptions, type Spec } from "@dukaan/site-kit";
import { type DocAssets, mapImages, wrapDocument } from "@dukaan/site-kit/shell";
import { siteKitAssets } from "./sitekit-assets";

type StaticRender = (el: React.ReactElement) => string;
let render: StaticRender | null = null;

/** react-dom/server, loaded by Node at runtime (Next.js forbids bundling it into route handlers). */
export async function renderStatic(el: React.ReactElement): Promise<string> {
  if (!render) {
    const mod = await import(/* webpackIgnore: true */ "react-dom/server");
    render = (mod.renderToStaticMarkup ?? mod.default.renderToStaticMarkup) as StaticRender;
  }
  return render(el);
}

/** Server-render a SiteSpec to a complete HTML document (no hydration; runtime.js adds the interactivity). */
export async function renderSiteDocument(spec: Spec, opts: RenderOptions, extra: Partial<DocAssets> = {}): Promise<string> {
  const assets = { ...siteKitAssets(), ...extra };
  const body = await renderStatic(<SiteRenderer spec={mapImages(spec, assets.imageMap)} opts={opts} />);
  return wrapDocument(spec, opts, body, assets);
}

export const htmlMessage = (status: number, title: string, body = "") =>
  new Response(
    `<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${title}</title></head>` +
      `<body style="font-family:system-ui,sans-serif;display:grid;place-items:center;min-height:90vh;margin:0;padding:24px;text-align:center;color:#292524">` +
      `<div><h1 style="font-size:1.4rem">${title}</h1><p style="color:#57534e">${body}</p></div></body></html>`,
    { status, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" } },
  );
