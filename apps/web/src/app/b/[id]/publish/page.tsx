"use client";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Button, Card, ErrorState, Field, Loading, TopBar, inputCls } from "@/components/ui";
import { ApiError, api, getToken } from "@/lib/api";
import { API_URL } from "@/lib/config";
import { useI18n } from "@/lib/i18n";

type Publication = {
  published: boolean;
  suggested_slug: string;
  current_version: number | null;
  cname_target: string;
  slug?: string;
  url?: string;
  site_url?: string;
  published_version?: number | null;
  has_changes?: boolean;
  custom_domain?: string | null;
  domain_verified?: boolean;
  domain_checked_at?: string | null;
  dns_records?: { type: string; name: string; value: string; note: string }[];
  share?: { whatsapp: string; instagram_bio: string; scan_line: string } | null;
  og_image?: string;
  qr_svg?: string;
};
type Checks = { fabrications?: number; caught_claims?: number; removed_claims?: string[]; must_have_coverage?: number; contrast_violations?: number };
type SlugCheck = { slug: string; ok: boolean; problem: string | null; url: string };

/** Same-origin path for a public URL (so local /s/… links work whatever host the app runs on). */
const sitePath = (url: string) => {
  try {
    const u = new URL(url);
    return u.pathname.startsWith("/s/") ? u.pathname : url;
  } catch {
    return url;
  }
};

function CopyButton({ text, label }: { text: string; label?: string }) {
  const { t } = useI18n();
  const [done, setDone] = useState(false);
  return (
    <Button
      variant="secondary"
      className="!px-3 !py-2 text-sm"
      onClick={async () => {
        await navigator.clipboard?.writeText(text).catch(() => undefined);
        setDone(true);
        setTimeout(() => setDone(false), 1500);
      }}
    >
      {done ? `✓ ${t("copied")}` : label ?? t("copy")}
    </Button>
  );
}

export default function PublishPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { t } = useI18n();
  const [pub, setPub] = useState<Publication | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [slug, setSlug] = useState("");
  const [check, setCheck] = useState<SlugCheck | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [domain, setDomain] = useState("");
  const [checks, setChecks] = useState<Checks | null>(null);

  const load = useCallback(() => {
    api<Publication>(`/businesses/${id}/publication`)
      .then((p) => {
        setPub(p);
        setSlug((s) => s || p.slug || p.suggested_slug);
        setDomain((d) => d || p.custom_domain || "");
      })
      .catch((e: ApiError) => setError(e.message));
  }, [id]);
  useEffect(load, [load]);
  // what was verified before this site was built, shown so the owner can trust it
  useEffect(() => {
    api<{ spec: { stats: Checks } }>(`/businesses/${id}/site`).then((r) => setChecks(r.spec.stats)).catch(() => setChecks(null));
  }, [id]);

  // live availability check while typing the address
  useEffect(() => {
    if (!slug || pub?.published) return;
    const h = setTimeout(() => {
      api<SlugCheck>(`/businesses/${id}/slug-check?slug=${encodeURIComponent(slug)}`).then(setCheck).catch(() => setCheck(null));
    }, 250);
    return () => clearTimeout(h);
  }, [id, slug, pub?.published]);

  const run = async (key: string, fn: () => Promise<Publication>) => {
    setBusy(key);
    setActionError(null);
    try {
      setPub(await fn());
    } catch (e) {
      setActionError((e as Error).message);
    } finally {
      setBusy(null);
    }
  };
  const post = (path: string, json?: unknown, method = "POST") => () =>
    api<Publication>(`/businesses/${id}/${path}`, { method, json: json ?? {} });

  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!pub) return <Loading label={t("loading")} />;
  if (!pub.current_version) {
    router.replace(`/b/${id}/generate`);
    return <Loading />;
  }
  const token = encodeURIComponent(getToken() ?? "");

  return (
    <div className="min-h-dvh pb-16">
      <TopBar back={`/b/${id}/site`} title={pub.published ? t("pub_live") : t("pub_title")} />
      <main className="mx-auto max-w-xl space-y-5 px-4 py-5">
        {actionError && <ErrorState message={actionError} />}

        {checks && (
          <Card data-testid="launch-checks">
            <h2 className="text-lg font-bold">Checked before launch</h2>
            <ul className="mt-3 space-y-2 text-sm">
              <li>✓ Every price, hour and phone number comes from what you told us. Made-up facts: <b>{checks.fabrications ?? 0}</b></li>
              <li>✓ Claims we removed because we could not back them up: <b>{checks.removed_claims?.length ?? checks.caught_claims ?? 0}</b></li>
              <li>✓ Sections your kind of business needs: <b>{Math.round((checks.must_have_coverage ?? 1) * 100)}%</b></li>
              <li>✓ Text that is hard to read on its background: <b>{checks.contrast_violations ?? 0}</b></li>
            </ul>
          </Card>
        )}

        {!pub.published ? (
          <Card>
            <h1 className="text-xl font-bold">{t("pub_title")}</h1>
            <div className="mt-4">
              <Field label={t("pub_address")}>
                <input
                  className={inputCls}
                  value={slug}
                  onChange={(e) => setSlug(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "-"))}
                  autoCapitalize="none"
                  spellCheck={false}
                  data-testid="slug-input"
                />
              </Field>
              <p className="mt-1 text-sm text-stone-500">{t("pub_address_hint")}</p>
              {check && check.slug === slug && (
                <p className={`mt-2 text-sm ${check.ok ? "text-green-700" : "text-red-700"}`} data-testid="slug-status">
                  {check.ok ? `✓ ${t("pub_available")} · ${check.url.replace(/^https?:\/\//, "")}` : check.problem}
                </p>
              )}
            </div>
            <Button block className="mt-4" loading={busy === "publish"} disabled={!!check && check.slug === slug && !check.ok}
              onClick={() => run("publish", post("publish", { slug }))} data-testid="publish-go">
              🚀 {t("pub_go")}
            </Button>
          </Card>
        ) : (
          <>
            <Card className="border-green-200 bg-green-50">
              <h1 className="text-xl font-bold text-green-900">🎉 {t("pub_live")}</h1>
              <p className="mt-1 text-green-900">{t("pub_live_body")}</p>
              <a href={sitePath(pub.url!)} target="_blank" rel="noreferrer" className="mt-3 block break-all text-lg font-semibold text-brand underline" data-testid="live-url">
                {pub.url!.replace(/^https?:\/\//, "")}
              </a>
              <div className="mt-3 flex gap-2">
                <CopyButton text={pub.url!} />
                <a href={sitePath(pub.url!)} target="_blank" rel="noreferrer">
                  <Button variant="secondary" className="!px-3 !py-2 text-sm">{t("open_site")} ↗</Button>
                </a>
                <Button variant="ghost" className="!px-3 !py-2 text-sm" onClick={() => router.push(`/b/${id}/site`)}>{t("edit_site")}</Button>
              </div>
            </Card>

            {pub.has_changes && (
              <Card className="border-amber-300 bg-amber-50">
                <p className="font-semibold text-amber-900">{t("pub_changes")}</p>
                <Button className="mt-3" loading={busy === "publish"} onClick={() => run("publish", post("publish"))} data-testid="publish-changes">
                  {t("pub_changes_go")}
                </Button>
              </Card>
            )}

            {pub.share && (
              <Card>
                <h2 className="text-lg font-bold">{t("share_title")}</h2>
                <p className="mt-3 text-sm font-semibold text-stone-600">{t("share_whatsapp")}</p>
                <pre className="mt-1 whitespace-pre-wrap rounded-xl bg-stone-50 p-3 font-sans text-sm" data-testid="share-whatsapp">{pub.share.whatsapp}</pre>
                <div className="mt-2 flex gap-2">
                  <CopyButton text={pub.share.whatsapp} />
                  <a href={`https://wa.me/?text=${encodeURIComponent(pub.share.whatsapp)}`} target="_blank" rel="noreferrer">
                    <Button className="!px-3 !py-2 text-sm">{t("send_whatsapp")}</Button>
                  </a>
                </div>
                <p className="mt-4 text-sm font-semibold text-stone-600">{t("share_insta")}</p>
                <pre className="mt-1 whitespace-pre-wrap rounded-xl bg-stone-50 p-3 font-sans text-sm">{pub.share.instagram_bio}</pre>
                <div className="mt-2"><CopyButton text={pub.share.instagram_bio} /></div>
              </Card>
            )}

            <Card>
              <h2 className="text-lg font-bold">{t("kit_title")}</h2>
              <div className="mt-3 flex items-center gap-4">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={pub.qr_svg} alt="QR code" className="h-28 w-28 rounded-lg border border-stone-200 bg-white p-1" />
                <div>
                  <p className="font-semibold">{t("kit_poster")}</p>
                  <p className="text-sm text-stone-500">{pub.share?.scan_line}</p>
                  <a href={`/s/${pub.slug}/poster.pdf`} target="_blank" rel="noreferrer" data-testid="poster-link">
                    <Button variant="secondary" className="mt-2 !px-3 !py-2 text-sm">⬇ {t("kit_poster_dl")}</Button>
                  </a>
                </div>
              </div>
              <p className="mt-5 font-semibold">{t("kit_og")}</p>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={`/s/${pub.slug}/og.png?v=${pub.published_version}`} alt="" className="mt-2 aspect-[1200/630] w-full rounded-xl border border-stone-200 object-cover" data-testid="og-preview" />
              <a href={`/s/${pub.slug}/og.png?v=${pub.published_version}`} download={`${pub.slug}-share.png`}>
                <Button variant="secondary" className="mt-2 !px-3 !py-2 text-sm">⬇ {t("kit_og_dl")}</Button>
              </a>
            </Card>

            <Card>
              <h2 className="text-lg font-bold">{t("domain_title")}</h2>
              <p className="mt-1 text-sm text-stone-600">{t("domain_body")}</p>
              <div className="mt-3 flex gap-2">
                <input className={inputCls} value={domain} onChange={(e) => setDomain(e.target.value)} placeholder="www.example.in"
                  autoCapitalize="none" spellCheck={false} aria-label={t("domain_title")} data-testid="domain-input" />
                <Button className="shrink-0" loading={busy === "domain"} disabled={!domain.trim()}
                  onClick={() => run("domain", post("domain", { domain }, "PUT"))}>{t("domain_connect")}</Button>
              </div>
              {pub.custom_domain && (
                <div className="mt-4" data-testid="domain-box">
                  <p className="text-sm font-semibold">{pub.custom_domain}
                    {pub.domain_verified
                      ? <span className="ml-2 rounded-full bg-green-100 px-2 py-0.5 text-green-800" data-testid="domain-status">✓ {t("domain_ok")}</span>
                      : pub.domain_checked_at && <span className="ml-2 text-amber-800" data-testid="domain-status">{t("domain_wait")}</span>}
                  </p>
                  {!pub.domain_verified && (
                    <>
                      <p className="mt-3 text-sm">{t("domain_records")}</p>
                      <div className="mt-2 overflow-x-auto">
                        <table className="w-full text-left text-sm" data-testid="dns-records">
                          <thead className="text-stone-500">
                            <tr><th className="py-1 pr-3">{t("dns_type")}</th><th className="py-1 pr-3">{t("dns_name")}</th><th className="py-1">{t("dns_value")}</th></tr>
                          </thead>
                          <tbody>
                            {pub.dns_records!.map((r) => (
                              <tr key={r.type + r.name} className="border-t border-stone-100 align-top">
                                <td className="py-2 pr-3 font-semibold">{r.type}</td>
                                <td className="py-2 pr-3 font-mono">{r.name}</td>
                                <td className="py-2 font-mono break-all">{r.value}<span className="block font-sans text-xs text-stone-500">{r.note}</span></td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      <Button className="mt-3" loading={busy === "verify"} onClick={() => run("verify", post("domain/verify"))} data-testid="domain-verify">
                        {t("domain_verify")}
                      </Button>
                    </>
                  )}
                  <button className="mt-3 block text-sm text-stone-500 underline" onClick={() => { setDomain(""); run("domain", post("domain", { domain: null }, "PUT")); }}>
                    {t("domain_remove")}
                  </button>
                </div>
              )}
            </Card>
          </>
        )}

        <Card>
          <h2 className="text-lg font-bold">{t("takeaway_title")}</h2>
          <p className="mt-1 text-sm text-stone-600">{t("takeaway_body")}</p>
          <div className="mt-3 grid gap-2">
            <a href={`/b/${id}/export?token=${token}`} data-testid="export-zip"><Button variant="secondary" block>⬇ {t("dl_site")}</Button></a>
            <a href={`${API_URL}/businesses/${id}/export/data?token=${token}`} data-testid="export-data"><Button variant="secondary" block>⬇ {t("dl_data")}</Button></a>
          </div>
        </Card>

        {pub.published && (
          <button className="mx-auto block text-sm text-red-700 underline" onClick={() => run("unpublish", post("unpublish"))}>
            {t("unpublish")}
          </button>
        )}
      </main>
    </div>
  );
}
