import { BrowserUnavailable } from "@/lib/browser";
import { fetchPublicSite, ogPng } from "@/lib/launch";

export const dynamic = "force-dynamic";

/** The social share image (1200×630) shown when the link is sent on WhatsApp, Facebook, X… */
export async function GET(_req: Request, { params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const site = await fetchPublicSite(slug).catch(() => null);
  if (!site) return new Response("Not found", { status: 404 });
  try {
    const png = await ogPng(site);
    return new Response(new Uint8Array(png), { headers: { "Content-Type": "image/png", "Cache-Control": "public, max-age=3600" } });
  } catch (e) {
    return new Response(e instanceof BrowserUnavailable ? e.message : "Could not make the image", { status: 503 });
  }
}
