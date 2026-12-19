"use client";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { Button, ErrorState, Spinner, TopBar } from "@/components/ui";
import { api, getToken } from "@/lib/api";
import { API_URL } from "@/lib/config";
import { useI18n } from "@/lib/i18n";

const STEPS = ["plan", "copy", "check", "design", "seo", "save"] as const;
type Step = (typeof STEPS)[number];

export default function GeneratePage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { t } = useI18n();
  const [current, setCurrent] = useState<Step | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [detail, setDetail] = useState<string | null>(null);
  const started = useRef(false);

  const run = useCallback(async () => {
    setFailed(null);
    setDetail(null);
    setCurrent(null);
    try {
      const { job_id } = await api<{ job_id: string }>(`/businesses/${id}/generate`, { method: "POST" });
      const es = new EventSource(`${API_URL}/jobs/${job_id}/events?token=${encodeURIComponent(getToken() ?? "")}`);
      es.addEventListener("progress", (e) => {
        const step = JSON.parse((e as MessageEvent).data).step as Step;
        if (STEPS.includes(step)) setCurrent(step);
      });
      es.addEventListener("done", () => {
        es.close();
        router.replace(`/b/${id}/site?fresh=1`);
      });
      es.addEventListener("error", (e) => {
        // a server "error" event carries data; a dropped connection does not (EventSource retries itself)
        const data = (e as MessageEvent).data;
        if (data) {
          es.close();
          try {
            setDetail((JSON.parse(data) as { error?: string }).error ?? null);
          } catch {
            setDetail(null);
          }
          setFailed(t("gen_failed"));
        }
      });
    } catch (err) {
      setFailed(err instanceof Error ? err.message : t("gen_failed"));
    }
  }, [id, router, t]);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    run();
  }, [run]);

  const idx = current ? STEPS.indexOf(current) : -1;
  return (
    <div className="min-h-dvh">
      <TopBar title={t("gen_title")} />
      <main className="mx-auto max-w-md px-5 py-8">
        {failed ? (
          <>
            <ErrorState message={failed} onRetry={run} />
            {detail && (
              <p className="mt-3 break-words rounded-xl bg-stone-100 p-3 text-xs text-stone-600" data-testid="gen-error-detail">
                {detail}
              </p>
            )}
          </>
        ) : (
          <>
            <h1 className="text-2xl font-bold">{t("gen_title")}</h1>
            <p className="mt-2 text-stone-600">{t("gen_note")}</p>
            <ol className="mt-8 space-y-3" aria-live="polite" data-testid="gen-steps">
              {STEPS.map((s, i) => {
                const state = i < idx ? "done" : i === idx ? "active" : "todo";
                return (
                  <li
                    key={s}
                    data-state={state}
                    className={`flex items-center gap-3 rounded-2xl border px-4 py-3.5 transition ${
                      state === "active" ? "border-brand bg-white shadow-sm" : state === "done" ? "border-stone-200 bg-white" : "border-transparent opacity-50"
                    }`}
                  >
                    <span className="grid h-7 w-7 place-items-center rounded-full text-sm font-bold">
                      {state === "done" ? <span className="text-green-700">✓</span> : state === "active" ? <Spinner small /> : <span className="text-stone-400">{i + 1}</span>}
                    </span>
                    <span className={`font-medium ${state === "active" ? "text-ink" : ""}`}>{t(`step_${s}`)}…</span>
                  </li>
                );
              })}
            </ol>
          </>
        )}
        {failed && (
          <div className="mt-4">
            <Button variant="secondary" block onClick={() => router.push(`/b/${id}/interview`)}>
              ←
            </Button>
          </div>
        )}
      </main>
    </div>
  );
}
