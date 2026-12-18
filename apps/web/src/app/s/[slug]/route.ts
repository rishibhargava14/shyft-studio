import { fetchPublicSite } from "@/lib/launch";
import { htmlMessage, renderSiteDocument } from "@/lib/render-site";

export const dynamic = "force-dynamic";

/** A published website: plain HTML + inline CSS + runtime.js (served at /s/{slug}, {slug}.BASE_DOMAIN or a custom domain). */
export async function GET(_req: Request, { params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  let site;
  try {
    site = await fetchPublicSite(slug);
  } catch {
    return htmlMessage(503, "This website is taking a break", "Please try again in a minute.");
  }
  if (!site) return htmlMessage(404, "This website isn't live yet", "If it's yours, open Dukaan Sites and tap Publish.");
  const html = await renderSiteDocument(site.spec, { mode: "published", slug: site.slug, apiUrl: site.spec.api_url }, { canonical: site.url });
  return new Response(html, {
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      // short shared cache: edits go live within a minute, without hammering the API
      "Cache-Control": "public, max-age=0, s-maxage=60, stale-while-revalidate=600",
    },
  });
}
