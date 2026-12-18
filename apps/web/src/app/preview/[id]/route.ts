import { SERVER_API_URL } from "@/lib/config";
import { htmlMessage, renderSiteDocument } from "@/lib/render-site";

export const dynamic = "force-dynamic";

/** The link in a chat reply: the website as it will look after the owner says YES. Signed, expires in 7 days. */
export async function GET(req: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const token = new URL(req.url).searchParams.get("t") ?? "";
  let res: Response;
  try {
    res = await fetch(`${SERVER_API_URL}/public/previews/${encodeURIComponent(id)}?t=${encodeURIComponent(token)}`, { cache: "no-store" });
  } catch {
    return htmlMessage(503, "Preview unavailable", "Please try again in a minute.");
  }
  if (!res.ok) return htmlMessage(404, "This preview has expired", "Send your update again to get a fresh preview.");
  const { spec, status, summary } = (await res.json()) as { spec: Parameters<typeof renderSiteDocument>[0]; status: string; summary: string };
  const html = await renderSiteDocument(spec, { mode: "published" }) // no slug → no beacons, forms inert;
  const note =
    status === "pending"
      ? "Preview — nothing has changed yet. Reply YES in your updates chat to publish."
      : status === "applied"
        ? "This change is already live."
        : "This change was not published.";
  const bar =
    `<div role="status" data-testid="preview-bar" style="position:sticky;top:0;z-index:99;background:#1c1917;color:#fff;font:14px/1.4 system-ui,sans-serif;padding:10px 16px;text-align:center">` +
    `<strong>${escapeHtml(note)}</strong><br><span style="opacity:.8">${escapeHtml(summary)}</span></div>`;
  return new Response(html.replace(/<body([^>]*)>/, `<body$1>${bar}`), {
    headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex" },
  });
}

const escapeHtml = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
