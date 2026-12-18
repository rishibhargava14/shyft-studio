"use client";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { SectionSheet } from "@/components/SectionSheet";
import { Button, ErrorState, Loading, Sheet, TopBar } from "@/components/ui";
import { ApiError, api, getToken } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { type Rationale, type SpecSection, sectionName, tourSteps } from "@/lib/sections";

type History = { can_undo: boolean; can_redo: boolean; undo_label: string | null; redo_label: string | null };
type SiteResp = {
  version: number;
  history: History;
  spec: {
    business_name: string;
    rationale: Rationale[];
    stats: { fabrications: number; quote_reuse_rate: number; placeholders: string[] };
    pages: { sections: SpecSection[] }[];
    theme: { family: string };
  };
};
type EditResp = { version: number; changed: string[]; note: string | null; history: History };
type VersionRow = { version: number; reason: string; created_at: string; current: boolean };

/** Width of an element that may mount later (callback ref, so it attaches whenever the node appears). */
function useWidth(): [(el: HTMLElement | null) => void, number] {
  const [w, setW] = useState(0);
  const ro = useRef<ResizeObserver | null>(null);
  const ref = useCallback((el: HTMLElement | null) => {
    ro.current?.disconnect();
    if (!el) return;
    setW(el.getBoundingClientRect().width);
    ro.current = new ResizeObserver(([e]) => setW(e.contentRect.width));
    ro.current.observe(el);
  }, []);
  return [ref, w];
}

export default function SitePageWrapper() {
  return (
    <Suspense fallback={<Loading />}>
      <SitePage />
    </Suspense>
  );
}

function SitePage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const search = useSearchParams();
  const { t, lang } = useI18n();
  const [data, setData] = useState<SiteResp | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<"phone" | "desktop">("phone");
  const [mode, setMode] = useState<"tour" | "edit">(search.get("fresh") ? "tour" : "edit");
  const [step, setStep] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<{ text: string; error?: boolean } | null>(null);
  const [versions, setVersions] = useState<VersionRow[] | null>(null);
  const focus = useRef<{ id: string | null; kind: "highlight" | "select" }>({ id: null, kind: "highlight" });
  const frameRef = useRef<HTMLIFrameElement>(null);
  const [boxRef, boxW] = useWidth();

  const load = useCallback(() => {
    setError(null);
    return api<SiteResp>(`/businesses/${id}/site`)
      .then(setData)
      .catch((e: ApiError) => (e.status === 404 ? router.replace(`/b/${id}/generate`) : setError(e.message)));
  }, [id, router]);
  useEffect(() => {
    load();
  }, [load]);
  // deep link from a nudge: /b/{id}/site?section=hero&tab=photo
  const deepSection = search.get("section");
  const deepTab = search.get("tab");
  const deepDone = useRef(false);
  useEffect(() => {
    if (!data || !deepSection || deepDone.current) return;
    deepDone.current = true;
    setSelected(deepSection);
    focus.current = { id: deepSection, kind: "select" };
  }, [data, deepSection]);

  const post = useCallback((msg: Record<string, unknown>) => frameRef.current?.contentWindow?.postMessage(msg, "*"), []);
  const sendFocus = useCallback(
    (instant = false) => post({ type: focus.current.kind === "highlight" ? "dk:highlight" : "dk:select", id: focus.current.id, instant }),
    [post],
  );

  const steps = data ? tourSteps(data.spec.pages[0].sections, data.spec.rationale) : [];
  const onEnd = mode === "tour" && step >= steps.length;

  // tour: highlight the current step's section
  useEffect(() => {
    if (mode !== "tour" || !steps.length) return;
    focus.current = { id: onEnd ? null : steps[step]?.section_id ?? null, kind: "highlight" };
    sendFocus();
  }, [mode, step, steps.length, onEnd]); // eslint-disable-line react-hooks/exhaustive-deps

  // messages from the preview: taps select a section; after a reload, restore the focus
  useEffect(() => {
    const onMsg = (e: MessageEvent) => {
      if (e.source !== frameRef.current?.contentWindow) return;
      const d = e.data || {};
      if (d.type === "dk:ready") sendFocus(true);
      if (d.type === "dk:section" && d.id) {
        setMode("edit");
        setSelected(d.id);
        focus.current = { id: d.id, kind: "select" };
        post({ type: "dk:highlight", id: null });
      }
    };
    window.addEventListener("message", onMsg);
    return () => window.removeEventListener("message", onMsg);
  }, [post, sendFocus]);

  const edit = useCallback(
    async (action: string, sectionId: string | null, value?: unknown) => {
      setBusy(true);
      setToast(null);
      try {
        const r = await api<EditResp>(`/businesses/${id}/site/edit`, { method: "POST", json: { action, section_id: sectionId, value } });
        focus.current = { id: sectionId ?? r.changed[0] ?? null, kind: "select" };
        await load();
        setToast({ text: r.note ?? t("done_undo") });
        return true;
      } catch (e) {
        setToast({ text: (e as Error).message, error: true });
        return false;
      } finally {
        setBusy(false);
      }
    },
    [id, load, t],
  );

  const pointer = async (path: string) => {
    setBusy(true);
    try {
      await api(`/businesses/${id}/site/${path}`, { method: "POST" });
      await load();
      setVersions(null);
      setToast({ text: t("done_undo") });
    } catch (e) {
      setToast({ text: (e as Error).message, error: true });
    } finally {
      setBusy(false);
    }
  };

  const openVersions = async () => setVersions(await api<VersionRow[]>(`/businesses/${id}/site/versions`));

  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return <Loading label={t("loading")} />;

  const src = `/render/${id}?mode=editor&v=${data.version}&token=${encodeURIComponent(getToken() ?? "")}`;
  const frameW = view === "phone" ? 390 : 1280;
  const scale = boxW ? Math.min(1, boxW / frameW) : 1;
  const frameH = view === "phone" ? 780 : 800;
  const types = new Map(data.spec.pages[0].sections.map((s) => [s.id, s.type]));
  const cur = steps[step];

  const lookAgain = async () => {
    if (await edit("look", null)) setMode("edit");
  };
  const goPublish = () => router.push(`/b/${id}/publish`);

  return (
    <div className="min-h-dvh pb-40 lg:pb-8">
      <TopBar
        back="/"
        title={data.spec.business_name}
        right={
          <Button className="!px-3 !py-1.5 text-sm" onClick={goPublish} data-testid="publish-top">
            {t("publish")}
          </Button>
        }
      />
      <main className="mx-auto grid max-w-6xl gap-5 px-4 py-4 lg:grid-cols-[1fr_22rem]">
        <section className="min-w-0">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h1 className="text-xl font-bold">{t("site_ready")} 🎉</h1>
            <div className="flex rounded-full border border-stone-300 bg-white p-0.5 text-sm" role="group">
              {(["phone", "desktop"] as const).map((v) => (
                <button key={v} onClick={() => setView(v)} aria-pressed={view === v}
                  className={`rounded-full px-3 py-1 ${view === v ? "bg-stone-900 text-white" : "text-stone-600"}`}>
                  {t(v === "phone" ? "phone_view" : "desktop_view")}
                </button>
              ))}
            </div>
          </div>
          <div className="mb-3 flex flex-wrap items-center gap-2">
            {data.spec.stats.fabrications === 0 && (
              <p className="inline-flex items-center gap-1.5 rounded-full bg-green-50 px-3 py-1 text-sm text-green-800">✓ {t("facts_checked")}</p>
            )}
            {mode === "edit" && (
              <div className="ml-auto flex gap-1" data-testid="edit-toolbar">
                <button className="tap rounded-full border border-stone-300 bg-white px-3 py-1 text-sm disabled:opacity-40" disabled={!data.history.can_undo || busy}
                  onClick={() => pointer("undo")} title={data.history.undo_label ?? ""}>↶ {t("undo")}</button>
                <button className="tap rounded-full border border-stone-300 bg-white px-3 py-1 text-sm disabled:opacity-40" disabled={!data.history.can_redo || busy}
                  onClick={() => pointer("redo")} title={data.history.redo_label ?? ""}>↷ {t("redo")}</button>
                <button className="tap rounded-full border border-stone-300 bg-white px-3 py-1 text-sm" onClick={openVersions}>🕘 {t("history")}</button>
              </div>
            )}
          </div>
          <div ref={boxRef} className="flex min-w-0 justify-center overflow-hidden">
            <div
              className={`relative overflow-hidden bg-white shadow-xl ${view === "phone" ? "rounded-[2rem] border-[10px] border-stone-900" : "rounded-xl border border-stone-300"}`}
              style={{ width: frameW * scale + (view === "phone" ? 20 : 2), height: frameH * scale + (view === "phone" ? 20 : 2) }}
            >
              <iframe
                ref={frameRef}
                title="Website preview"
                src={src}
                data-testid="site-preview"
                data-version={data.version}
                style={{ width: frameW, height: frameH, transform: `scale(${scale})`, transformOrigin: "0 0", border: 0 }}
              />
              {busy && <div className="absolute inset-0 animate-pulse bg-white/40" aria-hidden />}
            </div>
          </div>
        </section>

        <aside className="fixed inset-x-0 bottom-0 z-30 lg:static lg:z-auto">
          {mode === "tour" && steps.length > 0 && (
            <div className="rounded-t-3xl border-t border-stone-200 bg-white p-4 shadow-2xl lg:rounded-2xl lg:border lg:shadow-sm" data-testid="tour">
              {!onEnd && cur ? (
                <>
                  <p className="text-xs font-semibold uppercase tracking-wide text-stone-500">
                    {t("tour_step").replace("{n}", String(step + 1)).replace("{total}", String(steps.length))} · {sectionName(types.get(cur.section_id) ?? cur.section_id, lang)}
                    {cur.uses_owner_words && <span className="ml-2 rounded-full bg-orange-100 px-2 py-0.5 normal-case tracking-normal text-orange-800" data-testid="your-words">{t("your_words")}</span>}
                  </p>
                  <p className="mt-2 text-base text-stone-900" data-testid="tour-text">{cur.because}</p>
                  <div className="mt-4 flex items-center gap-2">
                    <button className="text-sm text-stone-500 underline" onClick={() => setStep(steps.length)}>{t("tour_skip")}</button>
                    <span className="flex-1" />
                    {step > 0 && <Button variant="secondary" className="!py-2" onClick={() => setStep(step - 1)}>{t("tour_back")}</Button>}
                    <Button className="!py-2" onClick={() => setStep(step + 1)} data-testid="tour-next">{t("next")}</Button>
                  </div>
                </>
              ) : (
                <div data-testid="tour-end">
                  <p className="text-lg font-bold">{t("tour_done_title")}</p>
                  <p className="mt-1 text-stone-700">{t("tour_done_body")}</p>
                  <div className="mt-4 grid gap-2">
                    <Button block onClick={goPublish}>{t("publish")}</Button>
                    <div className="grid grid-cols-2 gap-2">
                      <Button variant="secondary" onClick={() => setMode("edit")} data-testid="make-changes">{t("make_changes")}</Button>
                      <Button variant="secondary" onClick={lookAgain} loading={busy} data-testid="different-look">{t("different_look")}</Button>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
          {mode === "edit" && (
            <div className="border-t border-stone-200 bg-white p-4 lg:rounded-2xl lg:border">
              <p className="font-semibold" data-testid="edit-hint">👆 {t("edit_hint")}</p>
              <div className="mt-3 hidden lg:block">
                <h2 className="mb-2 text-sm font-bold uppercase tracking-wide text-stone-500">{t("why_title")}</h2>
                <ol className="space-y-2" data-testid="rationale">
                  {data.spec.pages[0].sections.map((s) => {
                    const r = data.spec.rationale.find((x) => x.section_id === s.id);
                    if (!r) return null;
                    return (
                      <li key={s.id}>
                        <button onClick={() => { setSelected(s.id); focus.current = { id: s.id, kind: "select" }; sendFocus(); }}
                          className="w-full rounded-2xl border border-stone-200 bg-white p-3 text-left hover:border-brand">
                          <span className="text-xs font-semibold uppercase tracking-wide text-stone-500">
                            {sectionName(s.type, lang)}
                            {s.hidden && <span className="ml-2 normal-case tracking-normal text-stone-400">({t("hidden_badge")})</span>}
                            {r.uses_owner_words && <span className="ml-2 rounded-full bg-orange-100 px-2 py-0.5 normal-case tracking-normal text-orange-800">{t("your_words")}</span>}
                          </span>
                          <span className="mt-1 block text-sm text-stone-800">{r.because}</span>
                        </button>
                      </li>
                    );
                  })}
                </ol>
              </div>
              <div className="mt-3 flex gap-2">
                <Button variant="ghost" className="!px-3 !py-2 text-sm" onClick={() => { setStep(0); setMode("tour"); }}>{t("take_tour")}</Button>
                <Button variant="ghost" className="!px-3 !py-2 text-sm" onClick={() => router.push(`/b/${id}/generate`)}>{t("build_again")}</Button>
              </div>
            </div>
          )}
        </aside>
      </main>

      {toast && (
        <div role="status" data-testid="toast"
          className={`fixed bottom-24 left-1/2 z-[60] flex -translate-x-1/2 items-center gap-3 rounded-full px-4 py-2 text-sm shadow-lg lg:bottom-6 ${toast.error ? "bg-red-700 text-white" : "bg-stone-900 text-white"}`}>
          {toast.text}
          {!toast.error && data.history.can_undo && (
            <button className="font-semibold underline" onClick={() => pointer("undo")}>{t("undo")}</button>
          )}
          <button aria-label="Close" onClick={() => setToast(null)}>✕</button>
        </div>
      )}

      <SectionSheet
        bizId={id}
        sectionId={selected}
        initialTab={selected === deepSection ? deepTab : null}
        version={data.version}
        busy={busy}
        onEdit={edit}
        onClose={() => { setSelected(null); focus.current = { id: null, kind: "select" }; sendFocus(); }}
      />

      <Sheet open={versions !== null} onClose={() => setVersions(null)} title={t("history")}>
        <ul className="divide-y divide-stone-100" data-testid="versions">
          {(versions ?? []).map((v) => (
            <li key={v.version} className="flex items-center justify-between gap-3 py-2">
              <span className="min-w-0">
                <span className="font-semibold">v{v.version}</span> <span className="text-sm text-stone-600">{v.reason}</span>
                <span className="block text-xs text-stone-400">{new Date(v.created_at).toLocaleString()}</span>
              </span>
              {v.current ? (
                <span className="text-sm text-green-700">{t("current")}</span>
              ) : (
                <Button variant="secondary" className="!px-3 !py-1.5 text-sm" onClick={() => pointer(`versions/${v.version}/restore`)}>{t("restore")}</Button>
              )}
            </li>
          ))}
        </ul>
      </Sheet>
    </div>
  );
}
