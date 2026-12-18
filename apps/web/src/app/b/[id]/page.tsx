"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppNav } from "@/components/AppNav";
import { Card, ErrorState, Loading, TopBar } from "@/components/ui";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { type Nudge, NudgeCard } from "@/lib/nudges";

type Biz = { id: string; name: string; spec_version: number | null; profile_version: number | null };
type Pub = { published: boolean; url?: string; has_changes?: boolean };
type Week = { visits: number; taps: number; leads: number; suggestion: string; waiting_leads: number };

const sitePath = (url: string) => {
  try {
    const u = new URL(url);
    return u.pathname.startsWith("/s/") ? u.pathname : url;
  } catch {
    return url;
  }
};

/** Owner home: is my site live, what needs my answer, how was the week. */
export default function Home() {
  const { id } = useParams<{ id: string }>();
  const { t } = useI18n();
  const [biz, setBiz] = useState<Biz | null>(null);
  const [pub, setPub] = useState<Pub | null>(null);
  const [nudges, setNudges] = useState<Nudge[]>([]);
  const [week, setWeek] = useState<Week | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const b = await api<Biz>(`/businesses/${id}`);
      setBiz(b);
      if (!b.spec_version) return;
      const [p, n, w] = await Promise.all([
        api<Pub>(`/businesses/${id}/publication`),
        api<Nudge[]>(`/businesses/${id}/nudges`),
        api<Week>(`/businesses/${id}/insights?days=7`),
      ]);
      setPub(p);
      setNudges(n);
      setWeek(w);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [id]);
  useEffect(() => {
    void load();
  }, [load]);

  if (error) return <main className="p-4"><ErrorState message={error} onRetry={load} /></main>;
  if (!biz) return <Loading />;

  return (
    <>
      <TopBar title={biz.name} right={<Link href="/settings" className="tap px-2 text-xl" aria-label="Settings">⚙️</Link>} />
      <main className="mx-auto max-w-lg space-y-5 p-4 pb-28">
        {!biz.spec_version ? (
          <Card>
            <p className="text-lg font-semibold">{t("home_no_site")}</p>
            <Link href={`/b/${id}/interview`} className="tap mt-3 inline-flex rounded-xl bg-brand px-5 py-3 font-semibold text-white">
              {t("home_continue")}
            </Link>
          </Card>
        ) : (
          <Card data-testid="site-status">
            <p className="flex items-center gap-2 text-lg font-semibold">
              <span aria-hidden className={`h-3 w-3 rounded-full ${pub?.published ? "bg-green-600" : "bg-stone-400"}`} />
              {pub?.published ? t("home_live") : t("home_not_live")}
            </p>
            {pub?.published && pub.url && (
              <a href={sitePath(pub.url)} target="_blank" rel="noreferrer" className="mt-1 block break-all text-brand-dark underline">
                {pub.url.replace(/^https?:\/\//, "")}
              </a>
            )}
            {pub?.published && pub.has_changes && <p className="mt-2 text-sm text-amber-800">{t("home_unpublished_changes")}</p>}
            <div className="mt-3 flex flex-wrap gap-2">
              <Link href={`/b/${id}/site`} className="tap inline-flex rounded-xl border border-stone-300 px-4 py-2 font-semibold">
                {t("edit_site")}
              </Link>
              {(!pub?.published || pub.has_changes) && (
                <Link href={`/b/${id}/publish`} className="tap inline-flex rounded-xl bg-brand px-4 py-2 font-semibold text-white">
                  {t("publish_now")}
                </Link>
              )}
            </div>
          </Card>
        )}

        {biz.spec_version && (
          <>
            <Link href={`/b/${id}/updates`} className="tap block rounded-2xl bg-stone-900 p-4 text-white" data-testid="send-update">
              <p className="font-semibold">💬 {t("send_update")}</p>
              <p className="text-sm text-stone-300">{t("send_update_hint")}</p>
            </Link>

            <section aria-labelledby="for-you">
              <h2 id="for-you" className="mb-2 font-bold">{t("for_you")}</h2>
              {nudges.length === 0 ? (
                <p className="text-stone-600">{t("nothing_for_you")}</p>
              ) : (
                <div className="space-y-3">
                  {nudges.map((n) => (
                    <NudgeCard
                      key={n.id}
                      bizId={id}
                      nudge={n}
                      onDone={(m) => {
                        setNudges((cur) => cur.filter((x) => x.id !== n.id));
                        if (m) setToast(m);
                        setTimeout(() => setToast(null), 2000);
                      }}
                    />
                  ))}
                </div>
              )}
            </section>

            {week && (
              <section aria-labelledby="week">
                <div className="mb-2 flex items-baseline justify-between">
                  <h2 id="week" className="font-bold">{t("this_week")}</h2>
                  <Link href={`/b/${id}/insights`} className="text-sm text-brand-dark underline">{t("nav_insights")} →</Link>
                </div>
                <div className="grid grid-cols-3 gap-2">
                  {([["visits", week.visits], ["taps", week.taps], ["enquiries", week.leads]] as const).map(([k, v]) => (
                    <Card key={k} className="!p-3">
                      <p className="text-xs text-stone-600">{t(k)}</p>
                      <p className="text-2xl font-semibold">{v.toLocaleString("en-IN")}</p>
                    </Card>
                  ))}
                </div>
                <p className="mt-3 rounded-xl bg-amber-50 p-3 text-sm text-amber-950">💡 {week.suggestion}</p>
              </section>
            )}
          </>
        )}
      </main>
      {toast && (
        <div role="status" className="fixed inset-x-0 bottom-24 z-40 mx-auto w-fit rounded-full bg-stone-900 px-4 py-2 text-white">
          {toast}
        </div>
      )}
      <AppNav id={id} badge={{ inbox: week?.waiting_leads ?? 0 }} />
    </>
  );
}
