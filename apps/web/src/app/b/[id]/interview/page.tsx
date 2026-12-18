"use client";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { HoursPicker, OfferingForm, emptyWeek } from "@/components/editors";
import { PhotoPicker } from "@/components/PhotoPicker";
import { ThemePreview, type PreviewData } from "@/components/ThemePreview";
import { VoiceRecorder } from "@/components/VoiceRecorder";
import { Button, Chip, ErrorState, Loading, Spinner, inputCls } from "@/components/ui";
import { api, upload } from "@/lib/api";
import { useMe } from "@/lib/auth";
import { fmtPrice, type Offering, type Weekly } from "@/lib/format";
import { LangToggle, useI18n, type Lang } from "@/lib/i18n";

type Option = { value: string; label: string; preview?: any };
type Question = {
  session_id: string;
  question_id: string;
  format: string;
  title: string;
  help?: string | null;
  options: Option[];
  slider?: Record<string, string> | null;
  prefill?: any;
  summary_points: string[];
  progress_text: string;
  questions_asked: number;
  can_skip: boolean;
  language: Lang;
  done: boolean;
};
type Submit = (body: { value?: unknown; asset_id?: string; status?: "answered" | "skipped" | "unsure" }) => Promise<void>;

function ChipsSingle({ q, submit }: { q: Question; submit: Submit }) {
  return (
    <div className="grid gap-2">
      {q.options.map((o) => (
        <Chip key={o.value} onClick={() => submit({ value: o.value })} className="text-lg">
          {o.label}
        </Chip>
      ))}
    </div>
  );
}

function ChipsMulti({ q, submit }: { q: Question; submit: Submit }) {
  const [sel, setSel] = useState<string[]>([]);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {q.options.map((o) => (
          <Chip key={o.value} selected={sel.includes(o.value)} onClick={() => setSel((s) => (s.includes(o.value) ? s.filter((x) => x !== o.value) : [...s, o.value]))}>
            {o.label}
          </Chip>
        ))}
      </div>
      <Button block disabled={!sel.length} onClick={() => submit({ value: sel })}>
        Next
      </Button>
    </div>
  );
}

function ThisOrThat({ q, submit }: { q: Question; submit: Submit }) {
  const main = q.options.filter((o) => o.value === "a" || o.value === "b");
  const extra = q.options.filter((o) => o.value !== "a" && o.value !== "b");
  return (
    <div className="space-y-3">
      <div className="grid gap-3">
        {main.map((o) => (
          <button
            key={o.value}
            onClick={() => submit({ value: o.value })}
            className="tap rounded-2xl border-2 border-stone-200 bg-white p-2 text-left transition hover:border-brand focus:border-brand"
            aria-label={`Option ${o.value.toUpperCase()}: ${o.label}`}
            data-testid={`tot-${o.value}`}
          >
            {o.preview?.palette ? (
              <ThemePreview p={o.preview as PreviewData} />
            ) : (
              <p className="p-4 text-center text-xl font-semibold">“{o.label}”</p>
            )}
          </button>
        ))}
      </div>
      <div className="flex gap-2">
        {extra.map((o) => (
          <Button key={o.value} variant="secondary" className="flex-1" onClick={() => submit({ value: o.value })}>
            {o.label}
          </Button>
        ))}
      </div>
    </div>
  );
}

function Slider({ q, submit }: { q: Question; submit: Submit }) {
  const [v, setV] = useState(Number(q.slider?.value ?? 0.5));
  return (
    <div className="space-y-6">
      <input
        type="range"
        min={0}
        max={1}
        step={0.05}
        value={v}
        onChange={(e) => setV(Number(e.target.value))}
        className="h-10 w-full accent-[var(--color-brand)]"
        aria-label={`${q.slider?.left} to ${q.slider?.right}`}
      />
      <div className="flex justify-between text-lg font-semibold">
        <span>{q.slider?.left}</span>
        <span>{q.slider?.right}</span>
      </div>
      <Button block onClick={() => submit({ value: v })}>
        Next
      </Button>
    </div>
  );
}

function VoiceOrText({ q, submit, bizId }: { q: Question; submit: Submit; bizId: string }) {
  const inputKind = q.slider?.input;
  const [typing, setTyping] = useState(!!inputKind);
  const [text, setText] = useState(typeof q.prefill === "string" || typeof q.prefill === "number" ? String(q.prefill) : "");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function sendVoice(blob: Blob) {
    setBusy(true);
    setErr(null);
    try {
      const r = await upload<{ asset: { id: string } }>(`/businesses/${bizId}/assets`, blob, "voice.webm", { purpose: "interview" });
      await submit({ asset_id: r.asset.id });
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      {!inputKind && !typing && (
        <>
          <VoiceRecorder onRecorded={sendVoice} disabled={busy} />
          {busy && (
            <p className="flex items-center justify-center gap-2 text-stone-600">
              <Spinner small /> Listening to your note…
            </p>
          )}
          <button className="w-full text-center font-semibold text-brand underline" onClick={() => setTyping(true)}>
            Type instead
          </button>
        </>
      )}
      {(typing || inputKind) && (
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (text.trim()) submit({ value: text.trim() });
          }}
        >
          {inputKind ? (
            <input className={inputCls} inputMode={inputKind === "tel" ? "tel" : "numeric"} value={text} onChange={(e) => setText(e.target.value)} autoFocus aria-label={q.title} />
          ) : (
            <textarea className={`${inputCls} min-h-32`} value={text} onChange={(e) => setText(e.target.value)} autoFocus aria-label={q.title} maxLength={2000} />
          )}
          <Button block type="submit" disabled={!text.trim()}>
            Next
          </Button>
          {!inputKind && (
            <button type="button" className="w-full text-center text-sm text-stone-500 underline" onClick={() => setTyping(false)}>
              Record a voice note instead
            </button>
          )}
        </form>
      )}
      {err && <ErrorState message={err} />}
    </div>
  );
}

function PhotoRequest({ q, submit, bizId }: { q: Question; submit: Submit; bizId: string }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  return (
    <div className="space-y-3">
      <PhotoPicker
        multiple={false}
        label={busy ? "Uploading…" : "Take or choose a photo"}
        onFiles={async ([f]) => {
          setBusy(true);
          setErr(null);
          try {
            const r = await upload<{ asset: { id: string } }>(`/businesses/${bizId}/assets`, f, f.name, { purpose: "interview" });
            await submit({ asset_id: r.asset.id });
          } catch (e) {
            setErr((e as Error).message);
          } finally {
            setBusy(false);
          }
        }}
      />
      {err && <ErrorState message={err} />}
    </div>
  );
}

function ListBuilder({ q, submit }: { q: Question; submit: Submit }) {
  const isOfferings = q.question_id === "offerings";
  const [items, setItems] = useState<any[]>(Array.isArray(q.prefill) ? q.prefill : []);
  const [adding, setAdding] = useState<Partial<Offering> | null>(null);
  const [text, setText] = useState("");
  if (isOfferings && adding)
    return (
      <OfferingForm
        initial={adding}
        onCancel={() => setAdding(null)}
        onSave={(o) => {
          setItems((cur) => (adding.id ? cur.map((x) => (x.id === adding.id ? { ...x, ...o } : x)) : [...cur, o]));
          setAdding(null);
        }}
      />
    );
  return (
    <div className="space-y-3">
      <ul className="divide-y divide-stone-100 rounded-2xl border border-stone-200 bg-white">
        {items.length === 0 && <li className="p-3 text-stone-500">Nothing added yet.</li>}
        {items.map((it, i) => (
          <li key={it.id ?? i} className="flex items-center gap-2 p-3">
            {isOfferings ? (
              <button className="flex flex-1 justify-between text-left" onClick={() => setAdding(it)}>
                <span>{it.name}</span>
                <span className="text-stone-500">{fmtPrice(it.price)} ✎</span>
              </button>
            ) : (
              <span className="flex-1">{it}</span>
            )}
            <button aria-label={`Remove ${isOfferings ? it.name : it}`} className="px-2 text-stone-400" onClick={() => setItems(items.filter((_, j) => j !== i))}>
              ✕
            </button>
          </li>
        ))}
      </ul>
      {isOfferings ? (
        <Button variant="secondary" block onClick={() => setAdding({ name: "", price: { type: "exact" } })}>
          + Add an item
        </Button>
      ) : (
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (text.trim()) setItems([...items, text.trim()]);
            setText("");
          }}
        >
          <input className={inputCls} value={text} onChange={(e) => setText(e.target.value)} placeholder={`Add ${q.slider?.item ?? "item"}`} aria-label={`Add ${q.slider?.item ?? "item"}`} />
          <Button type="submit" variant="secondary">
            Add
          </Button>
        </form>
      )}
      <Button block disabled={!items.length} onClick={() => submit({ value: items })}>
        {items.length ? "These are right" : "Add at least one"}
      </Button>
    </div>
  );
}

function Hours({ q, submit }: { q: Question; submit: Submit }) {
  const [w, setW] = useState<Weekly>(q.prefill && Object.values(q.prefill).some((d: any) => d.length) ? q.prefill : emptyWeek());
  return (
    <div className="space-y-4">
      <HoursPicker value={w} onChange={setW} />
      <Button block onClick={() => submit({ value: w })}>
        Save hours
      </Button>
    </div>
  );
}

function ConfirmCard({ q, submit }: { q: Question; submit: Submit }) {
  return (
    <div className="space-y-3">
      <ul className="space-y-2">
        {q.summary_points.map((p, i) => (
          <li key={i} className="flex items-center gap-2 rounded-xl bg-white p-3 shadow-sm">
            <span className="flex-1">{p}</span>
            <button className="tap px-2 text-sm font-semibold text-brand" onClick={() => submit({ value: { fix: i } })} aria-label={`Change: ${p}`}>
              ✎ Change
            </button>
          </li>
        ))}
      </ul>
      <Button block onClick={() => submit({ value: "yes" })}>
        {q.options[0]?.label ?? "Yes, that's right"}
      </Button>
    </div>
  );
}

export default function InterviewPage() {
  useMe();
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { lang, t } = useI18n();
  const [q, setQ] = useState<Question | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    setError(null);
    api<{ question: Question }>(`/businesses/${id}/interview`, { method: "POST", json: {} })
      .then((r) => setQ(r.question))
      .catch((e) => setError(e.message));
  }, [id]);
  useEffect(load, [load]);

  useEffect(() => {
    if (q && q.language !== lang && !q.done) {
      api<{ question: Question }>(`/businesses/${id}/interview/language`, { method: "POST", json: { language: lang } })
        .then((r) => setQ(r.question))
        .catch(() => {});
    }
  }, [lang, q, id]);

  const submit: Submit = async (body) => {
    if (!q) return;
    setBusy(true);
    setError(null);
    try {
      const r = await api<{ question: Question }>(`/businesses/${id}/interview/answer`, {
        method: "POST",
        json: { question_id: q.question_id, status: "answered", ...body },
      });
      setQ(r.question);
      window.scrollTo({ top: 0 });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const renderBody = () => {
    if (!q) return null;
    const props = { q, submit, bizId: id };
    switch (q.format) {
      case "chips_single":
        return <ChipsSingle {...props} />;
      case "chips_multi":
        return <ChipsMulti {...props} />;
      case "this_or_that":
        return <ThisOrThat {...props} />;
      case "slider":
        return <Slider {...props} />;
      case "voice_or_text":
        return <VoiceOrText {...props} />;
      case "photo_request":
        return <PhotoRequest {...props} />;
      case "list_builder":
        return <ListBuilder {...props} />;
      case "hours_picker":
        return <Hours {...props} />;
      case "confirm_card":
        return <ConfirmCard {...props} />;
      default:
        return null;
    }
  };

  return (
    <div className="mx-auto flex min-h-dvh max-w-md flex-col">
      <header className="flex items-center justify-between px-4 py-3">
        <Link href={`/b/${id}/discover`} className="tap flex items-center text-xl" aria-label="Back">
          ←
        </Link>
        <span className="text-sm text-stone-600" data-testid="progress" aria-live="polite">
          {q?.progress_text}
        </span>
        <LangToggle />
      </header>
      <main className="flex-1 px-5 pb-28 pt-4">
        {!q && !error && <Loading />}
        {error && <ErrorState message={error} onRetry={q ? undefined : load} />}
        {q && q.done && (
          <div className="space-y-4" data-testid="interview-done">
            <h1 className="text-3xl font-bold">{q.title}</h1>
            <ul className="space-y-2">
              {q.summary_points.map((p, i) => (
                <li key={i} className="rounded-xl bg-white p-3 shadow-sm">
                  ✓ {p}
                </li>
              ))}
            </ul>
            <Button block onClick={() => router.push(`/b/${id}/generate`)}>
              Build my website →
            </Button>
          </div>
        )}
        {q && !q.done && (
          <div key={q.question_id} className={`space-y-5 ${busy ? "pointer-events-none opacity-60" : ""}`} data-testid={`q-${q.question_id}`} data-format={q.format}>
            <h1 className="text-2xl font-bold leading-snug">{q.title}</h1>
            {q.help && <p className="text-stone-600">{q.help}</p>}
            {renderBody()}
          </div>
        )}
      </main>
      {q && !q.done && q.can_skip && (
        <footer className="fixed inset-x-0 bottom-0 border-t border-stone-200 bg-white/95 p-3">
          <div className="mx-auto flex max-w-md gap-2">
            <Button variant="ghost" className="flex-1" onClick={() => submit({ status: "skipped" })} disabled={busy}>
              {t("skip")}
            </Button>
            <Button variant="ghost" className="flex-1" onClick={() => submit({ status: "unsure" })} disabled={busy}>
              {t("not_sure")}
            </Button>
          </div>
        </footer>
      )}
    </div>
  );
}
