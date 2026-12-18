"use client";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { AppNav } from "@/components/AppNav";
import { Spinner, TopBar } from "@/components/ui";
import { VoiceRecorder } from "@/components/VoiceRecorder";
import { api, upload } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

type Msg = {
  id: string;
  direction: "in" | "out";
  text: string | null;
  media: { url: string; kind: string } | null;
  meta: { preview_url?: string; options?: string[]; status?: string; transcript?: string; kind?: string; url?: string };
  created_at: string;
};

/** Same-origin path for links the API builds with APP_URL (works whatever host the app runs on). */
const localPath = (url: string) => {
  try {
    const u = new URL(url);
    return u.pathname + u.search;
  } catch {
    return url;
  }
};

const EXAMPLES = {
  en: ["closed tomorrow", "price of rusk now 140", "we now do home delivery"],
  hi: ["कल दुकान बंद रहेगी", "rusk ka daam ab 140", "अब हम होम डिलीवरी भी करते हैं"],
};

const time = (iso: string) => new Date(iso).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });

/** The owner's update channel: a WhatsApp-style chat. Real WhatsApp uses the same backend via webhooks. */
export default function Updates() {
  const { id } = useParams<{ id: string }>();
  const { t, lang } = useI18n();
  const [msgs, setMsgs] = useState<Msg[] | null>(null);
  const [text, setText] = useState("");
  const [photo, setPhoto] = useState<{ id: string; url: string } | null>(null);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    const r = await api<{ messages: Msg[] }>(`/businesses/${id}/chat`);
    setMsgs((cur) => (cur && cur.length === r.messages.length && cur.at(-1)?.id === r.messages.at(-1)?.id ? cur : r.messages));
  }, [id]);

  useEffect(() => {
    load().catch((e) => setError(e.message));
    const timer = setInterval(() => load().catch(() => undefined), 5000); // new enquiries + nudges arrive here too
    return () => clearInterval(timer);
  }, [load]);
  useEffect(() => {
    window.scrollTo({ top: document.documentElement.scrollHeight }); // past the fixed composer
  }, [msgs?.length]);

  async function send(body: { text?: string; asset_id?: string }) {
    setSending(true);
    setError(null);
    try {
      const r = await api<{ messages: Msg[] }>(`/businesses/${id}/chat`, { method: "POST", json: body });
      setMsgs((cur) => [...(cur ?? []), ...r.messages.filter((m) => !cur?.some((c) => c.id === m.id))]);
      setText("");
      setPhoto(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSending(false);
    }
  }

  async function attach(file: File) {
    setSending(true);
    try {
      const r = await upload<{ asset: { id: string; thumb: string } }>(`/businesses/${id}/assets`, file, file.name, { purpose: "chat" });
      setPhoto({ id: r.asset.id, url: r.asset.thumb });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSending(false);
    }
  }

  async function voice(blob: Blob) {
    setSending(true);
    try {
      const r = await upload<{ asset: { id: string } }>(`/businesses/${id}/assets`, blob, "voice.webm", { purpose: "chat" });
      await send({ asset_id: r.asset.id });
    } catch (e) {
      setError((e as Error).message);
      setSending(false);
    }
  }

  const last = msgs?.at(-1);
  const quick = last?.direction === "out" ? last.meta?.options ?? [] : [];

  return (
    <>
      <TopBar title={t("chat_title")} back={`/b/${id}`} />
      <main className="mx-auto flex max-w-lg flex-col bg-[#efeae2] px-3 pb-72 pt-3" style={{ minHeight: "calc(100dvh - 53px)" }}>
        <p className="mx-auto mb-3 max-w-xs rounded-lg bg-amber-50 px-3 py-2 text-center text-xs text-amber-950">{t("chat_intro")}</p>
        {msgs === null && !error && (
          <div className="flex justify-center py-10">
            <Spinner />
          </div>
        )}
        {msgs?.length === 0 && (
          <div className="mx-auto max-w-xs space-y-2 text-center" data-testid="chat-empty">
            <p className="text-sm text-stone-600">{lang === "hi" ? "ऐसे लिखकर देखें:" : "Try one of these:"}</p>
            {EXAMPLES[lang].map((x) => (
              <button key={x} onClick={() => setText(x)} className="tap block w-full rounded-2xl bg-white px-4 py-2 text-left shadow-sm">
                “{x}”
              </button>
            ))}
          </div>
        )}
        <ol className="space-y-2" data-testid="chat-log" aria-live="polite">
          {(msgs ?? []).map((m) => (
            <li key={m.id} className={`flex ${m.direction === "in" ? "justify-end" : "justify-start"}`}>
              <div
                data-testid={m.direction === "in" ? "msg-in" : "msg-out"}
                className={`max-w-[85%] whitespace-pre-line rounded-2xl px-3 py-2 text-[15px] shadow-sm ${m.direction === "in" ? "rounded-br-sm bg-[#d9fdd3]" : "rounded-bl-sm bg-white"}`}
              >
                {m.media?.kind === "image" && <img src={m.media.url} alt="" className="mb-1 max-h-60 rounded-lg" />}
                {m.media?.kind === "audio" && <p className="text-sm text-stone-600">🎙️ {m.meta?.transcript ? `“${m.meta.transcript}”` : t("chat_voice")}</p>}
                {m.meta?.preview_url ? m.text?.replace(/\n?(Preview|प्रीव्यू): \S+/, "") : m.meta?.kind === "nudge" ? m.text?.replace(/\n?Answer in one tap: \S+/, "") : m.text}
                {m.meta?.kind === "nudge" && (
                  <a href={`/b/${id}`} className="mt-2 block rounded-lg border border-stone-200 px-3 py-2 text-center font-semibold text-brand-dark">
                    {t("for_you")} →
                  </a>
                )}
                {m.meta?.preview_url && m.meta.status === "pending" && (
                  <a
                    href={localPath(m.meta.preview_url)}
                    target="_blank"
                    rel="noreferrer"
                    data-testid="preview-link"
                    className="mt-2 block rounded-lg border border-stone-200 px-3 py-2 text-center font-semibold text-brand-dark"
                  >
                    👀 {t("chat_preview")}
                  </a>
                )}
                {m.meta?.url && m.meta.status === "applied" && (
                  <a href={localPath(m.meta.url)} target="_blank" rel="noreferrer" className="mt-1 block text-sm text-brand-dark underline">
                    {t("home_live")} →
                  </a>
                )}
                <span className="mt-0.5 block text-right text-[11px] text-stone-500">{time(m.created_at)}</span>
              </div>
            </li>
          ))}
        </ol>
      </main>

      <div className="fixed inset-x-0 bottom-[60px] z-20 border-t border-stone-200 bg-white px-3 pb-3 pt-2">
        <div className="mx-auto max-w-lg space-y-2">
          {quick.length > 0 && (
            <div className="flex flex-wrap gap-2" data-testid="quick-replies">
              {quick.map((o) => (
                <button key={o} disabled={sending} onClick={() => send({ text: o })} className="tap rounded-full border border-brand px-4 py-1.5 font-semibold text-brand-dark">
                  {o}
                </button>
              ))}
            </div>
          )}
          {photo && (
            <div className="flex items-center gap-2">
              <img src={photo.url} alt="" className="h-14 w-14 rounded-lg object-cover" />
              <button className="text-sm underline" onClick={() => setPhoto(null)}>{t("cancel")}</button>
            </div>
          )}
          {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
          <form
            className="flex items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (text.trim() || photo) send({ text: text.trim() || undefined, asset_id: photo?.id });
            }}
          >
            <button type="button" aria-label={t("chat_photo")} className="tap shrink-0 rounded-full p-2 text-2xl" onClick={() => fileRef.current?.click()}>
              📷
            </button>
            <input
              ref={fileRef}
              type="file"
              accept="image/*"
              hidden
              data-testid="chat-photo"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) attach(f);
                e.target.value = "";
              }}
            />
            <textarea
              rows={1}
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  e.currentTarget.form?.requestSubmit();
                }
              }}
              placeholder={t("chat_placeholder")}
              aria-label={t("chat_placeholder")}
              data-testid="chat-input"
              className="max-h-32 min-h-[44px] flex-1 resize-none rounded-2xl border border-stone-300 px-4 py-2.5 text-base outline-none focus:border-brand"
            />
            {text.trim() || photo ? (
              <button type="submit" disabled={sending} data-testid="chat-send" className="tap shrink-0 rounded-full bg-brand px-4 py-2.5 font-semibold text-white">
                {sending ? <Spinner small /> : t("chat_send")}
              </button>
            ) : (
              <div className="shrink-0">{sending ? <Spinner small /> : <VoiceRecorder compact onRecorded={voice} />}</div>
            )}
          </form>
          <p className="text-center text-[11px] text-stone-500">{t("chat_mock_note")}</p>
        </div>
      </div>
      <AppNav id={id} />
    </>
  );
}
