import type { Spec } from "@dukaan/site-kit";
import { SERVER_API_URL } from "@/lib/config";
import { buildExportZip } from "@/lib/export-site";
import { htmlMessage } from "@/lib/render-site";

export const dynamic = "force-dynamic";

/** "Download my website": a zip of static HTML/CSS/images/fonts that works offline and on any host. */
export async function GET(req: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const url = new URL(req.url);
  const qs = `token=${encodeURIComponent(url.searchParams.get("token") ?? "")}`;
  const base = `${SERVER_API_URL}/businesses/${encodeURIComponent(id)}`;
  const [site, pub] = await Promise.all([
    fetch(`${base}/site?${qs}`, { cache: "no-store" }),
    fetch(`${base}/publication?${qs}`, { cache: "no-store" }),
  ]);
  if (!site.ok) return htmlMessage(site.status, site.status === 404 ? "No website yet" : "Please log in again");
  const { spec } = (await site.json()) as { spec: Spec };
  const p = pub.ok ? ((await pub.json()) as { slug?: string; url?: string; published?: boolean }) : {};
  const zip = await buildExportZip(spec, { origin: url.origin, slug: p.slug, url: p.published ? p.url : null });
  const name = (p.slug ?? "my-website").replace(/[^a-z0-9-]/gi, "");
  return new Response(new Uint8Array(zip), {
    headers: {
      "Content-Type": "application/zip",
      "Content-Disposition": `attachment; filename="${name}-website.zip"`,
      "Cache-Control": "no-store",
    },
  });
}
