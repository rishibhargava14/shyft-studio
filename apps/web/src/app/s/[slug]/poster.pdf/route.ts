import { BrowserUnavailable } from "@/lib/browser";
import { fetchPublicSite, posterPdf } from "@/lib/launch";

export const dynamic = "force-dynamic";

/** Printable A5 QR poster in the site's theme. */
export async function GET(_req: Request, { params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const site = await fetchPublicSite(slug).catch(() => null);
  if (!site) return new Response("Not found", { status: 404 });
  try {
    const pdf = await posterPdf(site);
    return new Response(new Uint8Array(pdf), {
      headers: {
        "Content-Type": "application/pdf",
        "Content-Disposition": `inline; filename="${site.slug}-qr-poster.pdf"`,
        "Cache-Control": "public, max-age=300",
      },
    });
  } catch (e) {
    return new Response(e instanceof BrowserUnavailable ? e.message : "Could not make the poster", { status: 503 });
  }
}
