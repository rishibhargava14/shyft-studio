import type { Spec } from "@dukaan/site-kit";
import { SERVER_API_URL } from "@/lib/config";
import { renderSiteDocument } from "@/lib/render-site";

export const dynamic = "force-dynamic";

const message = (status: number, text: string) =>
  new Response(`<!DOCTYPE html><meta charset="utf-8"><p style="font-family:system-ui;padding:24px">${text}</p>`, {
    status,
    headers: { "Content-Type": "text/html; charset=utf-8" },
  });

/** The owner's preview (iframe): a plain HTML document, identical to the live site apart from editor affordances. */
export async function GET(req: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const url = new URL(req.url);
  const qs = new URLSearchParams({ token: url.searchParams.get("token") ?? "" });
  const v = url.searchParams.get("v");
  if (v) qs.set("version", v);
  const res = await fetch(`${SERVER_API_URL}/businesses/${encodeURIComponent(id)}/site?${qs}`, { cache: "no-store" });
  if (!res.ok) return message(res.status, res.status === 404 ? "No website yet." : "Could not load the preview.");
  const { spec } = (await res.json()) as { spec: Spec };
  const mode = url.searchParams.get("mode") === "published" ? "published" : "editor";
  const html = await renderSiteDocument(spec, { mode, selectedSection: url.searchParams.get("selected") });
  return new Response(html, {
    headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex" },
  });
}
