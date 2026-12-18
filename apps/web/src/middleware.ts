import { type NextRequest, NextResponse } from "next/server";

/**
 * Host routing for published sites:
 *   {slug}.{BASE_DOMAIN}        → /s/{slug}
 *   verified custom domain      → /s/{slug} (looked up via the API, cached briefly)
 * Everything else (the app itself) passes through.
 */
const BASE_DOMAIN = (process.env.BASE_DOMAIN ?? process.env.NEXT_PUBLIC_BASE_DOMAIN ?? "dukaan.localhost").toLowerCase();
const API = process.env.API_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const APP_HOSTS = new Set(["localhost", "127.0.0.1", "0.0.0.0", "[::1]", BASE_DOMAIN, `app.${BASE_DOMAIN}`, `www.${BASE_DOMAIN}`]);
const NOT_SITES = new Set(["www", "app", "api", "admin"]);
const domainCache = new Map<string, { slug: string | null; at: number }>();

function appHost(host: string): boolean {
  if (APP_HOSTS.has(host)) return true;
  try {
    return new URL(process.env.APP_URL ?? "http://localhost:3000").hostname === host;
  } catch {
    return false;
  }
}

async function slugForDomain(host: string): Promise<string | null> {
  const hit = domainCache.get(host);
  if (hit && Date.now() - hit.at < 60_000) return hit.slug;
  let slug: string | null = null;
  try {
    const r = await fetch(`${API}/public/domains/${encodeURIComponent(host)}`);
    if (r.ok) slug = ((await r.json()) as { slug: string }).slug;
  } catch {
    slug = hit?.slug ?? null;
  }
  domainCache.set(host, { slug, at: Date.now() });
  return slug;
}

function rewrite(req: NextRequest, slug: string) {
  const url = req.nextUrl.clone();
  const rest = url.pathname === "/" ? "" : url.pathname;
  url.pathname = `/s/${slug}${rest}`;
  return NextResponse.rewrite(url);
}

export async function middleware(req: NextRequest) {
  const host = (req.headers.get("host") ?? "").split(":")[0].toLowerCase();
  if (!host || appHost(host)) return NextResponse.next();
  if (host.endsWith(`.${BASE_DOMAIN}`)) {
    const sub = host.slice(0, -BASE_DOMAIN.length - 1);
    if (!sub.includes(".") && !NOT_SITES.has(sub)) return rewrite(req, sub);
    return NextResponse.next();
  }
  const slug = await slugForDomain(host);
  return slug ? rewrite(req, slug) : NextResponse.next();
}

export const config = {
  // only page paths; skip Next internals and static files
  matcher: ["/((?!_next/|favicon.ico|demo/).*)"],
};
